from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db.models import Q
from django.utils import timezone

from apps.competition.battles import eligible_verified_users
from apps.competition.models import Tournament
from apps.notifications.models import NotificationPreference

from .admin_sections import ALL_SECTION_KEYS, SECTION_DEFS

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
    sections = forms.MultipleChoiceField(
        choices=[(key, label) for key, label, _description, _icon in SECTION_DEFS],
        initial=ALL_SECTION_KEYS,
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Control center access",
        help_text="Choose the parts of the control center this admin can open. The Owner can change this later.",
    )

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
            admin_sections=list(self.cleaned_data.get("sections") or []),
        )


class RandomCompetitionForm(forms.Form):
    FORMAT_CHOICES = [
        ("elimination", "Elimination — each player plays one opponent; the loser is removed"),
        ("ranked", "Ranked — all players play each round and get a rating by final rank"),
    ]

    format = forms.ChoiceField(
        choices=FORMAT_CHOICES,
        initial="elimination",
        widget=forms.RadioSelect,
        label="Competition type",
    )
    player_count = forms.IntegerField(
        min_value=2,
        max_value=16,
        initial=4,
        label="Random players",
        help_text="Number of random verified players to pick when no players are selected below.",
    )
    players = forms.ModelMultipleChoiceField(
        queryset=User.objects.none(),
        required=False,
        label="Choose players (optional)",
        help_text="Leave blank to pick random verified players. If you choose players, the random player count is ignored.",
        widget=forms.SelectMultiple(attrs={"size": 6}),
    )
    rounds = forms.IntegerField(
        min_value=1,
        max_value=7,
        initial=3,
        required=False,
        label="Rounds (ranked only)",
        help_text="Each player plays one match per round if an opponent is available. Maximum is players minus one.",
    )
    round_minutes = forms.IntegerField(
        min_value=15,
        max_value=120,
        initial=45,
        label="Minutes per round",
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        players = eligible_verified_users()
        queryset = User.objects.filter(pk__in=[player.pk for player in players]).order_by("username")
        self.fields["players"].queryset = queryset

    def clean(self):
        cleaned = super().clean()
        selected = cleaned.get("players")
        if selected is not None and selected and len(selected) < 2:
            self.add_error("players", "Choose at least two players, or leave blank for random players.")
        if not cleaned.get("rounds"):
            cleaned["rounds"] = 3
        return cleaned


class CompetitionEditForm(forms.ModelForm):
    """Edit a tournament from the competition history page."""

    starts_at = forms.DateTimeField(
        label="Start time",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"],
    )
    registration_deadline = forms.DateTimeField(
        label="Registration deadline",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M"],
    )

    class Meta:
        model = Tournament
        fields = (
            "name",
            "description",
            "format",
            "status",
            "max_players",
            "qualification_rounds",
            "qualifiers",
            "round_minutes",
            "current_round",
            "starts_at",
            "registration_deadline",
        )
        labels = {
            "current_round": "Current round",
            "round_minutes": "Minutes per round",
            "max_players": "Maximum players",
            "qualification_rounds": "Qualification rounds",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance and self.instance.pk:
            for name in ("starts_at", "registration_deadline"):
                value = getattr(self.instance, name, None)
                if value:
                    self.initial[name] = timezone.localtime(value).strftime("%Y-%m-%dT%H:%M")

    def clean(self):
        cleaned = super().clean()
        fmt = cleaned.get("format")
        qualifiers = cleaned.get("qualifiers")
        max_players = cleaned.get("max_players")
        rounds = cleaned.get("qualification_rounds")
        minutes = cleaned.get("round_minutes")
        current_round = cleaned.get("current_round")
        if qualifiers is not None:
            if fmt == Tournament.Format.STANDARD and qualifiers not in (2, 4, 8):
                self.add_error("qualifiers", "Standard tournaments need 2, 4, or 8 qualifiers.")
            elif fmt != Tournament.Format.STANDARD and qualifiers not in (0, 2, 4, 8):
                self.add_error("qualifiers", "Use 0, 2, 4, or 8 qualifiers.")
        if max_players is not None and not 2 <= max_players <= 64:
            self.add_error("max_players", "Use between 2 and 64 players.")
        if rounds is not None and not 0 <= rounds <= 7:
            self.add_error("qualification_rounds", "Use between 0 and 7 rounds.")
        if minutes is not None and not 15 <= minutes <= 120:
            self.add_error("round_minutes", "Use between 15 and 120 minutes.")
        if current_round is not None and not 0 <= current_round <= 20:
            self.add_error("current_round", "Use between 0 and 20.")
        return cleaned
