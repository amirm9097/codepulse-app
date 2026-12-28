"""Weekly and monthly recaps from stored records.

Recaps are reproducible: they are calculated from the same records that
Performance Insights uses, so both always agree. Weeks run from Saturday to
Friday in the user's own timezone. Months are calendar months.
"""
from collections import Counter
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from apps.contests.models import Contest, RatingHistory
from apps.problems.models import Problem, ProblemAttempt

from .weeks import week_start

RECAP_FIELDS = (
    "solved", "attempted", "acceptance", "rating", "contests",
    "workout", "challenger", "bonus", "topics", "battles", "trophies",
)


def user_tz(user):
    name = getattr(getattr(user, "profile", None), "timezone", "") or settings.TIME_ZONE
    try:
        return ZoneInfo(name)
    except Exception:
        return ZoneInfo("UTC")


def parse_week(value):
    """Return the Saturday that starts the requested week.

    Accepts a date (YYYY-MM-DD) or an ISO week label (2026-W50). The ISO week
    label uses the Saturday of that ISO week.
    """
    if not value:
        return week_start(timezone.localdate())
    if "W" not in value:
        try:
            return week_start(date.fromisoformat(value))
        except ValueError:
            raise ValueError("Use a date like 2026-12-19 or a week like 2026-W50.")
    try:
        year, week = value.split("-W")
        return date.fromisocalendar(int(year), int(week), 6)
    except (ValueError, AttributeError):
        raise ValueError("Use a date like 2026-12-19 or a week like 2026-W50.")


def parse_month(value):
    if not value:
        today = timezone.localdate()
        return date(today.year, today.month, 1)
    try:
        year, month = value.split("-")
        return date(int(year), int(month), 1)
    except (ValueError, AttributeError):
        raise ValueError("Use the month format 2026-11.")


def _range(start_day, end_day, tz):
    start = datetime.combine(start_day, time.min, tzinfo=tz)
    end = datetime.combine(end_day, time.max, tzinfo=tz)
    return start.astimezone(ZoneInfo("UTC")), end.astimezone(ZoneInfo("UTC"))


def _streak(dates):
    if not dates:
        return 0
    unique = sorted(set(dates), reverse=True)
    streak = 1
    previous = unique[0]
    for day in unique[1:]:
        if previous - day == timedelta(days=1):
            streak += 1
            previous = day
        else:
            break
    return streak


def _counts(user, start, end, tz):
    solved_rows = list(
        Problem.objects.filter(
            user=user, status=Problem.Status.SOLVED, solved_at__gte=start, solved_at__lte=end
        ).only("id", "topics", "rating", "difficulty", "solved_at", "title")
    )
    attempts = ProblemAttempt.objects.filter(
        problem__user=user, created_at__gte=start, created_at__lte=end
    )
    failed = attempts.exclude(outcome=ProblemAttempt.Outcome.SOLVED).count()
    successes = len(solved_rows)
    total = successes + failed
    topics = Counter()
    for problem in solved_rows:
        for tag in problem.topics or []:
            topic = str(tag).strip()
            if topic:
                topics[topic] += 1
    ratings = Counter()
    for problem in solved_rows:
        if problem.rating:
            ratings[problem.rating // 200 * 200] += 1
    return {
        "solved": successes,
        "failed_attempts": failed,
        "acceptance": round(successes / total * 100) if total else None,
        "topics": [{"topic": topic, "count": count} for topic, count in topics.most_common(8)],
        "difficulty_distribution": [
            {"band": f"{band}-{band + 199}", "count": count}
            for band, count in sorted(ratings.items())
        ],
        "solved_dates": [timezone.localtime(problem.solved_at, tz).date() for problem in solved_rows],
    }


def _rating_change(user, start, end):
    rows = list(
        RatingHistory.objects.filter(user=user, recorded_at__gte=start, recorded_at__lte=end)
        .order_by("recorded_at")
    )
    if not rows:
        return {"change": None, "start": None, "end": None, "contests": 0}
    # The first contest of a period starts from the last rating before the period.
    previous = (
        RatingHistory.objects.filter(user=user, recorded_at__lt=start)
        .order_by("-recorded_at")
        .first()
    )
    start_rating = previous.rating if previous else rows[0].rating
    return {
        "change": rows[-1].rating - start_rating,
        "start": start_rating,
        "end": rows[-1].rating,
        "contests": len(rows),
    }


def _daily_stages(user, start, end):
    from apps.daily.models import DailyStage

    rows = DailyStage.objects.filter(user=user, date__gte=start.date(), date__lte=end.date())
    counts = Counter()
    for row in rows:
        if row.status == DailyStage.Status.COMPLETED:
            counts[row.stage] += 1
    return {
        "workout": counts.get(DailyStage.Stage.WORKOUT, 0),
        "challenger": counts.get(DailyStage.Stage.CHALLENGER, 0),
        "bonus": counts.get(DailyStage.Stage.BONUS, 0),
    }


def _competition(user, start, end):
    try:
        from apps.competition.models import Battle, Trophy
    except Exception:
        return {"battles_played": 0, "battles_won": 0, "trophies": 0}
    battles = Battle.objects.filter(
        Q(player1=user) | Q(player2=user),
        status=Battle.Status.FINISHED,
        finished_at__gte=start,
        finished_at__lte=end,
    )
    played = battles.count()
    won = battles.filter(winner=user).count()
    trophies = Trophy.objects.filter(user=user, awarded_at__gte=start, awarded_at__lte=end).count()
    return {"battles_played": played, "battles_won": won, "trophies": trophies}


def _contests(user, start, end):
    rows = Contest.objects.filter(
        user=user, start_at__gte=start, start_at__lte=end, status=Contest.Status.COMPLETED
    )
    return {
        "count": rows.count(),
        "best_rank": rows.exclude(rank=None).order_by("rank").values_list("rank", flat=True).first(),
    }


def _learning(user, start, end):
    try:
        from apps.learning.models import LearningProgress
    except Exception:
        return {"topics_completed": 0}
    return {
        "topics_completed": LearningProgress.objects.filter(
            user=user, checkpoint_passed_at__gte=start, checkpoint_passed_at__lte=end
        ).count()
    }


def _personal_records(user):
    ratings = RatingHistory.objects.filter(user=user)
    best_rating = ratings.order_by("-rating").values_list("rating", flat=True).first()
    best_rank = (
        Contest.objects.filter(user=user).exclude(rank=None).order_by("rank")
        .values_list("rank", flat=True).first()
    )
    solved_dates = [
        timezone.localtime(value).date()
        for value in Problem.objects.filter(
            user=user, status=Problem.Status.SOLVED, solved_at__isnull=False
        ).values_list("solved_at", flat=True)
    ]
    from apps.core.models import StreakFreeze

    frozen_dates = list(StreakFreeze.objects.filter(user=user).values_list("date", flat=True))
    return {
        "best_rating": best_rating,
        "best_contests_rank": best_rank,
        "longest_streak_days": _streak(sorted(set(solved_dates) | set(frozen_dates), reverse=True)),
        "total_solved": len(solved_dates),
    }


def build_recap(user, kind="weekly", period=None):
    tz = user_tz(user)
    if kind == "weekly":
        start_day = parse_week(period)
        end_day = start_day + timedelta(days=6)
        length = 7
        label = f"Week of {start_day.isoformat()}"
    elif kind == "monthly":
        start_day = parse_month(period)
        next_month = (start_day.replace(day=28) + timedelta(days=4)).replace(day=1)
        end_day = next_month - timedelta(days=1)
        length = (end_day - start_day).days + 1
        label = start_day.strftime("%B %Y")
    else:
        raise ValueError("kind must be weekly or monthly.")

    start, end = _range(start_day, end_day, tz)
    previous_start_day = start_day - timedelta(days=length)
    previous_end_day = start_day - timedelta(days=1)
    previous_start, previous_end = _range(previous_start_day, previous_end_day, tz)

    current = _counts(user, start, end, tz)
    previous = _counts(user, previous_start, previous_end, tz)
    stages = _daily_stages(user, start, end)
    previous_stages = _daily_stages(user, previous_start, previous_end)
    competition = _competition(user, start, end)
    previous_competition = _competition(user, previous_start, previous_end)
    contests = _contests(user, start, end)
    learning = _learning(user, start, end)
    rating = _rating_change(user, start, end)

    strongest = sorted(current["topics"], key=lambda row: -row["count"])[:3]
    improved_topics = []
    previous_topics = {row["topic"]: row["count"] for row in previous["topics"]}
    for row in current["topics"]:
        if row["count"] > previous_topics.get(row["topic"], 0):
            improved_topics.append({
                "topic": row["topic"],
                "count": row["count"],
                "previous": previous_topics.get(row["topic"], 0),
            })

    return {
        "kind": kind,
        "label": label,
        "start": start_day.isoformat(),
        "end": end_day.isoformat(),
        "timezone": str(tz),
        "generated_at": timezone.now().isoformat(),
        "solved": current["solved"],
        "attempted": current["solved"] + current["failed_attempts"],
        "failed_attempts": current["failed_attempts"],
        "acceptance": current["acceptance"],
        "rating": rating,
        "contests": contests,
        "stages": stages,
        "topics": current["topics"],
        "strongest_topics": strongest,
        "improved_topics": improved_topics[:5],
        "difficulty_distribution": current["difficulty_distribution"],
        "learning": learning,
        "competition": competition,
        "personal_records": _personal_records(user),
        "previous": {
            "label": "previous period",
            "solved": previous["solved"],
            "attempted": previous["solved"] + previous["failed_attempts"],
            "acceptance": previous["acceptance"],
            "stages": previous_stages,
            "competition": previous_competition,
            "rating_change": _rating_change(user, previous_start, previous_end)["change"],
        },
        "change": {
            "solved": current["solved"] - previous["solved"],
            "attempted": (current["solved"] + current["failed_attempts"])
            - (previous["solved"] + previous["failed_attempts"]),
            "acceptance": (
                None
                if current["acceptance"] is None or previous["acceptance"] is None
                else current["acceptance"] - previous["acceptance"]
            ),
        },
        "has_data": bool(current["solved"] or current["failed_attempts"] or stages["workout"]),
    }


def recap_history(user, kind="weekly", limit=12):
    """Recent periods that have at least one saved stage or solved problem."""
    rows = []
    day = timezone.localdate()
    if kind == "weekly":
        cursor = week_start(day)
        for _ in range(limit):
            period = cursor.isoformat()
            recap = build_recap(user, "weekly", period)
            if recap["has_data"]:
                rows.append({
                    "period": period,
                    "label": recap["label"],
                    "solved": recap["solved"],
                    "start": recap["start"],
                    "end": recap["end"],
                })
            cursor -= timedelta(days=7)
    else:
        cursor = day.replace(day=1)
        for _ in range(limit):
            period = cursor.strftime("%Y-%m")
            recap = build_recap(user, "monthly", period)
            if recap["has_data"]:
                rows.append({
                    "period": period,
                    "label": recap["label"],
                    "solved": recap["solved"],
                    "start": recap["start"],
                    "end": recap["end"],
                })
            cursor = (cursor - timedelta(days=1)).replace(day=1)
    return rows
