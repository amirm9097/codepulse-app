"""Build today's practice plan from the user's own records.

The plan is rebuilt each day and stays the same during that day, so the
dashboard shows a stable list. The server never invents problems: every item
is a stored problem or a review that belongs to the user.
"""
import random

from django.utils import timezone

from apps.contests.models import RatingHistory
from apps.goals.models import Goal
from apps.problems.models import Problem
from apps.reviews.models import Review

from .analytics import topic_stats

PLAN_SIZE = 4
MAX_REVIEWS = 2


def target_rating(user):
    """Use an active rating goal, or aim one step above the current rating."""
    latest = RatingHistory.objects.filter(user=user).order_by("recorded_at").last()
    current = latest.rating if latest else 1200
    goal = (
        Goal.objects.filter(
            user=user,
            category=Goal.Category.RATING,
            status=Goal.Status.ACTIVE,
            target_value__gt=0,
        )
        .order_by("deadline", "-created_at")
        .first()
    )
    target = int(goal.target_value) if goal else int(current) + 100
    return int(current), max(target, 800)


def _problem_item(problem, reason, topic=""):
    return {
        "kind": "problem",
        "problem_id": problem.id,
        "title": problem.title,
        "platform": problem.platform,
        "url": problem.url,
        "difficulty": problem.difficulty,
        "rating": problem.rating,
        "topics": list((problem.topics or [])[:3]),
        "reason": reason,
        "topic": topic,
    }


def daily_plan(user, today=None):
    today = today or timezone.localdate()
    now = timezone.now()
    current, target = target_rating(user)
    rng = random.Random(f"codepulse-plan:{user.pk}:{today.isoformat()}")

    reviews = (
        Review.objects.filter(user=user, due_at__lte=now)
        .select_related("problem")
        .order_by("-priority", "due_at")[:MAX_REVIEWS]
    )
    items = [
        {
            "kind": "review",
            "problem_id": review.problem_id,
            "title": review.problem.title,
            "platform": review.problem.platform,
            "url": review.problem.url,
            "difficulty": review.problem.difficulty,
            "rating": review.problem.rating,
            "topics": list((review.problem.topics or [])[:3]),
            "reason": "review_due",
            "topic": "",
            "due_at": review.due_at.isoformat(),
        }
        for review in reviews
    ]

    remaining = PLAN_SIZE - len(items)
    if remaining > 0:
        weak = {
            row["topic"]: row["rate"]
            for row in topic_stats(user)
            if row["total"] >= 2 and row["unsolved"] > 0
        }
        candidates = list(
            Problem.objects.filter(
                user=user,
                status__in=[Problem.Status.UNSOLVED, Problem.Status.ATTEMPTED],
            )
        )
        # A fresh shuffle each day keeps the plan from repeating the same rows,
        # while the date seed keeps one day stable.
        rng.shuffle(candidates)

        def weak_topic(problem):
            hits = [topic for topic in (problem.topics or []) if topic in weak]
            hits.sort(key=lambda topic: (weak[topic], topic))
            return hits[0] if hits else ""

        def score(problem):
            topic = weak_topic(problem)
            gap = abs((problem.rating or target) - target)
            return (0 if topic else 1, gap)

        candidates.sort(key=score)
        for problem in candidates[:remaining]:
            topic = weak_topic(problem)
            items.append(
                _problem_item(
                    problem,
                    "weak_topic" if topic else "target_rating",
                    topic,
                )
            )

    return {
        "date": today.isoformat(),
        "generated_at": now.isoformat(),
        "current_rating": current,
        "target_rating": target,
        "reviews_due": Review.objects.filter(user=user, due_at__lte=now).count(),
        "size": PLAN_SIZE,
        "items": items,
    }
