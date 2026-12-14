from django.conf import settings
from django.db import models


class LearningPath(models.Model):
    class Level(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    slug = models.SlugField(max_length=80, unique=True)
    title = models.CharField(max_length=140)
    description = models.TextField(blank=True)
    level = models.CharField(max_length=14, choices=Level.choices, default=Level.BEGINNER)
    order = models.PositiveSmallIntegerField(default=0)
    estimated_hours = models.PositiveSmallIntegerField(default=8)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "title"]

    def __str__(self):
        return self.title


class LearningTopic(models.Model):
    class State(models.TextChoices):
        NOT_STARTED = "not_started", "Not started"
        LEARNING = "learning", "Learning"
        PRACTICING = "practicing", "Practicing"
        PROFICIENT = "proficient", "Proficient"
        MASTERED = "mastered", "Mastered"

    path = models.ForeignKey(LearningPath, on_delete=models.CASCADE, related_name="topics")
    slug = models.SlugField(max_length=100, unique=True)
    title = models.CharField(max_length=140)
    summary = models.TextField(blank=True)
    content = models.TextField(blank=True)
    objectives = models.JSONField(default=list, blank=True)
    code_example = models.TextField(blank=True)
    complexity = models.CharField(max_length=120, blank=True)
    practice_tag = models.CharField(max_length=80, blank=True)
    practice_links = models.JSONField(default=list, blank=True)
    order = models.PositiveSmallIntegerField(default=0)
    prerequisites = models.ManyToManyField(
        "self", symmetrical=False, related_name="unlocks", blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["path__order", "order"]
        indexes = [models.Index(fields=["path", "order"])]

    def __str__(self):
        return f"{self.path.slug}: {self.title}"


class PathEnrollment(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        SAVED = "saved", "Saved"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="path_enrollments")
    path = models.ForeignKey(LearningPath, on_delete=models.CASCADE, related_name="enrollments")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SAVED)
    started_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "path"], name="unique_enrollment_per_path"),
            # Only one active path per user, so daily recommendations are unambiguous.
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(status="active"),
                name="one_active_path_per_user",
            ),
        ]


class LearningProgress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="learning_progress")
    topic = models.ForeignKey(LearningTopic, on_delete=models.CASCADE, related_name="progress")
    state = models.CharField(max_length=14, choices=LearningTopic.State.choices, default=LearningTopic.State.NOT_STARTED)
    opened = models.BooleanField(default=False)
    checkpoint_passed = models.BooleanField(default=False)
    checkpoint_passed_at = models.DateTimeField(null=True, blank=True)
    practice_solved = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "topic"], name="unique_progress_per_topic")
        ]
