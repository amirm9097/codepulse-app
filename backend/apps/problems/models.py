from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Problem(models.Model):
    class Status(models.TextChoices):
        SOLVED = "solved", "Solved"
        ATTEMPTED = "attempted", "Attempted"
        UNSOLVED = "unsolved", "Unsolved"
        NEEDS_REVIEW = "needs_review", "Needs review"

    class Difficulty(models.TextChoices):
        UNKNOWN = "unknown", "Unknown"
        EASY = "easy", "Easy"
        MEDIUM = "medium", "Medium"
        HARD = "hard", "Hard"

    class Platform(models.TextChoices):
        CODEFORCES = "codeforces", "Codeforces"
        CODECHEF = "codechef", "CodeChef"
        ATCODER = "atcoder", "AtCoder"
        LEETCODE = "leetcode", "LeetCode"
        QUERA = "quera", "Quera"
        CUSTOM = "custom", "Custom"

    class Source(models.TextChoices):
        MANUAL = "manual", "Manual"
        IMPORT = "import", "Import"
        SYNC = "sync", "Synchronization"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="problems")
    title = models.CharField(max_length=200)
    platform = models.CharField(max_length=20, choices=Platform.choices, default=Platform.CUSTOM)
    external_id = models.CharField(max_length=120, blank=True)
    url = models.URLField(blank=True)
    difficulty = models.CharField(max_length=10, choices=Difficulty.choices, default=Difficulty.UNKNOWN)
    rating = models.PositiveIntegerField(blank=True, null=True, help_text="Official problem rating, when the platform provides one.")
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.UNSOLVED)
    topics = models.JSONField(default=list, blank=True)
    is_bookmarked = models.BooleanField(default=False)
    personal_notes = models.TextField(blank=True)
    solving_time_minutes = models.PositiveIntegerField(blank=True, null=True, validators=[MinValueValidator(1)])
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.MANUAL)
    solved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["user", "platform"]),
            models.Index(fields=["user", "rating"]),
            models.Index(fields=["user", "-updated_at"]),
            # Solved-problem activity scans filter by user and status and read solved_at.
            models.Index(fields=["user", "status", "solved_at"], name="prob_user_status_solved_idx"),
        ]
        constraints = [models.UniqueConstraint(
            fields=["user", "platform", "external_id"],
            condition=~models.Q(external_id=""),
            name="unique_external_problem_per_user",
        )]

    def save(self, *args, **kwargs):
        if self.status == self.Status.SOLVED and self.solved_at is None:
            self.solved_at = timezone.now()
        if self.status != self.Status.SOLVED:
            self.solved_at = None
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class OfflineAction(models.Model):
    """One offline action already applied for a user.

    The app sends a client-generated UUID with every queued action. A repeated
    UUID returns the stored result, so a retry never applies the action twice.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="offline_actions")
    action_id = models.UUIDField()
    action_type = models.CharField(max_length=40)
    result = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "action_id"], name="unique_offline_action_per_user"),
        ]

    def __str__(self):
        return f"{self.action_type} {self.action_id}"


class ProblemAttempt(models.Model):
    class Outcome(models.TextChoices):
        SOLVED = "solved", "Solved"
        PARTIAL = "partial", "Partial"
        FAILED = "failed", "Failed"

    problem = models.ForeignKey(Problem, on_delete=models.CASCADE, related_name="attempts")
    outcome = models.CharField(max_length=10, choices=Outcome.choices, default=Outcome.SOLVED)
    duration_minutes = models.PositiveIntegerField(blank=True, null=True)
    note = models.CharField(max_length=400, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.problem.title} — {self.outcome}"
