from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Goal(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        COMPLETED = "completed", "Completed"
        ARCHIVED = "archived", "Archived"

    class Category(models.TextChoices):
        PRACTICE = "practice", "Practice"
        RATING = "rating", "Rating"
        TOPIC = "topic", "Topic mastery"
        CONTEST = "contest", "Contests"
        REVIEW = "review", "Reviews"
        GENERAL = "general", "General"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="goals")
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.GENERAL)
    # Optional topic for Topic mastery goals.
    topic = models.CharField(max_length=80, blank=True)
    target_value = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    current_value = models.PositiveIntegerField(default=0)
    # When true, progress syncs automatically from Codeforces or local reviews.
    track_solved_total = models.BooleanField(default=False)
    deadline = models.DateField(null=True, blank=True)
    reminder = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["deadline", "-created_at"]
        indexes = [models.Index(fields=["user", "status"])]

    def save(self, *args, **kwargs):
        if self.target_value < 1:
            raise ValueError("Goal target_value must be at least 1.")
        if self.current_value > self.target_value:
            raise ValueError("Goal current_value cannot exceed target_value.")
        previous_status = self.status
        if self.current_value >= self.target_value and self.status != self.Status.ARCHIVED:
            self.status = self.Status.COMPLETED
            if self.completed_at is None:
                self.completed_at = timezone.now()
        elif self.current_value < self.target_value and self.status == self.Status.COMPLETED:
            self.status = self.Status.ACTIVE
            self.completed_at = None
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and self.status != previous_status:
            kwargs["update_fields"] = set(update_fields) | {"status", "completed_at"}
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class GoalProgress(models.Model):
    goal = models.ForeignKey(Goal, on_delete=models.CASCADE, related_name="logs")
    amount = models.IntegerField(default=1)
    note = models.CharField(max_length=300, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.goal.title} +{self.amount}"
