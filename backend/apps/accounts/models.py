from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


MAX_AVATAR_BYTES = 5 * 1024 * 1024


def validate_avatar_size(value):
    if value.size > MAX_AVATAR_BYTES:
        raise ValidationError("Avatar images must be 5 MB or smaller.")


class User(AbstractUser):
    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        ADMIN = "admin", "Admin"
        MEMBER = "member", "Member"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=16, choices=Role.choices, default=Role.MEMBER, db_index=True)
    admin_sections = models.JSONField(default=list, blank=True)
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["role"],
                condition=Q(role="owner"),
                name="single_owner_account",
            ),
        ]

    @property
    def is_owner(self):
        return self.role == self.Role.OWNER

    @property
    def is_control_center_admin(self):
        return self.role in {self.Role.OWNER, self.Role.ADMIN}

    def allowed_admin_sections(self):
        from apps.core.admin_sections import sections_for_user

        return sections_for_user(self)

    def has_admin_section(self, section):
        return section in self.allowed_admin_sections()

    def save(self, *args, **kwargs):
        changed = False
        if self.is_superuser and self.role == self.Role.MEMBER:
            owners = User.objects.filter(role=self.Role.OWNER)
            if self.pk:
                owners = owners.exclude(pk=self.pk)
            self.role = self.Role.ADMIN if owners.exists() else self.Role.OWNER
            changed = True
        if self.role == self.Role.OWNER:
            if not self.is_staff or not self.is_superuser:
                self.is_staff = True
                self.is_superuser = True
                changed = True
        elif self.role == self.Role.ADMIN:
            if not self.is_staff or not self.is_superuser:
                self.is_staff = True
                self.is_superuser = True
                changed = True
        update_fields = kwargs.get("update_fields")
        if changed and update_fields is not None:
            kwargs["update_fields"] = set(update_fields) | {"role", "is_staff", "is_superuser"}
        super().save(*args, **kwargs)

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
