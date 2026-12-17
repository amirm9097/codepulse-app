from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class PlatformAccount(models.Model):
    class Platform(models.TextChoices):
        CODEFORCES = "codeforces", "Codeforces"
        CODECHEF = "codechef", "CodeChef"
        ATCODER = "atcoder", "AtCoder"
        LEETCODE = "leetcode", "LeetCode"
        QUERA = "quera", "Quera"

    class Status(models.TextChoices):
        CONNECTED = "connected", "Connected"
        PENDING = "pending", "Pending"
        ERROR = "error", "Error"
        DISCONNECTED = "disconnected", "Disconnected"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="platform_accounts")
    platform = models.CharField(max_length=20, choices=Platform.choices)
    handle = models.CharField(max_length=120)
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.PENDING)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=400, blank=True)
    auto_sync = models.BooleanField(default=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["platform"]
        constraints = [
            models.UniqueConstraint(fields=["user", "platform"], name="unique_platform_account_per_user"),
            # A verified Codeforces handle can belong to one CODEPULSE account only.
            # Legacy unverified rows may still repeat a handle, so they stay importable.
            models.UniqueConstraint(
                Lower("handle"),
                condition=Q(platform="codeforces") & Q(metadata__has_key="verified_at"),
                name="unique_verified_codeforces_handle_ci",
            ),
        ]

    @property
    def is_verified(self):
        return bool((self.metadata or {}).get("verified_at"))

    def __str__(self):
        return f"{self.platform}: {self.handle}"


class SyncRecord(models.Model):
    class Status(models.TextChoices):
        SUCCESS = "success", "Success"
        PARTIAL = "partial", "Partial"
        FAILED = "failed", "Failed"

    account = models.ForeignKey(PlatformAccount, on_delete=models.CASCADE, related_name="sync_records")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.FAILED)
    message = models.CharField(max_length=400, blank=True)
    problems_created = models.PositiveIntegerField(default=0)
    problems_updated = models.PositiveIntegerField(default=0)
    ratings_created = models.PositiveIntegerField(default=0)
    contests_synced = models.PositiveIntegerField(default=0)
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class RemoteCatalog(models.Model):
    """Shared cache of large Codeforces catalogs.

    Serverless instances start cold often. Keeping the trimmed catalog in the
    database stops every cold start from downloading the full problemset or
    contest list again.
    """

    name = models.CharField(max_length=64, primary_key=True)
    payload = models.JSONField(default=list, blank=True)
    fetched_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class VerificationChallenge(models.Model):
    """A short-lived proof that the user controls a Codeforces handle.

    Only a salted hash of the code is stored. The plaintext is returned once,
    when the challenge is created, and lives in the user's public firstName
    until the user verifies or restores it.
    """

    class State(models.TextChoices):
        PENDING = "pending", "Pending verification"
        VERIFIED = "verified", "Verified"
        EXPIRED = "expired", "Expired"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="verification_challenges")
    handle = models.CharField(max_length=120)
    code_hash = models.CharField(max_length=256)
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.CharField(max_length=400, blank=True)
    expires_at = models.DateTimeField()
    verified_at = models.DateTimeField(null=True, blank=True)
    first_name_restored = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "state"]),
            models.Index(fields=["handle"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["user"],
                condition=models.Q(state="pending"),
                name="one_pending_verification_per_user",
            ),
        ]

    def __str__(self):
        return f"{self.handle} ({self.state})"
