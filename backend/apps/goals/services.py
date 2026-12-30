"""Automatic progress for goals.

A goal can sync with the user's Codeforces data. Practice and general goals
follow the solved total. Rating goals follow the current Codeforces rating.
Topic goals follow solved problems with the chosen topic. Contest goals follow
completed rated contests. Review goals follow completed local reviews.
"""
from apps.contests.models import Contest, RatingHistory
from apps.integrations.models import PlatformAccount
from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.problems.models import Problem

from .models import Goal, GoalProgress


def solved_total_for(user):
    from apps.core.services.analytics import solved_total

    return solved_total(user)


def _rating_for(user):
    account = PlatformAccount.objects.filter(
        user=user,
        platform=PlatformAccount.Platform.CODEFORCES,
        status=PlatformAccount.Status.CONNECTED,
    ).first()
    if account:
        rating = (account.metadata or {}).get("rating")
        if isinstance(rating, int):
            return rating
    latest = (
        RatingHistory.objects.filter(user=user, platform="codeforces")
        .order_by("-recorded_at")
        .first()
    )
    return latest.rating if latest else 0


def _contest_count_for(user):
    return Contest.objects.filter(
        user=user, platform="codeforces", status=Contest.Status.COMPLETED
    ).count()


def _topic_count_for(user, topic):
    topic = (topic or "").strip()
    if not topic:
        return 0
    wanted = topic.lower()
    solved_topics = Problem.objects.filter(
        user=user, status=Problem.Status.SOLVED
    ).values_list("topics", flat=True)
    return sum(
        1 for topics in solved_topics
        if any(wanted in str(item).lower() for item in (topics or []))
    )


def _review_count_for(user):
    from apps.reviews.models import ReviewEvent

    return ReviewEvent.objects.filter(review__user=user).count()


def auto_value(goal):
    if goal.category == Goal.Category.RATING:
        return _rating_for(goal.user)
    if goal.category == Goal.Category.TOPIC:
        return _topic_count_for(goal.user, goal.topic)
    if goal.category == Goal.Category.CONTEST:
        return _contest_count_for(goal.user)
    if goal.category == Goal.Category.REVIEW:
        return _review_count_for(goal.user)
    return solved_total_for(goal.user)


def goal_value(goal):
    if not goal.track_solved_total:
        return goal.current_value
    return auto_value(goal)


def log_progress(goal, increment=1, note=""):
    """Add progress to a manual goal and record it. Raises ValueError when out of range."""
    previous_status = goal.status
    previous_value = goal.current_value
    target = previous_value + increment
    if target < 0 or target > goal.target_value:
        raise ValueError("Progress cannot exceed the target.")
    goal.current_value = target
    goal.save()
    GoalProgress.objects.create(
        goal=goal,
        amount=target - previous_value,
        note=str(note or "")[:300],
    )
    if goal.status == Goal.Status.COMPLETED and previous_status != Goal.Status.COMPLETED:
        notify(
            goal.user,
            "Goal completed",
            f'You completed "{goal.title}".',
            kind=Notification.Kind.GOAL,
            url="/goals",
        )
    return goal


def refresh_auto_goals(user):
    """Keep the stored value of automatic goals current so status stays correct."""
    goals = list(Goal.objects.filter(user=user, track_solved_total=True))
    if not goals:
        return
    for goal in goals:
        capped = min(auto_value(goal), goal.target_value)
        if goal.current_value != capped:
            goal.current_value = capped
            goal.save()
