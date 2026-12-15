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
from apps.goals.services import goal_value, solved_total_for
from apps.integrations.models import PlatformAccount
from apps.problems.models import Problem, ProblemAttempt
from apps.reviews.models import Review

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


def profile_solved_total(user):
    """Return the solved total shown on the user's Codeforces profile."""
    account = PlatformAccount.objects.filter(
        user=user,
        platform=PlatformAccount.Platform.CODEFORCES,
        status=PlatformAccount.Status.CONNECTED,
    ).first()
    if not account:
        return None
    value = (account.metadata or {}).get("profile_solved_total")
    return value if isinstance(value, int) else None


def user_headline_stats(user):
    problems = Problem.objects.filter(user=user)
    solved = problems.filter(status=Problem.Status.SOLVED)
    week_ago = timezone.now() - timedelta(days=7)
    ratings = RatingHistory.objects.filter(user=user).order_by("recorded_at")
    latest = ratings.last()
    best = ratings.order_by("-rating").first()
    solved_dates = [p.solved_at for p in solved.exclude(solved_at=None).only("solved_at")]
    return {
        "solved": solved.count(),
        "profile_solved": profile_solved_total(user),
        "tracked": problems.count(),
        "solved_this_week": solved.filter(solved_at__gte=week_ago).count(),
        "current_rating": latest.rating if latest else None,
        "rating_platform": latest.platform if latest else None,
        "max_rating": best.rating if best else None,
        "streak": current_streak([timezone.localtime(d).date() for d in solved_dates]),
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


def weekly_activity(user, days=7):
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    counts = Counter()
    solved = Problem.objects.filter(user=user, status=Problem.Status.SOLVED, solved_at__date__gte=start)
    for solved_at in solved.values_list("solved_at", flat=True):
        counts[timezone.localtime(solved_at).date()] += 1
    return [
        {
            "date": (start + timedelta(days=index)).isoformat(),
            "count": counts.get(start + timedelta(days=index), 0),
        }
        for index in range(days)
    ]


def monthly_progress(user, months=6):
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
    counts = Counter()
    solved = Problem.objects.filter(user=user, status=Problem.Status.SOLVED, solved_at__isnull=False)
    for solved_at in solved.values_list("solved_at", flat=True):
        local = timezone.localtime(solved_at)
        counts[(local.year, local.month)] += 1
    return [
        {"month": f"{year:04d}-{month:02d}", "count": counts.get((year, month), 0)}
        for year, month in points
    ]


def heatmap(user, days=365):
    today = timezone.localdate()
    start = today - timedelta(days=days - 1)
    counts = Counter()
    solved = Problem.objects.filter(user=user, status=Problem.Status.SOLVED, solved_at__date__gte=start)
    for solved_at in solved.values_list("solved_at", flat=True):
        counts[timezone.localtime(solved_at).date()] += 1
    return [
        {"date": (start + timedelta(days=index)).isoformat(), "count": counts.get(start + timedelta(days=index), 0)}
        for index in range(days)
    ]


def recent_activity(user, limit=12):
    events = []
    problems = {p.id: p.title for p in Problem.objects.filter(user=user).only("id", "title")}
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
        {**item, "at": item["at"].isoformat(), "problem_title": problems.get(item.get("problem_id"))}
        for item in events[:limit]
    ]


def recommendations(user, limit=4):
    weak = [row for row in topic_stats(user) if row["unsolved"] > 0]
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
    solved = problems.filter(status=Problem.Status.SOLVED)
    due_reviews = Review.objects.filter(user=user, due_at__lte=timezone.now()).count()
    active_goals = Goal.objects.filter(user=user, status=Goal.Status.ACTIVE).order_by("deadline", "-created_at")[:5]
    solved_total = solved_total_for(user)
    now = timezone.now()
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
    ratings = RatingHistory.objects.filter(user=user).order_by("recorded_at")
    latest = ratings.last()
    best = ratings.order_by("-rating").first()
    headline = user_headline_stats(user)
    return {
        "generated_at": now.isoformat(),
        "stats": {
            "tracked": problems.count(),
            "solved": solved.count(),
            "profile_solved": headline["profile_solved"],
            "attempted": problems.filter(status=Problem.Status.ATTEMPTED).count(),
            "unsolved": problems.filter(status=Problem.Status.UNSOLVED).count(),
            "needs_review": problems.filter(status=Problem.Status.NEEDS_REVIEW).count(),
            "bookmarked": problems.filter(is_bookmarked=True).count(),
            "solved_this_week": headline["solved_this_week"],
            "streak": headline["streak"],
            "current_rating": headline["current_rating"],
            "rating_platform": headline["rating_platform"],
            "max_rating": headline["max_rating"],
            "reviews_due": due_reviews,
            "active_goals": Goal.objects.filter(user=user, status=Goal.Status.ACTIVE).count(),
        },
        "weekly_activity": weekly_activity(user),
        "monthly_progress": monthly_progress(user),
        "heatmap": heatmap(user),
        "rating_history": rating_series(user),
        "solved_by_rating": solved_by_rating(user),
        "unrated_solved": unrated_solved(user),
        "topics": topic_stats(user)[:10],
        "recent_activity": recent_activity(user),
        "upcoming_contests": upcoming_payload,
        "active_goals": [
            {
                "id": goal.id,
                "title": goal.title,
                "current_value": goal_value(goal, solved_total),
                "target_value": goal.target_value,
                "progress_percent": min(100, round(goal_value(goal, solved_total) / goal.target_value * 100))
                if goal.target_value
                else 0,
                "deadline": goal.deadline.isoformat() if goal.deadline else None,
                "category": goal.category,
                "track_solved_total": goal.track_solved_total,
            }
            for goal in active_goals
        ],
        "recommendations": recommendations(user),
        "has_data": problems.exists() or Contest.objects.filter(user=user).exists(),
    }


def analytics(user):
    problems = Problem.objects.filter(user=user)
    solved = problems.filter(status=Problem.Status.SOLVED)
    attempts = ProblemAttempt.objects.filter(problem__user=user)
    reviewed = solved.count() + problems.filter(status=Problem.Status.ATTEMPTED).count()
    acceptance = round(solved.count() / reviewed * 100) if reviewed else None

    durations = [
        value for value in problems.exclude(solving_time_minutes=None)
        .values_list("solving_time_minutes", flat=True)
    ]
    attempt_durations = [
        value for value in attempts.exclude(duration_minutes=None).values_list("duration_minutes", flat=True)
    ]
    all_durations = durations + attempt_durations

    difficulty_rows = []
    for difficulty in DIFFICULTIES:
        rows = problems.filter(difficulty=difficulty)
        total = rows.count()
        solved_count = rows.filter(status=Problem.Status.SOLVED).count()
        difficulty_rows.append({
            "difficulty": difficulty,
            "total": total,
            "solved": solved_count,
            "attempted": rows.filter(status=Problem.Status.ATTEMPTED).count(),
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
    return {
        "generated_at": timezone.now().isoformat(),
        "totals": {
            "tracked": problems.count(),
            "solved": solved.count(),
            "profile_solved": profile_solved_total(user),
            "attempted": problems.filter(status=Problem.Status.ATTEMPTED).count(),
            "unsolved": problems.filter(status=Problem.Status.UNSOLVED).count(),
            "needs_review": problems.filter(status=Problem.Status.NEEDS_REVIEW).count(),
            "bookmarked": problems.filter(is_bookmarked=True).count(),
            "attempts": attempts.count(),
            "contests": contests.filter(status=Contest.Status.COMPLETED).count(),
            "reviews_completed": sum(review.events.count() for review in Review.objects.filter(user=user).prefetch_related("events")),
        },
        "acceptance_rate": acceptance,
        "solving_time": {
            "average": round(mean(all_durations)) if all_durations else None,
            "median": round(median(all_durations)) if all_durations else None,
            "samples": len(all_durations),
        },
        "weekly_activity": weekly_activity(user),
        "monthly_progress": monthly_progress(user),
        "heatmap": heatmap(user),
        "difficulty": difficulty_rows,
        "topics": topics,
        "rating_history": ratings,
        "solved_by_rating": solved_by_rating(user),
        "unrated_solved": unrated_solved(user),
        "rating": {
            "current": ratings[-1]["rating"] if ratings else None,
            "best": max((point["rating"] for point in ratings), default=None),
            "platform": ratings[-1]["platform"] if ratings else None,
        },
        "insights": insights,
        "average_rating_change": round(mean(
            [c.rating_change for c in contests.exclude(rating_change=None)]
        )) if contests.exclude(rating_change=None).exists() else None,
    }
