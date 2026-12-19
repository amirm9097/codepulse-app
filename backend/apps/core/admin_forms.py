from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Q

from apps.competition.battles import eligible_verified_users
from apps.notifications.models import NotificationPreference

User = get_user_model()


def _parse_emails(value):
    raw = (value or "").replace(";", ",").replace("\n", ",").split(",")
    return list(dict.fromkeys(email.strip() for email in raw if email.strip()))


class CustomEmailForm(forms.Form):
    RECIPIENTS = [
        ("all", "All active users"),
        ("verified", "Verified Codeforces users"),
        ("email_opt_in", "Users with email notifications enabled"),
        ("selected", "Selected email addresses"),
    ]

    recipients = forms.ChoiceField(
        choices=RECIPIENTS, initial="all", widget=forms.RadioSelect,
        label="Recipients",
    )
    selected_emails = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "one@example.com, two@example.com"}),
        label="Selected email addresses",
        help_text="Used only when Selected email addresses is chosen. Separate addresses with commas or new lines.",
    )
    subject = forms.CharField(max_length=180, label="Subject")
    message = forms.CharField(widget=forms.Textarea(attrs={"rows": 8}), label="Message")
    channels = forms.MultipleChoiceField(
        choices=[("email", "Send email"), ("notification", "Create in-app notification")],
        initial=["email", "notification"],
        widget=forms.CheckboxSelectMultiple,
        label="Send through",
    )

    def clean_selected_emails(self):
        emails = _parse_emails(self.cleaned_data.get("selected_emails"))
        for email in emails:
            try:
                validate_email(email)
            except ValidationError:
                raise ValidationError(f'"{email}" is not a valid email address.') from None
        return emails

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("recipients") == "selected" and not cleaned.get("selected_emails"):
            self.add_error("selected_emails", "Enter at least one email address.")
        return cleaned

    def get_users(self):
        data = self.cleaned_data
        mode = data["recipients"]
        if mode == "selected":
            query = Q()
            for email in data["selected_emails"]:
                query |= Q(email__iexact=email)
            return list(User.objects.filter(query, is_active=True).distinct().order_by("email"))
        if mode == "verified":
            return eligible_verified_users()
        if mode == "email_opt_in":
            user_ids = NotificationPreference.objects.filter(
                email=True, user__is_active=True
            ).values_list("user_id", flat=True)
            return list(User.objects.filter(pk__in=user_ids, is_active=True).order_by("email"))
        return list(User.objects.filter(is_active=True).order_by("email"))


class CreateAdminForm(forms.Form):
    email = forms.EmailField(label="Email")
    username = forms.CharField(
        max_length=150,
        required=False,
        label="Username",
        help_text="Leave blank to generate a username from the email address.",
    )
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput,
        help_text="Use at least 10 characters with letters, numbers, and symbols.",
    )
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput)

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("An account with this email already exists.")
        return email

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        if username:
            UnicodeUsernameValidator()(username)
            if User.objects.filter(username__iexact=username).exists():
                raise ValidationError("This username is already in use.")
            return username
        email = (self.cleaned_data.get("email") or "").strip().lower()
        base = (email.split("@")[0] or "admin")[:130]
        candidate = base
        suffix = 1
        while User.objects.filter(username__iexact=candidate).exists():
            suffix += 1
            candidate = f"{base}{suffix}"
        return candidate

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "The two passwords do not match.")
        if password1 and not self.errors.get("password2"):
            candidate = User(email=cleaned.get("email", ""), username=cleaned.get("username", ""))
            try:
                validate_password(password1, user=candidate)
            except ValidationError as error:
                self.add_error("password1", error)
        return cleaned

    def save(self):
        return User.objects.create_user(
            username=self.cleaned_data["username"],
            email=self.cleaned_data["email"],
            password=self.cleaned_data["password1"],
            role=User.Role.ADMIN,
            is_staff=True,
            is_superuser=True,
            is_active=True,
        )


class RandomBattleForm(forms.Form):
    player1 = forms.ModelChoiceField(
        queryset=User.objects.none(), required=False,
        label="Player 1 (optional)",
        help_text="Leave both players blank to pick two random verified players.",
    )
    player2 = forms.ModelChoiceField(
        queryset=User.objects.none(), required=False,
        label="Player 2 (optional)",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        players = eligible_verified_users()
        queryset = User.objects.filter(pk__in=[player.pk for player in players]).order_by("username")
        self.fields["player1"].queryset = queryset
        self.fields["player2"].queryset = queryset

    def clean(self):
        cleaned = super().clean()
        if bool(cleaned.get("player1")) != bool(cleaned.get("player2")):
            raise ValidationError("Choose both players, or leave both blank for a random battle.")
        if cleaned.get("player1") and cleaned.get("player1") == cleaned.get("player2"):
            raise ValidationError("Choose two different players.")
        return cleaned
