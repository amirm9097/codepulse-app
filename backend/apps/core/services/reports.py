"""Weak topic report, streak calendar, and weekly summary.

Every value comes from stored records: problems, attempts, contests,
rating history, goals, and streak freezes.
"""
from collections import Counter
from datetime import date, datetime, time, timedelta
from urllib.parse import quote_plus

from django.db import IntegrityError
from django.db.models import F, Sum
from django.utils import timezone

from apps.goals.models import Goal, GoalProgress
from apps.goals.services import goal_value
from apps.problems.models import Problem
from apps.reviews.models import ReviewEvent

from ..models import StreakFreeze
from .analytics import _local_dates, _solved_times, current_streak, topic_stats
from .recaps import build_recap
from .weeks import week_start

MAX_FREEZES_PER_WINDOW = 2
FREEZE_WINDOW_DAYS = 7
FREEZE_LIMIT_DAYS = 30


# ---------- weak topics ----------

def _practice_url(topic):
    return f"https://codeforces.com/problemset?tags={quote_plus(topic)}"


def weak_topics(user, limit=8):
    """Topics with open problems or a low solve rate, easiest to improve first."""
    rows = topic_stats(user)
    weak = []
    for row in rows:
        open_count = row["unsolved"] + row["attempted"]
        if open_count == 0 and row["rate"] >= 80:
            continue
        weak.append(row)
    weak.sort(
        key=lambda row: (
            row["rate"],
            -(row["unsolved"] + row["attempted"]),
            -row["total"],
            row["topic"].lower(),
        )
    )
    result = []
    for row in weak[:limit]:
        candidates = (
            Problem.objects.filter(
                user=user,
                status__in=[Problem.Status.UNSOLVED, Problem.Status.ATTEMPTED],
            )
            .filter(topics__icontains=row["topic"])
            .order_by(F("rating").asc(nulls_last=True), "-updated_at")[:3]
        )
        result.append({
            **row,
            "open": row["unsolved"] + row["attempted"],
            "practice_url": _practice_url(row["topic"]),
            "problems": [
                {
                    "id": problem.id,
                    "title": problem.title,
                    "url": problem.url,
                    "difficulty": problem.difficulty,
                    "rating": problem.rating,
                    "status": problem.status,
                    "platform": problem.platform,
                }
                for problem in candidates
            ],
        })
    return {
        "generated_at": timezone.now().isoformat(),
        "total_topics": len(rows),
        "weak_topics": result,
    }


# ---------- streak calendar ----------

def frozen_dates(user):
    return list(StreakFreeze.objects.filter(user=user).values_list("date", flat=True))


def longest_streak(dates):
    unique = sorted(set(dates))
    best = 0
    run = 0
    previous = None
    for day in unique:
        if previous is not None and day - previous == timedelta(days=1):
            run += 1
        else:
            run = 1
        best = max(best, run)
        previous = day
    return best


def _freezes_used_recently(user, today):
    return StreakFreeze.objects.filter(
        user=user, date__gte=today - timedelta(days=FREEZE_LIMIT_DAYS - 1)
    ).count()


def _is_freezeable(day, today, has_solved, frozen, freezes_used):
    return (
        today - timedelta(days=FREEZE_WINDOW_DAYS) <= day < today
        and not has_solved
        and day not in frozen
        and freezes_used < MAX_FREEZES_PER_WINDOW
    )


def streak_calendar(user, weeks=12):
    today = timezone.localdate()
    current_week = week_start(today)
    start = current_week - timedelta(weeks=weeks - 1)
    end = current_week + timedelta(days=6)
    counts = Counter(_local_dates(_solved_times(user)))
    frozen = set(frozen_dates(user))
    freezes_used = _freezes_used_recently(user, today)
    days = []
    can_freeze = []
    for offset in range((end - start).days + 1):
        day = start + timedelta(days=offset)
        count = counts.get(day, 0)
        is_frozen = day in frozen
        freezeable = _is_freezeable(day, today, count > 0, frozen, freezes_used)
        if freezeable:
            can_freeze.append(day.isoformat())
        days.append({
            "date": day.isoformat(),
            "count": count,
            "frozen": is_frozen,
            "active": count > 0 or is_frozen,
            "future": day > today,
            "freezeable": freezeable,
        })
    active = list(counts.keys()) + list(frozen)
    return {
        "generated_at": timezone.now().isoformat(),
        "today": today.isoformat(),
        "week_start": start.isoformat(),
        "weeks": weeks,
        "current_streak": current_streak(active),
        "longest_streak": longest_streak(active),
        "freezes_left": max(0, MAX_FREEZES_PER_WINDOW - freezes_used),
        "max_freezes": MAX_FREEZES_PER_WINDOW,
        "freeze_limit_days": FREEZE_LIMIT_DAYS,
        "freeze_window_days": FREEZE_WINDOW_DAYS,
        "days": days,
        "can_freeze": can_freeze,
    }


def freeze_streak_day(user, day):
    if not isinstance(day, date):
        raise ValueError("Use a date like 2026-12-28.")
    today = timezone.localdate()
    if day >= today:
        raise ValueError("You can freeze only a past day.")
    if day < today - timedelta(days=FREEZE_WINDOW_DAYS):
        raise ValueError(f"You can freeze only a day from the last {FREEZE_WINDOW_DAYS} days.")
    if day in set(_local_dates(_solved_times(user))):
        raise ValueError("This day already has solved problems.")
    if StreakFreeze.objects.filter(user=user, date=day).exists():
        raise ValueError("This day is already frozen.")
    if _freezes_used_recently(user, today) >= MAX_FREEZES_PER_WINDOW:
        raise ValueError(
            f"You can use {MAX_FREEZES_PER_WINDOW} freezes in {FREEZE_LIMIT_DAYS} days."
        )
    try:
        StreakFreeze.objects.create(user=user, date=day)
    except IntegrityError as exc:
        raise ValueError("This day is already frozen.") from exc
    return day


# ---------- weekly summary ----------

def _week_bounds(day):
    start_day = week_start(day)
    start = timezone.make_aware(datetime.combine(start_day, time.min))
    end = timezone.make_aware(datetime.combine(start_day + timedelta(days=7), time.min))
    return start_day, start, end


def _goal_week_delta(user, goal, start, end, recap):
    if not goal.track_solved_total:
        return (
            GoalProgress.objects.filter(
                goal=goal, created_at__gte=start, created_at__lt=end
            ).aggregate(total=Sum("amount"))["total"]
            or 0
        )
    if goal.category == Goal.Category.RATING:
        return recap["rating"]["change"] or 0
    if goal.category == Goal.Category.CONTEST:
        return recap["contests"]["count"]
    if goal.category == Goal.Category.TOPIC:
        wanted = (goal.topic or "").strip().lower()
        if not wanted:
            return 0
        solved = Problem.objects.filter(
            user=user, status=Problem.Status.SOLVED, solved_at__gte=start, solved_at__lt=end
        )
        return sum(
            1
            for topics in solved.values_list("topics", flat=True)
            if any(wanted in str(item).lower() for item in (topics or []))
        )
    if goal.category == Goal.Category.REVIEW:
        return ReviewEvent.objects.filter(
            review__user=user, reviewed_at__gte=start, reviewed_at__lt=end
        ).count()
    return recap["solved"]


def weekly_summary(user):
    today = timezone.localdate()
    recap = build_recap(user, "weekly")
    start_day, start, end = _week_bounds(today)
    solved_times = list(
        Problem.objects.filter(
            user=user,
            status=Problem.Status.SOLVED,
            solved_at__gte=start,
            solved_at__lt=end,
        ).values_list("solved_at", flat=True)
    )
    active_days = len({timezone.localtime(value).date() for value in solved_times})

    goals = []
    for goal in Goal.objects.filter(user=user, status=Goal.Status.ACTIVE).order_by(
        "deadline", "-created_at"
    )[:6]:
        current = goal_value(goal)
        goals.append({
            "id": goal.id,
            "title": goal.title,
            "category": goal.category,
            "current_value": current,
            "target_value": goal.target_value,
            "progress_percent": min(100, round(current / goal.target_value * 100))
            if goal.target_value
            else 0,
            "week_delta": _goal_week_delta(user, goal, start, end, recap),
            "deadline": goal.deadline.isoformat() if goal.deadline else None,
        })

    return {
        "generated_at": timezone.now().isoformat(),
        "label": recap["label"],
        "start": recap["start"],
        "end": recap["end"],
        "solved": recap["solved"],
        "previous_solved": recap["previous"]["solved"],
        "change": recap["change"]["solved"],
        "attempted": recap["attempted"],
        "failed_attempts": recap["failed_attempts"],
        "acceptance": recap["acceptance"],
        "acceptance_change": recap["change"]["acceptance"],
        "active_days": active_days,
        "rating": recap["rating"],
        "contests": recap["contests"],
        "strongest_topics": recap["strongest_topics"],
        "goals": goals,
        "has_data": recap["has_data"],
    }
