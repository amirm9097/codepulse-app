from datetime import datetime, timedelta, timezone as dt_timezone

from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.integrations.codeforces import CodeforcesError

from .models import (
    Contest, ContestProblem, PlatformContestRegistration, RatingHistory, UpcomingContest,
)
from .serializers import ContestProblemSerializer, ContestSerializer, RatingHistorySerializer
from .upcoming import sync_upcoming_contests


class ContestViewSet(viewsets.ModelViewSet):
    serializer_class = ContestSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "platform", "reminder"]
    search_fields = ["name", "notes", "external_id"]
    ordering_fields = ["start_at", "rank", "rating_change", "created_at"]

    def get_queryset(self):
        return Contest.objects.filter(user=self.request.user).prefetch_related("problems")

    def perform_create(self, serializer):
        contest = serializer.save(user=self.request.user)
        self._sync_rating_point(contest)

    def perform_update(self, serializer):
        contest = serializer.save()
        self._sync_rating_point(contest)

    def _sync_rating_point(self, contest):
        if contest.rating_after is None:
            return
        RatingHistory.objects.update_or_create(
            user=contest.user,
            platform=contest.platform,
            recorded_at=contest.start_at,
            defaults={"rating": contest.rating_after, "contest": contest, "rank": contest.rank},
        )

    @action(detail=True, methods=["get", "post", "delete"], url_path="problems")
    def contest_problems(self, request, pk=None):
        contest = self.get_object()
        if request.method == "POST":
            if "problem_id" in request.data:
                item = ContestProblem.objects.filter(contest=contest, pk=request.data["problem_id"]).first()
                if not item:
                    return Response({"detail": "Problem not found in this contest."}, status=status.HTTP_404_NOT_FOUND)
                item.solved = bool(request.data.get("solved", not item.solved))
                item.save(update_fields=["solved"])
            else:
                serializer = ContestProblemSerializer(data=request.data)
                serializer.is_valid(raise_exception=True)
                serializer.save(contest=contest)
            contest.solved_count = contest.problems.filter(solved=True).count()
            contest.save(update_fields=["solved_count", "updated_at"])
            return Response(ContestProblemSerializer(
                ContestProblem.objects.filter(contest=contest).order_by("name"), many=True
            ).data)
        if request.method == "DELETE":
            item = ContestProblem.objects.filter(contest=contest, pk=request.query_params.get("problem_id")).first()
            if item:
                item.delete()
                contest.solved_count = contest.problems.filter(solved=True).count()
                contest.save(update_fields=["solved_count", "updated_at"])
            return Response(status=status.HTTP_204_NO_CONTENT)
        return Response(ContestProblemSerializer(
            ContestProblem.objects.filter(contest=contest).order_by("name"), many=True
        ).data)

    @action(detail=False, methods=["get"])
    def upcoming(self, request):
        now = timezone.now()
        queryset = self.get_queryset().filter(start_at__gte=now).order_by("start_at")
        return Response(self.get_serializer(queryset, many=True).data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        queryset = self.get_queryset()
        data = queryset.aggregate(
            total=Count("id"),
            completed=Count("id", filter=Q(status=Contest.Status.COMPLETED)),
            upcoming=Count("id", filter=Q(start_at__gte=timezone.now())),
        )
        participated = queryset.filter(status=Contest.Status.COMPLETED, rank__isnull=False)
        best_rank = participated.order_by("rank").values_list("rank", flat=True).first()
        rating = participated.exclude(rating_after__isnull=True).order_by("-start_at").values_list("rating_after", flat=True).first()
        max_rating = RatingHistory.objects.filter(user=request.user).order_by("-rating").values_list("rating", flat=True).first()
        data.update({
            "best_rank": best_rank,
            "current_rating": rating,
            "max_rating": max_rating,
            "participated": participated.count(),
            "best_rating": max_rating,
        })
        return Response(data)

    @action(detail=False, methods=["get"])
    def rating_history(self, request):
        platform = request.query_params.get("platform")
        queryset = RatingHistory.objects.filter(user=request.user)
        if platform:
            queryset = queryset.filter(platform=platform)
        return Response(RatingHistorySerializer(queryset.order_by("recorded_at"), many=True).data)

    @action(detail=False, methods=["get"])
    def calendar(self, request):
        """Download the user's contests as a calendar file for any calendar app."""
        now = timezone.now()

        def stamp(value):
            return value.astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")

        def clean(text):
            return str(text or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//CODEPULSE//Contests//EN",
            "CALSCALE:GREGORIAN",
            "X-WR-CALNAME:CODEPULSE contests",
        ]
        contests = self.get_queryset().exclude(start_at__lt=now - timedelta(days=90))
        for contest in contests:
            end_at = contest.end_at or (contest.start_at + timedelta(hours=2))
            lines.extend([
                "BEGIN:VEVENT",
                f"UID:codepulse-contest-{contest.pk}@codepulse",
                f"DTSTAMP:{stamp(now)}",
                f"DTSTART:{stamp(contest.start_at)}",
                f"DTEND:{stamp(end_at)}",
                f"SUMMARY:{clean(contest.name)}",
                f"DESCRIPTION:{clean(f'{contest.platform.title()} contest tracked in CODEPULSE')}",
            ])
            if contest.url:
                lines.append(f"URL:{contest.url}")
            lines.append("END:VEVENT")
        lines.append("END:VCALENDAR")
        response = HttpResponse("\r\n".join(lines), content_type="text/calendar; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="codepulse-contests.ics"'
        return response

    @action(detail=False, methods=["get"], url_path="platform-upcoming")
    def platform_upcoming(self, request):
        """The shared Codeforces list. It is refreshed by auto-sync every 12 hours."""
        try:
            sync_upcoming_contests()
        except CodeforcesError:
            pass
        rows = UpcomingContest.objects.filter(start_at__gte=timezone.now())[:12]
        registered_ids = set(
            PlatformContestRegistration.objects.filter(
                user=request.user, platform="codeforces"
            ).values_list("external_id", flat=True)
        )
        return Response([
            {
                "id": row.pk,
                "external_id": row.external_id,
                "name": row.name,
                "url": row.url,
                "register_url": f"https://codeforces.com/contestRegistration/{row.external_id}",
                "start_at": row.start_at,
                "duration_minutes": row.duration_minutes,
                "kind": row.kind,
                "registered": row.external_id in registered_ids,
            }
            for row in rows
        ])

    @action(detail=False, methods=["post"], url_path="platform-register")
    def platform_register(self, request):
        """Remember that the user registered for a shared upcoming contest."""
        external_id = str(request.data.get("external_id") or "").strip()
        row = UpcomingContest.objects.filter(external_id=external_id).first()
        if not row:
            return Response({"detail": "Contest not found."}, status=status.HTTP_404_NOT_FOUND)
        registration, created = PlatformContestRegistration.objects.get_or_create(
            user=request.user,
            platform="codeforces",
            external_id=external_id,
            defaults={
                "contest_name": row.name,
                "url": row.url,
                "start_at": row.start_at,
            },
        )
        return Response(
            {"registered": True, "external_id": external_id, "created": created},
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], url_path="sync-history")
    def sync_history(self, request):
        """Import the user's rated contests from Codeforces into the history tab."""
        from apps.competition.judging import verified_handle
        from apps.integrations.codeforces import fetch_contest_catalog, fetch_user_ratings

        handle = verified_handle(request.user)
        if not handle:
            return Response(
                {
                    "detail": "Verify your Codeforces account to sync contest history.",
                    "synced": 0,
                    "needs_verification": True,
                }
            )
        try:
            ratings = fetch_user_ratings(handle)
        except CodeforcesError as exc:
            return Response({"detail": str(exc), "synced": 0}, status=status.HTTP_502_BAD_GATEWAY)
        if not ratings:
            return Response({"synced": 0, "ratings_created": 0})
        catalog = fetch_contest_catalog()
        synced = 0
        ratings_created = 0
        for entry in ratings:
            if not isinstance(entry, dict):
                continue
            contest_id = entry.get("contestId")
            updated_at = entry.get("ratingUpdateTimeSeconds")
            if contest_id is None or not isinstance(updated_at, int):
                continue
            meta = catalog.get(contest_id, {})
            start_timestamp = meta.get("startTimeSeconds") or updated_at
            start_at = datetime.fromtimestamp(start_timestamp, tz=dt_timezone.utc)
            duration = meta.get("durationSeconds")
            defaults = {
                "name": entry.get("contestName") or meta.get("name") or f"Codeforces contest {contest_id}",
                "url": f"https://codeforces.com/contest/{contest_id}",
                "start_at": start_at,
                "status": Contest.Status.COMPLETED,
                "rank": entry.get("rank"),
                "rating_before": entry.get("oldRating"),
                "rating_after": entry.get("newRating"),
            }
            if isinstance(duration, int) and duration > 0:
                defaults["end_at"] = start_at + timedelta(seconds=duration)
            contest, _ = Contest.objects.update_or_create(
                user=request.user,
                platform="codeforces",
                external_id=str(contest_id),
                defaults=defaults,
            )
            when = datetime.fromtimestamp(updated_at, tz=dt_timezone.utc)
            _, was_created = RatingHistory.objects.update_or_create(
                user=request.user,
                platform="codeforces",
                recorded_at=when,
                defaults={"rating": entry.get("newRating") or 0, "rank": entry.get("rank"), "contest": contest},
            )
            ratings_created += 1 if was_created else 0
            synced += 1
        return Response({"synced": synced, "ratings_created": ratings_created})

    @action(detail=False, methods=["get"])
    def discover(self, request):
        platform = request.query_params.get("platform", "codeforces")
        if platform != "codeforces":
            return Response({
                "source": platform,
                "supported": False,
                "detail": "Automatic contest discovery is only available for Codeforces. Add contests manually for this platform.",
                "contests": [],
            })
        try:
            sync_upcoming_contests()
        except CodeforcesError as exc:
            return Response(
                {"source": "codeforces", "supported": True, "detail": str(exc), "contests": []},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        contests = [
            {
                "name": row.name,
                "platform": "codeforces",
                "external_id": row.external_id,
                "url": row.url,
                "start_at": row.start_at.isoformat(),
                "duration_minutes": row.duration_minutes,
                "kind": row.kind,
            }
            for row in UpcomingContest.objects.filter(start_at__gte=timezone.now())[:12]
        ]
        return Response({"source": "codeforces", "supported": True, "detail": "", "contests": contests})


class RatingHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = RatingHistorySerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["platform"]
    ordering_fields = ["recorded_at", "rating"]

    def get_queryset(self):
        return RatingHistory.objects.filter(user=self.request.user)
