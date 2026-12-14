from django.conf import settings
from django.db import models


class Notification(models.Model):
    class Kind(models.TextChoices):
        REVIEW = "review", "Review"
        GOAL = "goal", "Goal"
        CONTEST = "contest", "Contest"
        SYNC = "sync", "Synchronization"
        SYSTEM = "system", "System"
        DAILY = "daily", "Daily practice"
        LEARNING = "learning", "Learning"
        TEAM = "team", "Team"
        ACHIEVEMENT = "achievement", "Achievement"
        ACCOUNT = "account", "Account"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=12, choices=Kind.choices, default=Kind.SYSTEM)
    title = models.CharField(max_length=180)
    message = models.TextField(blank=True)
    url = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "is_read", "-created_at"])]

    def __str__(self):
        return self.title


class NotificationPreference(models.Model):
    """Per-category delivery switches, quiet hours, and digest choices."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preferences"
    )
    daily = models.BooleanField(default=True)
    learning = models.BooleanField(default=True)
    competition = models.BooleanField(default=True)
    team = models.BooleanField(default=True)
    account = models.BooleanField(default=True)
    achievements = models.BooleanField(default=True)
    in_app = models.BooleanField(default=True)
    email = models.BooleanField(default=False)
    push = models.BooleanField(default=False)
    weekly_digest = models.BooleanField(default=True)
    monthly_digest = models.BooleanField(default=True)
    quiet_start = models.PositiveSmallIntegerField(null=True, blank=True)
    quiet_end = models.PositiveSmallIntegerField(null=True, blank=True)
    timezone = models.CharField(max_length=64, default="UTC")
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Notification preferences for {self.user}"
