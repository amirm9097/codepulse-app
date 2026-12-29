import logging
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.throttling import SimpleRateThrottle

from .models import PlatformAccount, SyncRecord
from .serializers import (
    ManualImportSerializer,
    PlatformAccountSerializer,
    SyncRecordSerializer,
    VerificationChallengeSerializer,
)
from .services import PLATFORM_META, SyncError, import_items, sync_account
from .verification import (
    VerificationAPIError,
    VerificationError,
    cancel_challenge,
    current_verification,
    mark_first_name_restored,
    purge_unverified_accounts,
    start_challenge,
    verify_challenge,
)

logger = logging.getLogger(__name__)


class SyncThrottle(SimpleRateThrottle):
    rate = "12/hour"

    def get_cache_key(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return None
        return f"sync-throttle:{request.user.pk}"


class AutoSyncThrottle(SimpleRateThrottle):
    rate = "30/hour"

    def get_cache_key(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return None
        return f"auto-sync-throttle:{request.user.pk}"


class VerificationThrottle(SimpleRateThrottle):
    rate = "30/hour"

    def get_cache_key(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return None
        return f"verify-throttle:{request.user.pk}"


class PlatformAccountViewSet(viewsets.ModelViewSet):
    serializer_class = PlatformAccountSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["platform", "status"]

    def get_queryset(self):
        return PlatformAccount.objects.filter(user=self.request.user).prefetch_related("sync_records")

    def list(self, request, *args, **kwargs):
        purge_unverified_accounts()
        return super().list(request, *args, **kwargs)

    def create(self, request, *args, **kwargs):
        """Save the account and, for Codeforces, create its verification code."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                account = serializer.save(user=request.user)
                if account.platform == PlatformAccount.Platform.CODEFORCES:
                    account.status = PlatformAccount.Status.PENDING
                    account.save(update_fields=["status"])
        except IntegrityError as exc:
            raise ValidationError({"platform": "This platform is already connected."}) from exc

        payload = self.get_serializer(account).data
        if account.platform == PlatformAccount.Platform.CODEFORCES:
            try:
                challenge, code = start_challenge(request.user, account.handle)
            except VerificationError as exc:
                account.delete()
                return Response({"detail": str(exc), exc.field: [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
            payload["verification"] = {
                "challenge_id": challenge.id,
                "code": code,
                "handle": challenge.handle,
                "expires_at": challenge.expires_at,
                "profile_url": f"https://codeforces.com/profile/{challenge.handle}",
            }
        return Response(payload, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="auto-sync", throttle_classes=[AutoSyncThrottle])
    def auto_sync(self, request):
        """Sync connected accounts on app load, but only when their data is stale."""
        purge_unverified_accounts()
        minutes = max(int(settings.AUTO_SYNC_MIN_INTERVAL_MINUTES), 0)
        cutoff = timezone.now() - timedelta(minutes=minutes)
        accounts = list(self.get_queryset().filter(auto_sync=True))
        records = []
        for account in accounts:
            meta = PLATFORM_META.get(account.platform, {})
            if not meta.get("sync"):
                continue
            if minutes > 0 and account.last_synced_at and account.last_synced_at > cutoff:
                continue
            try:
                records.append(sync_account(account))
            except SyncError as exc:
                # A failed automatic sync must not break the page load.
                logger.warning("Auto sync failed for account %s: %s", account.pk, exc)
                continue
        try:
            from apps.contests.upcoming import sync_upcoming_contests

            sync_upcoming_contests()
        except Exception as exc:  # a contest refresh must never break the page
            logger.warning("Upcoming contest refresh failed: %s", exc)
        return Response({
            "synced": len(records),
            "records": SyncRecordSerializer(records, many=True).data,
            "accounts": self.get_serializer(self.get_queryset(), many=True).data,
        })

    @action(detail=False, methods=["get"])
    def catalog(self, request):
        return Response([
            {"platform": slug, **meta, "connected": self.get_queryset().filter(platform=slug).exists()}
            for slug, meta in PLATFORM_META.items()
        ])

    @action(detail=True, methods=["post"], throttle_classes=[SyncThrottle])
    def sync(self, request, pk=None):
        account = self.get_object()
        try:
            record = sync_account(account)
        except SyncError as exc:
            logger.warning("Sync failed for account %s: %s", account.pk, exc)
            account.refresh_from_db()
            return Response(
                {"detail": str(exc), "account": self.get_serializer(account).data},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        account.refresh_from_db()
        return Response({
            "record": SyncRecordSerializer(record).data,
            "account": self.get_serializer(account).data,
        })

    @action(detail=True, methods=["post"], url_path="profile-total")
    def profile_total(self, request, pk=None):
        """Store the solved total shown on the user's Codeforces profile.

        The public API has no profile total, and the profile page blocks
        automated reads. The user can keep the headline number equal to the
        Codeforces profile while the charts stay on the synced problems.
        """
        account = self.get_object()
        raw = request.data.get("value")
        if raw in (None, ""):
            value = None
        else:
            try:
                value = int(raw)
            except (TypeError, ValueError):
                raise ValidationError({"value": "Enter a whole number."})
            if value < 0 or value > 100_000:
                raise ValidationError({"value": "Enter a number between 0 and 100000."})
        metadata = dict(account.metadata or {})
        if value is None:
            metadata.pop("manual_solved_total", None)
        else:
            metadata["manual_solved_total"] = value
        account.metadata = metadata
        account.save(update_fields=["metadata", "updated_at"])
        return Response({"profile_solved": value, "account": self.get_serializer(account).data})

    @action(detail=True, methods=["post"])
    def import_data(self, request, pk=None):
        account = self.get_object()
        serializer = ManualImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            result = import_items(account, serializer.validated_data["items"])
        except SyncError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        account.refresh_from_db()
        return Response({"result": result, "account": self.get_serializer(account).data})

    @action(detail=True, methods=["get"])
    def records(self, request, pk=None):
        account = self.get_object()
        return Response(SyncRecordSerializer(account.sync_records.all()[:20], many=True).data)

    # ------------------------------------------------------------------
    # Codeforces ownership verification
    # ------------------------------------------------------------------

    def _challenge_payload(self, challenge):
        data = VerificationChallengeSerializer(challenge).data if challenge else None
        return data

    @action(detail=False, methods=["get"], url_path="verification")
    def verification(self, request):
        challenge, account = current_verification(request.user)
        return Response({
            "challenge": self._challenge_payload(challenge),
            "account": PlatformAccountSerializer(account).data if account else None,
            "verified": bool(account and account.is_verified),
        })

    @action(detail=False, methods=["post"], url_path="verification/start", throttle_classes=[VerificationThrottle])
    def verification_start(self, request):
        try:
            challenge, code = start_challenge(request.user, request.data.get("handle"))
        except VerificationError as exc:
            return Response({"detail": str(exc), exc.field: [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "code": code,
                "challenge": self._challenge_payload(challenge),
                "expires_at": challenge.expires_at,
                "instructions": [
                    "Open your Codeforces profile and go to settings.",
                    "Replace your First Name with the verification code.",
                    "Save the change and come back to CODEPULSE.",
                    "Press Verify Codeforces Account.",
                ],
                "profile_url": f"https://codeforces.com/profile/{challenge.handle}",
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=False, methods=["post"], url_path="verification/confirm", throttle_classes=[VerificationThrottle])
    def verification_confirm(self, request):
        try:
            result = verify_challenge(request.user, request.data.get("challenge_id"))
        except VerificationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except VerificationAPIError as exc:
            return Response(
                {"detail": f"Codeforces did not answer: {exc}", "code": "api_error"},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        challenge = result["challenge"]
        payload = {
            "status": result["status"],
            "challenge": self._challenge_payload(challenge),
            "attempts_left": result.get("attempts_left"),
            "sync_pending": result["status"] == "verified",
        }
        if result["status"] == "verified":
            payload["account"] = PlatformAccountSerializer(result["account"]).data
        else:
            payload["detail"] = (
                "The First Name on the Codeforces profile does not match this code. "
                "Check the code, save the change, and try again."
                if result["status"] == "mismatch"
                else "Verification failed."
            )
        return Response(payload)

    @action(detail=False, methods=["post"], url_path="verification/cancel")
    def verification_cancel(self, request):
        try:
            challenge = cancel_challenge(request.user, request.data.get("challenge_id"))
        except VerificationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"challenge": self._challenge_payload(challenge)})

    @action(detail=False, methods=["post"], url_path="verification/restored")
    def verification_restored(self, request):
        """Record that the user put the original First Name back."""
        try:
            challenge = mark_first_name_restored(request.user, request.data.get("challenge_id"))
        except VerificationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response({"challenge": self._challenge_payload(challenge)})
