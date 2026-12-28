"""Smart reminders for streaks, due reviews, and weak topics.

Each reminder is created at most once per day. The notifications list endpoint
calls this service, so the website and the desktop/mobile apps receive the
reminders through the existing notification poll.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

from apps.core.services.analytics import (
    _local_dates,
    _solved_times,
    current_streak,
    streak_dates,
)
from apps.core.services.reports import weak_topics
from apps.problems.models import Problem
from apps.reviews.models import Review

from .models import Notification
from .services import notify, preferences_for

STREAK_REMINDER_HOUR = 18
WEAK_TOPIC_IDLE_DAYS = 7


def _user_timezone(prefs):
    try:
        return ZoneInfo(prefs.timezone or settings.TIME_ZONE)
    except Exception:
        return ZoneInfo("UTC")


def _local_day_start(now, tz):
    local_now = timezone.localtime(now, tz)
    start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(ZoneInfo("UTC")), local_now


def _created_today(user, kind, url, now, tz):
    day_start, _ = _local_day_start(now, tz)
    day_end = day_start + timedelta(days=1)
    return Notification.objects.filter(
        user=user,
        kind=kind,
        url=url,
        created_at__gte=day_start,
        created_at__lt=day_end,
    ).exists()


def _latest_topic_days(user, local_today):
    latest = {}
    for topics, solved_at in (
        Problem.objects.filter(user=user, status=Problem.Status.SOLVED, solved_at__isnull=False)
        .values_list("topics", "solved_at")
    ):
        day = timezone.localtime(solved_at).date()
        for raw in topics or []:
            topic = str(raw).strip().lower()
            if not topic:
                continue
            if topic not in latest or day > latest[topic]:
                latest[topic] = day
    return {topic: (local_today - day).days for topic, day in latest.items()}


def generate_smart_reminders(user, now=None):
    """Create today's smart reminders and return the new notification rows."""
    now = now or timezone.now()
    prefs = preferences_for(user)
    tz = _user_timezone(prefs)
    _, local_now = _local_day_start(now, tz)
    local_today = local_now.date()
    created = []

    def add(kind, title, message, url):
        if _created_today(user, kind, url, now, tz):
            return
        item = notify(user, title, message, kind=kind, url=url)
        if item is not None:
            created.append(item)

    due_reviews = Review.objects.filter(user=user, due_at__lte=now).count()
    if due_reviews:
        add(
            Notification.Kind.REVIEW,
            "Reviews are due",
            f"{due_reviews} problem(s) are waiting in your review queue.",
            "/reviews",
        )

    solved_dates = _local_dates(_solved_times(user))
    streak = current_streak(streak_dates(user))
    if (
        local_now.hour >= STREAK_REMINDER_HOUR
        and streak > 0
        and local_today not in solved_dates
    ):
        add(
            Notification.Kind.DAILY,
            "Keep your streak alive",
            f"Solve one problem today to keep your {streak}-day streak.",
            "/streak",
        )

    report = weak_topics(user)
    latest_days = _latest_topic_days(user, local_today)
    for row in report["weak_topics"]:
        if row["open"] <= 0:
            continue
        topic_key = row["topic"].strip().lower()
        last_days = latest_days.get(topic_key)
        if last_days is not None and last_days < WEAK_TOPIC_IDLE_DAYS:
            continue
        add(
            Notification.Kind.LEARNING,
            "Practice a weak topic",
            f"{row['topic']} is at {row['rate']}% solved and needs practice.",
            "/weak-topics",
        )
        break

    return created
