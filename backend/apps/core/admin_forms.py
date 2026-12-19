from django import forms
from django.contrib.auth import get_user_model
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
