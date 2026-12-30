"""Spaced-repetition logic shared by the review API and offline sync."""
from datetime import timedelta

from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import Review, ReviewEvent


def complete_review(review, rating):
    """Apply one review rating to a review and return it.

    The caller must validate rating and hold a transaction with the row locked.
    """
    if rating == Review.Rating.AGAIN:
        days = 1
        repetitions = 0
        ease_factor = max(1.3, review.ease_factor - 0.2)
    elif review.repetitions == 0:
        days = {"hard": 2, "good": 4, "easy": 7}[rating]
        repetitions = 1
        ease_factor = review.ease_factor
    else:
        multipliers = {
            Review.Rating.HARD: 1.2,
            Review.Rating.GOOD: review.ease_factor,
            Review.Rating.EASY: review.ease_factor + 0.5,
        }
        days = max(1, round(review.interval_days * multipliers[rating]))
        repetitions = review.repetitions + 1
        ease_factor = review.ease_factor
        if rating == Review.Rating.HARD:
            ease_factor = max(1.3, ease_factor - 0.15)
        elif rating == Review.Rating.EASY:
            ease_factor += 0.15

    review.interval_days = days
    review.repetitions = repetitions
    review.ease_factor = ease_factor
    review.due_at = timezone.now() + timedelta(days=days)
    review.last_rating = rating
    review.save(update_fields=[
        "interval_days", "repetitions", "ease_factor", "due_at", "last_rating",
    ])
    ReviewEvent.objects.create(review=review, rating=rating, interval_days=days)
    if rating == Review.Rating.AGAIN:
        notify(
            review.user,
            "Review scheduled again",
            f'"{review.problem.title}" will come back tomorrow.',
            kind=Notification.Kind.REVIEW,
            url="/reviews",
        )
    return review
