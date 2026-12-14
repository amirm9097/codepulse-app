"""Solved totals for goals.

A goal can follow the all-time solved number from the Codeforces profile, which
is larger than the number of problems the app can store. When no profile number
exists, the count of stored solved problems is used.
"""
from apps.problems.models import Problem

from .models import Goal


def solved_total_for(user):
    from apps.core.services.analytics import profile_solved_total

    profile_total = profile_solved_total(user)
    if profile_total is not None:
        return profile_total
    return Problem.objects.filter(user=user, status=Problem.Status.SOLVED).count()


def goal_value(goal, total=None):
    if not goal.track_solved_total:
        return goal.current_value
    return solved_total_for(goal.user) if total is None else total


def refresh_auto_goals(user):
    """Keep the stored value of automatic goals current so status stays correct."""
    goals = list(Goal.objects.filter(user=user, track_solved_total=True))
    if not goals:
        return
    total = solved_total_for(user)
    for goal in goals:
        capped = min(total, goal.target_value)
        if goal.current_value != capped:
            goal.current_value = capped
            goal.save()
