from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.problems.models import Problem


class Review(models.Model):
    class Rating(models.TextChoices):
        AGAIN = "again", "Again"
        HARD = "hard", "Hard"
        GOOD = "good", "Good"
        EASY = "easy", "Easy"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    problem = models.ForeignKey(Problem, on_delete=models.CASCADE, related_name="reviews")
    due_at = models.DateTimeField(default=timezone.now)
    interval_days = models.PositiveIntegerField(default=1)
    ease_factor = models.FloatField(default=2.5)
    repetitions = models.PositiveIntegerField(default=0)
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.MEDIUM)
    last_rating = models.CharField(max_length=8, choices=Rating.choices, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_at"]
        indexes = [models.Index(fields=["user", "due_at"])]
        constraints = [models.UniqueConstraint(fields=["user", "problem"], name="unique_review_per_user_problem")]

    def __str__(self):
        return f"Review {self.problem.title}"


class ReviewEvent(models.Model):
    review = models.ForeignKey(Review, on_delete=models.CASCADE, related_name="events")
    rating = models.CharField(max_length=8, choices=Review.Rating.choices)
    reviewed_at = models.DateTimeField(auto_now_add=True)
    interval_days = models.PositiveIntegerField()
