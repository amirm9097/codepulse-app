from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.problems.models import Problem


class DailyStage(models.Model):
    """One solved-by-design slot of the day: workout, challenger, or bonus."""

    class Stage(models.TextChoices):
        WORKOUT = "workout", "Workout"
        CHALLENGER = "challenger", "Challenger"
        BONUS = "bonus", "Bonus"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        SKIPPED = "skipped", "Skipped"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="daily_stages")
    date = models.DateField(default=timezone.localdate)
    stage = models.CharField(max_length=12, choices=Stage.choices)
    problem = models.ForeignKey(Problem, on_delete=models.SET_NULL, null=True, blank=True, related_name="daily_stages")
    external_id = models.CharField(max_length=120, blank=True)
    title = models.CharField(max_length=200)
    url = models.URLField(blank=True)
    platform = models.CharField(max_length=20, default="codeforces")
    rating = models.PositiveIntegerField(null=True, blank=True)
    difficulty = models.CharField(max_length=10, default="unknown")
    topics = models.JSONField(default=list, blank=True)
    topic = models.CharField(max_length=80, blank=True)
    reason = models.CharField(max_length=40, blank=True)
    reason_text = models.CharField(max_length=300, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "stage"]
        indexes = [models.Index(fields=["user", "-date"])]
        constraints = [
            models.UniqueConstraint(fields=["user", "date", "stage"], name="unique_daily_stage_per_day")
        ]

    def __str__(self):
        return f"{self.date} {self.stage}: {self.title}"


class RecommendationLog(models.Model):
    """Every recommendation ever made, so repetition can be prevented."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recommendation_logs")
    stage = models.ForeignKey(DailyStage, on_delete=models.CASCADE, null=True, blank=True, related_name="logs")
    problem = models.ForeignKey(Problem, on_delete=models.SET_NULL, null=True, blank=True)
    external_id = models.CharField(max_length=120, blank=True)
    title = models.CharField(max_length=200, blank=True)
    topic = models.CharField(max_length=80, blank=True)
    reason = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["user", "external_id"]),
        ]


class RecommendationFeedback(models.Model):
    class Verdict(models.TextChoices):
        UNSUITABLE = "unsuitable", "Not suitable"
        GOOD = "good", "Good pick"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recommendation_feedback")
    stage = models.ForeignKey(DailyStage, on_delete=models.CASCADE, related_name="feedback")
    verdict = models.CharField(max_length=12, choices=Verdict.choices, default=Verdict.UNSUITABLE)
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "stage"], name="one_feedback_per_stage")
        ]
