from django.utils import timezone

from apps.contests.models import Contest, RatingHistory
from apps.goals.models import Goal
from apps.notifications.models import Notification
from apps.problems.models import Problem, ProblemAttempt
from apps.reviews.models import Review, ReviewEvent


def build_user_export(user):
    problems = Problem.objects.filter(user=user).prefetch_related("attempts")
    return {
        "exported_at": timezone.now().isoformat(),
        "account": {
            "username": user.username,
            "email": user.email,
            "date_joined": user.date_joined.isoformat(),
        },
        "problems": [
            {
                "title": problem.title,
                "platform": problem.platform,
                "external_id": problem.external_id,
                "url": problem.url,
                "difficulty": problem.difficulty,
                "status": problem.status,
                "topics": problem.topics,
                "bookmarked": problem.is_bookmarked,
                "notes": problem.personal_notes,
                "solving_time_minutes": problem.solving_time_minutes,
                "solved_at": problem.solved_at.isoformat() if problem.solved_at else None,
                "attempts": [
                    {
                        "outcome": entry.outcome,
                        "duration_minutes": entry.duration_minutes,
                        "note": entry.note,
                        "created_at": entry.created_at.isoformat(),
                    }
                    for entry in problem.attempts.all()
                ],
            }
            for problem in problems
        ],
        "attempts": [
            {
                "problem": attempt.problem.title,
                "outcome": attempt.outcome,
                "duration_minutes": attempt.duration_minutes,
                "note": attempt.note,
                "created_at": attempt.created_at.isoformat(),
            }
            for attempt in ProblemAttempt.objects.filter(problem__user=user).select_related("problem")
        ],
        "goals": [
            {
                "title": goal.title,
                "description": goal.description,
                "category": goal.category,
                "target_value": goal.target_value,
                "current_value": goal.current_value,
                "deadline": goal.deadline.isoformat() if goal.deadline else None,
                "status": goal.status,
                "created_at": goal.created_at.isoformat(),
            }
            for goal in Goal.objects.filter(user=user)
        ],
        "reviews": [
            {
                "problem": review.problem.title,
                "due_at": review.due_at.isoformat(),
                "interval_days": review.interval_days,
                "ease_factor": review.ease_factor,
                "repetitions": review.repetitions,
                "last_rating": review.last_rating,
                "events": [
                    {
                        "rating": event.rating,
                        "reviewed_at": event.reviewed_at.isoformat(),
                        "interval_days": event.interval_days,
                    }
                    for event in event_set
                ],
            }
            for review in Review.objects.filter(user=user).select_related("problem").prefetch_related("events")
            for event_set in [review.events.all()]
        ],
        "contests": [
            {
                "name": contest.name,
                "platform": contest.platform,
                "start_at": contest.start_at.isoformat(),
                "rank": contest.rank,
                "rating_before": contest.rating_before,
                "rating_after": contest.rating_after,
                "notes": contest.notes,
            }
            for contest in Contest.objects.filter(user=user)
        ],
        "rating_history": [
            {
                "platform": entry.platform,
                "rating": entry.rating,
                "rank": entry.rank,
                "recorded_at": entry.recorded_at.isoformat(),
            }
            for entry in RatingHistory.objects.filter(user=user)
        ],
        "review_events": [
            {
                "problem": event.review.problem.title,
                "rating": event.rating,
                "reviewed_at": event.reviewed_at.isoformat(),
            }
            for event in ReviewEvent.objects.filter(review__user=user).select_related("review__problem")
        ],
        "notifications": [
            {
                "kind": item.kind,
                "title": item.title,
                "message": item.message,
                "is_read": item.is_read,
                "created_at": item.created_at.isoformat(),
            }
            for item in Notification.objects.filter(user=user)
        ],
    }
