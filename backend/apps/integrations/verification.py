"""Codeforces account ownership verification.

The user puts a code that CODEPULSE generates into the First Name field of the
public Codeforces profile. CODEPULSE reads the public profile through the
official API and compares it with the stored hash. A match proves ownership.

Only the backend decides the result. The frontend never sends a verdict.
"""
import re
import secrets
from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .codeforces import CodeforcesError, fetch_user_info
from .models import PlatformAccount, VerificationChallenge

HANDLE_RE = re.compile(r"^[A-Za-z0-9_.\-]{3,24}$")
CHALLENGE_TTL_MINUTES = 15
MAX_ATTEMPTS = 5
CODE_PREFIX = "CP"


class VerificationError(Exception):
    """A problem with the request itself. Safe to show to the user."""

    def __init__(self, message, field="detail"):
        super().__init__(message)
        self.field = field


class VerificationAPIError(Exception):
    """The Codeforces API failed. The challenge stays pending."""


def normalize_handle(raw):
    handle = (raw or "").strip()
    if not HANDLE_RE.match(handle):
        raise VerificationError(
            "Use 3 to 24 letters, digits, dots, dashes, or underscores.", "handle"
        )
    return handle


def _account_conflict(user, handle):
    others = PlatformAccount.objects.filter(
        platform=PlatformAccount.Platform.CODEFORCES,
        handle__iexact=handle,
        metadata__has_key="verified_at",
    ).exclude(user=user)
    if others.exists():
        return "This Codeforces handle is already linked to another CODEPULSE account."
    verified = VerificationChallenge.objects.filter(
        handle__iexact=handle, state=VerificationChallenge.State.VERIFIED
    ).exclude(user=user)
    if verified.exists():
        return "This Codeforces handle is already linked to another CODEPULSE account."
    return ""


def start_challenge(user, raw_handle):
    handle = normalize_handle(raw_handle)
    conflict = _account_conflict(user, handle)
    if conflict:
        raise VerificationError(conflict, "handle")

    code = f"{CODE_PREFIX}{secrets.token_hex(5).upper()}"
    now = timezone.now()
    with transaction.atomic():
        VerificationChallenge.objects.filter(
            user=user, state=VerificationChallenge.State.PENDING
        ).update(state=VerificationChallenge.State.EXPIRED, last_error="Replaced by a newer code.")
        challenge = VerificationChallenge.objects.create(
            user=user,
            handle=handle,
            code_hash=make_password(code),
            expires_at=now + timedelta(minutes=CHALLENGE_TTL_MINUTES),
        )
    return challenge, code


def purge_unverified_accounts(grace_hours=None):
    """Remove Codeforces accounts that never passed ownership verification.

    The grace period gives a new user time to change the First Name on the
    profile. Synced problems stay in the user's library; only the connection
    is removed.
    """
    from datetime import timedelta

    from django.conf import settings
    from django.utils import timezone

    hours = grace_hours
    if hours is None:
        hours = getattr(settings, "UNVERIFIED_ACCOUNT_GRACE_HOURS", 72)
    cutoff = timezone.now() - timedelta(hours=hours)
    stale = PlatformAccount.objects.filter(
        platform=PlatformAccount.Platform.CODEFORCES, created_at__lt=cutoff
    ).exclude(metadata__has_key="verified_at")
    count, _ = stale.delete()
    return count


def _pending_challenge(user, challenge_id):
    challenge = VerificationChallenge.objects.filter(pk=challenge_id, user=user).first()
    if not challenge:
        raise VerificationError("Verification request not found.", "challenge_id")
    return challenge


def _check_pending(challenge):
    if challenge.state != VerificationChallenge.State.PENDING:
        raise VerificationError("This verification request is not active. Generate a new code.")
    if challenge.expires_at <= timezone.now():
        VerificationChallenge.objects.filter(pk=challenge.pk).update(
            state=VerificationChallenge.State.EXPIRED
        )
        challenge.state = VerificationChallenge.State.EXPIRED
        raise VerificationError("This verification code expired. Generate a new one.")


def verify_challenge(user, challenge_id):
    """Read the public profile and decide the result on the server."""
    challenge = _pending_challenge(user, challenge_id)
    _check_pending(challenge)

    try:
        # Always read a fresh profile here: a cached First Name makes a correct
        # code fail after the user changes the profile.
        info = fetch_user_info(challenge.handle, cache_seconds=0)
    except CodeforcesError as exc:
        # Never mark verified when the source is unavailable.
        VerificationChallenge.objects.filter(pk=challenge.pk).update(last_error=str(exc)[:400])
        raise VerificationAPIError(str(exc)) from exc

    first_name = info.get("firstName") if isinstance(info, dict) else None
    first_name = first_name.strip() if isinstance(first_name, str) else ""

    with transaction.atomic():
        locked = (
            VerificationChallenge.objects.select_for_update()
            .filter(pk=challenge.pk, user=user)
            .first()
        )
        if not locked or locked.state != VerificationChallenge.State.PENDING:
            raise VerificationError("This verification request is not active. Generate a new code.")
        if locked.expires_at <= timezone.now():
            locked.state = VerificationChallenge.State.EXPIRED
            locked.save(update_fields=["state"])
            raise VerificationError("This verification code expired. Generate a new one.")
        if not first_name or not check_password(first_name, locked.code_hash):
            locked.attempts += 1
            if locked.attempts >= MAX_ATTEMPTS:
                locked.state = VerificationChallenge.State.FAILED
                locked.last_error = "Too many incorrect attempts. Generate a new code."
            else:
                locked.last_error = "The First Name on the Codeforces profile does not match this code."
            locked.save(update_fields=["attempts", "state", "last_error"])
            return {
                "status": "mismatch",
                "challenge": locked,
                "attempts_left": max(0, MAX_ATTEMPTS - locked.attempts),
            }

        # The exact handle and the matching code prove ownership. Keep the
        # get_or_create and save together so a database uniqueness conflict on
        # the verified handle becomes a clear error and rolls back cleanly.
        try:
            account, _ = PlatformAccount.objects.select_for_update().get_or_create(
                user=user,
                platform=PlatformAccount.Platform.CODEFORCES,
                defaults={"handle": locked.handle},
            )
            account.handle = locked.handle
            account.status = PlatformAccount.Status.CONNECTED
            account.auto_sync = True
            account.last_error = ""
            account.metadata = {
                **(account.metadata or {}),
                "verified_at": timezone.now().isoformat(),
                "verified_handle": locked.handle,
                "codeforces_first_name": first_name,
                "rating": info.get("rating"),
                "max_rating": info.get("maxRating"),
                "rank": info.get("rank"),
                "max_rank": info.get("maxRank"),
            }
            account.save()
        except IntegrityError as exc:
            raise VerificationError(
                "This Codeforces handle is already linked to another CODEPULSE account."
            ) from exc

        locked.state = VerificationChallenge.State.VERIFIED
        locked.verified_at = timezone.now()
        locked.last_error = ""
        locked.save(update_fields=["state", "verified_at", "last_error"])

    notify(
        user,
        "Codeforces account verified",
        f"The handle {account.handle} now belongs to your CODEPULSE account.",
        kind=Notification.Kind.SYNC,
        url="/integrations/verify",
    )
    return {"status": "verified", "challenge": locked, "account": account}


def cancel_challenge(user, challenge_id):
    challenge = _pending_challenge(user, challenge_id)
    if challenge.state == VerificationChallenge.State.PENDING:
        challenge.state = VerificationChallenge.State.CANCELLED
        challenge.save(update_fields=["state"])
    return challenge


def mark_first_name_restored(user, challenge_id):
    challenge = _pending_challenge(user, challenge_id)
    challenge.first_name_restored = True
    challenge.save(update_fields=["first_name_restored"])
    return challenge


def current_verification(user):
    """Return the latest challenge plus the account for this user, if any."""
    challenge = VerificationChallenge.objects.filter(user=user).first()
    account = PlatformAccount.objects.filter(
        user=user, platform=PlatformAccount.Platform.CODEFORCES
    ).first()
    if challenge and challenge.state == VerificationChallenge.State.PENDING and challenge.expires_at <= timezone.now():
        challenge.state = VerificationChallenge.State.EXPIRED
        challenge.save(update_fields=["state"])
    return challenge, account
