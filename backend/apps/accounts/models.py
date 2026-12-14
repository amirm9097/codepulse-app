from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models


MAX_AVATAR_BYTES = 5 * 1024 * 1024


def validate_avatar_size(value):
    if value.size > MAX_AVATAR_BYTES:
        raise ValidationError("Avatar images must be 5 MB or smaller.")


class User(AbstractUser):
    email = models.EmailField(unique=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def __str__(self):
        return self.email


class Profile(models.Model):
    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        PERSIAN = "fa", "Persian"

    class Theme(models.TextChoices):
        DARK = "dark", "Dark"
        LIGHT = "light", "Light"
        SYSTEM = "system", "System"

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    display_name = models.CharField(max_length=100, blank=True)
    bio = models.CharField(max_length=280, blank=True)
    country = models.CharField(max_length=80, blank=True)
    timezone = models.CharField(max_length=64, default="UTC")
    preferred_language = models.CharField(max_length=2, choices=Language.choices, default=Language.ENGLISH)
    theme = models.CharField(max_length=8, choices=Theme.choices, default=Theme.SYSTEM)
    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True, validators=[validate_avatar_size])
    notify_reviews = models.BooleanField(default=True)
    notify_goals = models.BooleanField(default=True)
    notify_contests = models.BooleanField(default=True)
    notify_email = models.BooleanField(default=False)
    privacy_show_profile = models.BooleanField(default=True)
    privacy_show_stats = models.BooleanField(default=True)
    is_public = models.BooleanField(default=False)
    public_token = models.CharField(max_length=32, blank=True, default="", db_index=True)
    onboarding_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["user_id"]

    def __str__(self):
        return self.display_name or self.user.email
