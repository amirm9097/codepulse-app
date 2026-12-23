from django.conf import settings
from django.db import models


class UpcomingContest(models.Model):
    """Official Codeforces contests, shared by every user."""

    external_id = models.CharField(max_length=120, unique=True)
    name = models.CharField(max_length=200)
    url = models.URLField()
    start_at = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(default=0)
    kind = models.CharField(max_length=40, blank=True)
    synced_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["start_at"]

    def __str__(self):
        return self.name


class PlatformContestRegistration(models.Model):
    """A user marked a shared Codeforces contest as registered."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="platform_contest_registrations")
    platform = models.CharField(max_length=20, default="codeforces")
    external_id = models.CharField(max_length=120)
    contest_name = models.CharField(max_length=200, blank=True)
    url = models.URLField(blank=True)
    start_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(
            fields=["user", "platform", "external_id"],
            name="unique_platform_contest_registration",
        )]

    def __str__(self):
        return f"{self.user} registered for {self.contest_name or self.external_id}"


class Contest(models.Model):
    class Status(models.TextChoices):
        UPCOMING = "upcoming", "Upcoming"
        COMPLETED = "completed", "Completed"
        MISSED = "missed", "Missed"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="contests")
    name = models.CharField(max_length=200)
    platform = models.CharField(max_length=20, default="codeforces")
    external_id = models.CharField(max_length=120, blank=True)
    url = models.URLField(blank=True)
    start_at = models.DateTimeField()
    end_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.COMPLETED)
    rank = models.PositiveIntegerField(null=True, blank=True)
    rating_before = models.IntegerField(null=True, blank=True)
    rating_after = models.IntegerField(null=True, blank=True)
    rating_change = models.IntegerField(null=True, blank=True)
    solved_count = models.PositiveIntegerField(default=0)
    total_problems = models.PositiveIntegerField(default=0)
    notes = models.TextField(blank=True)
    reminder = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_at"]
        indexes = [models.Index(fields=["user", "-start_at"]), models.Index(fields=["user", "status"])]
        constraints = [models.UniqueConstraint(
            fields=["user", "platform", "external_id"],
            condition=~models.Q(external_id=""),
            name="unique_external_contest_per_user",
        )]

    def save(self, *args, **kwargs):
        if self.rating_before is not None and self.rating_after is not None:
            self.rating_change = self.rating_after - self.rating_before
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class ContestProblem(models.Model):
    contest = models.ForeignKey(Contest, on_delete=models.CASCADE, related_name="problems")
    name = models.CharField(max_length=120)
    external_id = models.CharField(max_length=120, blank=True)
    solved = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.contest.name} — {self.name}"


class ProblemBankEntry(models.Model):
    """Admin-managed contest problems used before the Codeforces fallback."""

    title = models.CharField(max_length=200)
    external_id = models.CharField(
        max_length=120,
        help_text="Codeforces problem ID used for judging, for example 1900A.",
    )
    url = models.URLField(blank=True)
    rating = models.PositiveIntegerField(help_text="Problem rating used to match competitions by difficulty.")
    topics = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["rating", "title"]
        verbose_name = "Contest problem bank entry"
        verbose_name_plural = "Contest problem bank"

    def __str__(self):
        return f"{self.title} — {self.rating}"


class RatingHistory(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="rating_history")
    platform = models.CharField(max_length=20, default="codeforces")
    contest = models.ForeignKey(Contest, on_delete=models.SET_NULL, null=True, blank=True, related_name="rating_entries")
    rating = models.IntegerField()
    rank = models.PositiveIntegerField(null=True, blank=True)
    recorded_at = models.DateTimeField()

    class Meta:
        ordering = ["recorded_at"]
        indexes = [
            models.Index(fields=["user", "platform", "recorded_at"]),
            # Rating charts and headline lookups query one user's history in time order.
            models.Index(fields=["user", "recorded_at"], name="contest_user_recorded_idx"),
        ]
        constraints = [models.UniqueConstraint(
            fields=["user", "platform", "recorded_at"],
            name="unique_rating_point_per_time",
        )]

    def __str__(self):
        return f"{self.platform} {self.rating} @ {self.recorded_at:%Y-%m-%d}"
