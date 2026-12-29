"""Aggregations computed from stored user records.

Nothing in this module invents data: every number comes from problems,
attempts, reviews, goals, contests, or rating history.
"""
from collections import Counter, defaultdict
from datetime import timedelta
from statistics import mean, median

from django.db.models import Count, Q
from django.utils import timezone

from apps.contests.models import Contest, RatingHistory, UpcomingContest
from apps.goals.models import Goal
from apps.goals.services import goal_value
from apps.integrations.models import PlatformAccount
from .weeks import week_start
from apps.problems.models import Problem, ProblemAttempt
from apps.reviews.models import Review, ReviewEvent

DIFFICULTIES = ["easy", "medium", "hard", "unknown"]


def _clamp(value, low=0, high=100):
    return max(low, min(high, value))


def current_streak(dates):
    """Length of the run of consecutive days ending today or yesterday."""
    if not dates:
        return 0
    unique = sorted({d for d in dates}, reverse=True)
    today = timezone.localdate()
    if unique[0] not in (today, today - timedelta(days=1)):
        return 0
    streak = 1
    previous = unique[0]
    for day in unique[1:]:
        if previous - day == timedelta(days=1):
            streak += 1
            previous = day
        else:
            break
    return streak


MANUAL_SOLVED_KEY = "manual_solved_total"


def profile_solved_total(user):
    """Return the Codeforces profile solved total the user entered, if any.

    Codeforces blocks automated reads of the profile page, so the counter the
    user sees on their profile cannot be fetched reliably. The public API
    returns solved problems, which the activity charts use. This value only
    replaces the headline number, never the stored problems.
    """
    account = PlatformAccount.objects.filter(
        user=user, platform=PlatformAccount.Platform.CODEFORCES
    ).first()
    if not account:
        return None
    value = (account.metadata or {}).get(MANUAL_SOLVED_KEY)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def solved_total(user):
    """Count the solved problems stored in CODEPULSE.

    This is the same source as the activity charts and weekly summary. Do not
    replace it with the profile counter scraped from Codeforces: that counter
    can be stale or can differ from the synced records.
    """
    return Problem.objects.filter(user=user, status=Problem.Status.SOLVED).count()


def _solved_times(user):
    """Timestamps of solved problems, loaded once for all activity views."""
    return list(
        Problem.objects.filter(
            user=user, status=Problem.Status.SOLVED, solved_at__isnull=False
        ).values_list("solved_at", flat=True)
    )


def _local_dates(times):
    return [timezone.localtime(value).date() for value in times]


def streak_dates(user, solved_times=None):
    """Solved days plus frozen days, used for streak calculations."""
    if solved_times is None:
        solved_times = _solved_times(user)
    dates = set(_local_dates(solved_times))
    from ..models import StreakFreeze

    dates.update(StreakFreeze.objects.filter(user=user).values_list("date", flat=True))
    return list(dates)


def _this_week_count(solved_times):
    start = week_start(timezone.localdate())
    return sum(
        1 for value in solved_times
        if timezone.localtime(value).date() >= start
    )


def user_headline_stats(user, solved_times=None):
    problems = Problem.objects.filter(user=user)
    solved = problems.filter(status=Problem.Status.SOLVED)
    ratings = RatingHistory.objects.filter(user=user).order_by("recorded_at")
    latest = ratings.last()
    best = ratings.order_by("-rating").first()
    if solved_times is None:
        solved_times = _solved_times(user)
    return {
        "solved": solved.count(),
        "profile_solved": profile_solved_total(user),
        "tracked": problems.count(),
        "solved_this_week": _this_week_count(solved_times),
        "current_rating": latest.rating if latest else None,
        "rating_platform": latest.platform if latest else None,
        "max_rating": best.rating if best else None,
        "streak": current_streak(streak_dates(user, solved_times)),
    }


def rating_series(user, platform=None):
    queryset = RatingHistory.objects.filter(user=user)
    if platform:
        queryset = queryset.filter(platform=platform)
    return [
        {
            "date": entry.recorded_at.date().isoformat(),
            "rating": entry.rating,
            "platform": entry.platform,
            "rank": entry.rank,
        }
        for entry in queryset.order_by("recorded_at")
    ]


def solved_by_rating(user):
    """Count solved problems for each official rating value."""
    rows = (
        Problem.objects.filter(user=user, status=Problem.Status.SOLVED)
        .exclude(rating=None)
        .values("rating")
        .annotate(count=Count("id"))
        .order_by("rating")
    )
    return [{"rating": row["rating"], "count": row["count"]} for row in rows]


def unrated_solved(user):
    return Problem.objects.filter(
        user=user, status=Problem.Status.SOLVED, rating__isnull=True
    ).count()


def topic_stats(user):
    topics = defaultdict(lambda: {"total": 0, "solved": 0, "attempted": 0, "unsolved": 0})
    for problem in Problem.objects.filter(user=user).only("topics", "status"):
        for raw in problem.topics or []:
            topic = str(raw).strip()
            if not topic:
                continue
            entry = topics[topic]
            entry["total"] += 1
            if problem.status == Problem.Status.SOLVED:
                entry["solved"] += 1
            elif problem.status == Problem.Status.ATTEMPTED:
                entry["attempted"] += 1
            else:
                entry["unsolved"] += 1
    rows = []
    for topic, data in topics.items():
        rows.append({
            "topic": topic,
            **data,
            "rate": round(data["solved"] / data["total"] * 100) if data["total"] else 0,
        })
    return sorted(rows, key=lambda row: (-row["total"], row["topic"].lower()))


def weekly_activity(user, days=7, solved_times=None):
    """Return the current Saturday-Friday week."""
    start = week_start(timezone.localdate())
    if solved_times is None:
        solved_times = _solved_times(user)
    counts = Counter(_local_dates(solved_times))
    return [
        {
            "date": (start + timedelta(days=index)).isoformat(),
            "count": counts.get(start + timedelta(days=index), 0),
        }
        for index in range(days)
    ]


def monthly_progress(user, months=6, solved_times=None):
    today = timezone.localdate()
    points = []
    year, month = today.year, today.month
    for _ in range(months):
        points.append((year, month))
        month -= 1
        if month == 0:
            month = 12
            year -= 1
    points.reverse()
    if solved_times is None:
        solved_times = _solved_times(user)
    counts = Counter()
    for local in _local_dates(solved_times):
        counts[(local.year, local.month)] += 1
    return [
        {"month": f"{year:04d}-{month:02d}", "count": counts.get((year, month), 0)}
        for year, month in points
    ]


def heatmap(user, days=365, solved_times=None):
    """Return full Saturday-Friday weeks that cover about one year."""
    weeks = max(1, (days + 6) // 7)
    start = week_start(timezone.localdate()) - timedelta(weeks=weeks - 1)
    if solved_times is None:
        solved_times = _solved_times(user)
    counts = Counter(_local_dates(solved_times))
    return [
        {"date": (start + timedelta(days=index)).isoformat(), "count": counts.get(start + timedelta(days=index), 0)}
        for index in range(weeks * 7)
    ]


def team_headline_stats(user_ids):
    """Headline stats for many users in a fixed number of queries."""
    ids = list(dict.fromkeys(user_ids))
    if not ids:
        return {}
    solved_counts = {
        row["user_id"]: row["count"]
        for row in Problem.objects.filter(user_id__in=ids, status=Problem.Status.SOLVED)
        .values("user_id")
        .annotate(count=Count("id"))
    }
    times = defaultdict(list)
    for user_id, solved_at in Problem.objects.filter(
        user_id__in=ids, status=Problem.Status.SOLVED, solved_at__isnull=False
    ).values_list("user_id", "solved_at"):
        times[user_id].append(solved_at)
    latest_rating = {}
    max_rating = {}
    for row in RatingHistory.objects.filter(user_id__in=ids).order_by("recorded_at").values(
        "user_id", "rating"
    ):
        latest_rating[row["user_id"]] = row["rating"]
        current_max = max_rating.get(row["user_id"])
        max_rating[row["user_id"]] = row["rating"] if current_max is None else max(current_max, row["rating"])
    from ..models import StreakFreeze

    frozen = defaultdict(list)
    for user_id, day in StreakFreeze.objects.filter(user_id__in=ids).values_list("user_id", "date"):
        frozen[user_id].append(day)
    result = {}
    for user_id in ids:
        user_times = times.get(user_id, [])
        result[user_id] = {
            "solved": solved_counts.get(user_id, 0),
            "profile_solved": None,
            "solved_this_week": _this_week_count(user_times),
            "streak": current_streak(_local_dates(user_times) + frozen.get(user_id, [])),
            "current_rating": latest_rating.get(user_id),
            "max_rating": max_rating.get(user_id),
        }
    return result


def recent_activity(user, limit=12):
    events = []
    for problem in Problem.objects.filter(user=user, solved_at__isnull=False).order_by("-solved_at")[:limit]:
        events.append({
            "type": "solved",
            "title": problem.title,
            "problem_id": problem.id,
            "at": problem.solved_at,
        })
    for attempt in ProblemAttempt.objects.filter(problem__user=user).select_related("problem")[:limit]:
        events.append({
            "type": "attempt",
            "title": attempt.problem.title,
            "problem_id": attempt.problem_id,
            "outcome": attempt.outcome,
            "at": attempt.created_at,
        })
    from apps.goals.models import GoalProgress
    for log in GoalProgress.objects.filter(goal__user=user).select_related("goal")[:limit]:
        events.append({
            "type": "goal",
            "title": log.goal.title,
            "goal_id": log.goal_id,
            "amount": log.amount,
            "at": log.created_at,
        })
    from apps.reviews.models import ReviewEvent
    for event in ReviewEvent.objects.filter(review__user=user).select_related("review__problem")[:limit]:
        events.append({
            "type": "review",
            "title": event.review.problem.title,
            "problem_id": event.review.problem_id,
            "rating": event.rating,
            "at": event.reviewed_at,
        })
    events.sort(key=lambda item: item["at"], reverse=True)
    return [
        {
            **item,
            "at": item["at"].isoformat(),
            # Only problem events have a related problem title; a goal is not a problem.
            "problem_title": None if item["type"] == "goal" else item["title"],
        }
        for item in events[:limit]
    ]


def recommendations(user, limit=4, topics=None):
    weak = [row for row in (topics if topics is not None else topic_stats(user)) if row["unsolved"] > 0]
    weak.sort(key=lambda row: (row["rate"], -row["unsolved"]))
    picked = []
    seen = set()
    for row in weak:
        candidates = Problem.objects.filter(
            user=user, status__in=[Problem.Status.UNSOLVED, Problem.Status.ATTEMPTED]
        ).filter(topics__icontains=row["topic"]).order_by("-updated_at")[:limit]
        for problem in candidates:
            if problem.id in seen:
                continue
            seen.add(problem.id)
            picked.append({
                "id": problem.id,
                "title": problem.title,
                "difficulty": problem.difficulty,
                "platform": problem.platform,
                "topic": row["topic"],
                "topic_rate": row["rate"],
                "reason": "weak_topic",
            })
            if len(picked) >= limit:
                return picked
    if len(picked) < limit:
        for problem in Problem.objects.filter(user=user, status=Problem.Status.UNSOLVED).order_by("-updated_at")[:limit]:
            if problem.id in seen:
                continue
            seen.add(problem.id)
            picked.append({
                "id": problem.id,
                "title": problem.title,
                "difficulty": problem.difficulty,
                "platform": problem.platform,
                "topic": "",
                "topic_rate": None,
                "reason": "unsolved",
            })
            if len(picked) >= limit:
                break
    return picked


def overview(user):
    problems = Problem.objects.filter(user=user)
    due_reviews = Review.objects.filter(user=user, due_at__lte=timezone.now()).count()
    active_goals = Goal.objects.filter(user=user, status=Goal.Status.ACTIVE).order_by("deadline", "-created_at")[:5]
    now = timezone.now()
    totals = problems.aggregate(
        tracked=Count("id"),
        solved=Count("id", filter=Q(status=Problem.Status.SOLVED)),
        attempted=Count("id", filter=Q(status=Problem.Status.ATTEMPTED)),
        unsolved=Count("id", filter=Q(status=Problem.Status.UNSOLVED)),
        needs_review=Count("id", filter=Q(status=Problem.Status.NEEDS_REVIEW)),
        bookmarked=Count("id", filter=Q(is_bookmarked=True)),
        unrated=Count("id", filter=Q(status=Problem.Status.SOLVED, rating__isnull=True)),
    )
    shared_upcoming = list(UpcomingContest.objects.filter(start_at__gte=now).order_by("start_at")[:5])
    upcoming_payload = [
        {
            "id": contest.pk,
            "name": contest.name,
            "platform": "codeforces",
            "start_at": contest.start_at.isoformat(),
            "url": contest.url,
            "reminder": False,
        }
        for contest in shared_upcoming
    ]
    if not upcoming_payload:
        upcoming_payload = [
            {
                "id": contest.id,
                "name": contest.name,
                "platform": contest.platform,
                "start_at": contest.start_at.isoformat(),
                "url": contest.url,
                "reminder": contest.reminder,
            }
            for contest in Contest.objects.filter(user=user, start_at__gte=now).order_by("start_at")[:5]
        ]
    rating_history = rating_series(user)
    latest_rating = rating_history[-1] if rating_history else None
    max_rating = max((point["rating"] for point in rating_history), default=None)
    solved_times = _solved_times(user)
    topics = topic_stats(user)
    return {
        "generated_at": now.isoformat(),
        "stats": {
            "tracked": totals["tracked"],
            "solved": totals["solved"],
            "profile_solved": profile_solved_total(user),
            "attempted": totals["attempted"],
            "unsolved": totals["unsolved"],
            "needs_review": totals["needs_review"],
            "bookmarked": totals["bookmarked"],
            "solved_this_week": _this_week_count(solved_times),
            "streak": current_streak(streak_dates(user, solved_times)),
            "current_rating": latest_rating["rating"] if latest_rating else None,
            "rating_platform": latest_rating["platform"] if latest_rating else None,
            "max_rating": max_rating,
            "reviews_due": due_reviews,
            "active_goals": Goal.objects.filter(user=user, status=Goal.Status.ACTIVE).count(),
        },
        "weekly_activity": weekly_activity(user, solved_times=solved_times),
        "monthly_progress": monthly_progress(user, solved_times=solved_times),
        "heatmap": heatmap(user, solved_times=solved_times),
        "rating_history": rating_history,
        "solved_by_rating": solved_by_rating(user),
        "unrated_solved": totals["unrated"],
        "topics": topics[:10],
        "recent_activity": recent_activity(user),
        "upcoming_contests": upcoming_payload,
        "active_goals": [
            {
                "id": goal.id,
                "title": goal.title,
                "current_value": goal_value(goal),
                "target_value": goal.target_value,
                "progress_percent": min(100, round(goal_value(goal) / goal.target_value * 100))
                if goal.target_value
                else 0,
                "deadline": goal.deadline.isoformat() if goal.deadline else None,
                "category": goal.category,
                "track_solved_total": goal.track_solved_total,
            }
            for goal in active_goals
        ],
        "recommendations": recommendations(user, topics=topics),
        "has_data": totals["tracked"] > 0 or Contest.objects.filter(user=user).exists(),
    }


def analytics(user):
    problems = Problem.objects.filter(user=user)
    solved = problems.filter(status=Problem.Status.SOLVED)
    attempts = ProblemAttempt.objects.filter(problem__user=user)
    totals = problems.aggregate(
        tracked=Count("id"),
        solved=Count("id", filter=Q(status=Problem.Status.SOLVED)),
        attempted=Count("id", filter=Q(status=Problem.Status.ATTEMPTED)),
        unsolved=Count("id", filter=Q(status=Problem.Status.UNSOLVED)),
        needs_review=Count("id", filter=Q(status=Problem.Status.NEEDS_REVIEW)),
        bookmarked=Count("id", filter=Q(is_bookmarked=True)),
        unrated=Count("id", filter=Q(status=Problem.Status.SOLVED, rating__isnull=True)),
    )
    reviewed = totals["solved"] + totals["attempted"]
    acceptance = round(totals["solved"] / reviewed * 100) if reviewed else None

    durations = list(
        problems.exclude(solving_time_minutes=None).values_list("solving_time_minutes", flat=True)
    )
    attempt_durations = list(
        attempts.exclude(duration_minutes=None).values_list("duration_minutes", flat=True)
    )
    all_durations = durations + attempt_durations

    difficulty_counts = defaultdict(dict)
    for row in problems.values("difficulty", "status").annotate(count=Count("id")):
        difficulty_counts[row["difficulty"]][row["status"]] = row["count"]
    difficulty_rows = []
    for difficulty in DIFFICULTIES:
        counts = difficulty_counts.get(difficulty, {})
        total = sum(counts.values())
        solved_count = counts.get(Problem.Status.SOLVED, 0)
        difficulty_rows.append({
            "difficulty": difficulty,
            "total": total,
            "solved": solved_count,
            "attempted": counts.get(Problem.Status.ATTEMPTED, 0),
            "rate": round(solved_count / total * 100) if total else 0,
        })

    topics = topic_stats(user)
    insights = []
    ranked = [row for row in topics if row["total"] >= 2]
    for row in sorted(ranked, key=lambda item: -item["rate"])[:3]:
        if row["solved"] > 0:
            insights.append({
                "kind": "strength",
                "topic": row["topic"],
                "rate": row["rate"],
                "solved": row["solved"],
                "total": row["total"],
            })
    for row in sorted(ranked, key=lambda item: item["rate"])[:3]:
        if row["unsolved"] > 0 or row["rate"] < 50:
            insights.append({
                "kind": "weakness",
                "topic": row["topic"],
                "rate": row["rate"],
                "solved": row["solved"],
                "total": row["total"],
            })
    if all_durations:
        insights.append({"kind": "average_time", "minutes": round(mean(all_durations))})
    due = Review.objects.filter(user=user, due_at__lte=timezone.now()).count()
    if due:
        insights.append({"kind": "reviews_due", "count": due})

    contests = Contest.objects.filter(user=user)
    ratings = rating_series(user)
    solved_times = _solved_times(user)
    rating_changes = list(contests.exclude(rating_change=None).values_list("rating_change", flat=True))
    return {
        "generated_at": timezone.now().isoformat(),
        "totals": {
            "tracked": totals["tracked"],
            "solved": totals["solved"],
            "profile_solved": None,
            "attempted": totals["attempted"],
            "unsolved": totals["unsolved"],
            "needs_review": totals["needs_review"],
            "bookmarked": totals["bookmarked"],
            "attempts": attempts.count(),
            "contests": contests.filter(status=Contest.Status.COMPLETED).count(),
            "reviews_completed": ReviewEvent.objects.filter(review__user=user).count(),
        },
        "acceptance_rate": acceptance,
        "solving_time": {
            "average": round(mean(all_durations)) if all_durations else None,
            "median": round(median(all_durations)) if all_durations else None,
            "samples": len(all_durations),
        },
        "weekly_activity": weekly_activity(user, solved_times=solved_times),
        "monthly_progress": monthly_progress(user, solved_times=solved_times),
        "heatmap": heatmap(user, solved_times=solved_times),
        "difficulty": difficulty_rows,
        "topics": topics,
        "rating_history": ratings,
        "solved_by_rating": solved_by_rating(user),
        "unrated_solved": totals["unrated"],
        "rating": {
            "current": ratings[-1]["rating"] if ratings else None,
            "best": max((point["rating"] for point in ratings), default=None),
            "platform": ratings[-1]["platform"] if ratings else None,
        },
        "insights": insights,
        "average_rating_change": round(mean(rating_changes)) if rating_changes else None,
    }
