from datetime import date

from django.http import HttpResponse
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.contests.models import Contest
from apps.goals.models import Goal
from apps.problems.models import Problem

from .modules import get_module_states, is_module_enabled
from .services.analytics import analytics, overview
from .services.plan import daily_plan
from .services.recap_cards import render_recap_card
from .services.recaps import build_recap, recap_history
from .services.reports import (
    freeze_streak_day,
    streak_calendar,
    weak_topics,
    weekly_summary,
)


class OverviewView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(overview(request.user))


class AnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(analytics(request.user))


class DailyPlanView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(daily_plan(request.user))


class WeakTopicsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(weak_topics(request.user))


class StreakView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(streak_calendar(request.user))


class StreakFreezeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        raw = request.data.get("date")
        try:
            day = date.fromisoformat(str(raw)) if raw else None
            if day is None:
                raise ValueError("Use a date like 2026-12-28.")
            freeze_streak_day(request.user, day)
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(streak_calendar(request.user))


class WeeklySummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(weekly_summary(request.user))


class RecapView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        kind = request.query_params.get("kind") or "weekly"
        try:
            recap = build_recap(request.user, kind, request.query_params.get("period"))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response(recap)


class RecapHistoryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        kind = request.query_params.get("kind") or "weekly"
        if kind not in ("weekly", "monthly"):
            return Response({"detail": "kind must be weekly or monthly."}, status=400)
        return Response({"results": recap_history(request.user, kind)})


class RecapCardView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        kind = request.query_params.get("kind") or "weekly"
        try:
            recap = build_recap(request.user, kind, request.query_params.get("period"))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        fields = [
            item.strip() for item in (request.query_params.get("fields") or "").split(",") if item.strip()
        ] or None
        show_name = request.query_params.get("name") != "0"
        png = render_recap_card(request.user, recap, fields, show_name)
        response = HttpResponse(png, content_type="image/png")
        response["Content-Disposition"] = f'inline; filename="codepulse-{kind}-recap.png"'
        return response


class SiteModulesView(APIView):
    """Public list of website sections and their on/off state."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"modules": get_module_states()})


class SearchView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        query = (request.query_params.get("q") or "").strip()
        if len(query) < 2:
            return Response({"query": query, "problems": [], "goals": [], "contests": []})
        problems = (
            Problem.objects.filter(user=request.user, title__icontains=query)[:5]
            if is_module_enabled("problems")
            else []
        )
        goals = (
            Goal.objects.filter(user=request.user, title__icontains=query)[:5]
            if is_module_enabled("goals")
            else []
        )
        contests = (
            Contest.objects.filter(user=request.user, name__icontains=query)[:5]
            if is_module_enabled("contests")
            else []
        )
        return Response({
            "query": query,
            "problems": [
                {"id": item.id, "title": item.title, "status": item.status, "platform": item.platform}
                for item in problems
            ],
            "goals": [{"id": item.id, "title": item.title, "status": item.status} for item in goals],
            "contests": [
                {"id": item.id, "title": item.name, "start_at": item.start_at.isoformat()}
                for item in contests
            ],
        })


class PingView(APIView):
    """Lightweight public check that does not touch the database."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response({"status": "ok"})


class HealthView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        from django.db import connection
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            database = "ok"
        except Exception:
            database = "unavailable"
        return Response({"status": "ok" if database == "ok" else "degraded", "database": database})
