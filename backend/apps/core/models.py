from django.conf import settings
from django.db import models


class SiteModule(models.Model):
    """On/off switch for one part of the CODEPULSE website."""

    key = models.CharField(max_length=50, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    is_enabled = models.BooleanField(default=True)
    disabled_message = models.CharField(max_length=255, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("order", "name")

    def __str__(self):
        return self.name


class StreakFreeze(models.Model):
    """A day without solved problems that still counts for the day streak."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="streak_freezes"
    )
    date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-date"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "date"], name="unique_streak_freeze_per_day"
            ),
        ]

    def __str__(self):
        return f"{self.user} {self.date}"
