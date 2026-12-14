"""Email and in-app reminders for due reviews and contests that start soon.

Run this from a scheduled task: `python manage.py send_reminders`.
"""
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from apps.accounts.models import User
from apps.contests.models import Contest
from apps.notifications.models import Notification
from apps.reviews.models import Review

DUPLICATE_WINDOW = timedelta(hours=12)
CONTEST_WINDOW = timedelta(hours=24)


def _sent_recently(user, kind, url):
    return Notification.objects.filter(
        user=user,
        kind=kind,
        url=url,
        created_at__gte=timezone.now() - DUPLICATE_WINDOW,
    ).exists()


def _send(user, subject, body, title, message, kind, url, dry_run):
    if dry_run:
        return False
    send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [user.email], fail_silently=True)
    Notification.objects.create(user=user, title=title, message=message, kind=kind, url=url)
    return True


def run_reminders(now=None, dry_run=False):
    now = now or timezone.now()
    result = {"review_emails": 0, "contest_emails": 0, "checked": 0}
    users = (
        User.objects.filter(is_active=True, profile__notify_email=True)
        .select_related("profile")
        .only("id", "email", "profile__notify_reviews", "profile__notify_contests")
    )
    for user in users:
        result["checked"] += 1
        profile = user.profile

        if profile.notify_reviews:
            count = Review.objects.filter(user=user, due_at__lte=now).count()
            if count and not _sent_recently(user, Notification.Kind.REVIEW, "/reviews"):
                sent = _send(
                    user,
                    "CODEPULSE: reviews are due",
                    f"You have {count} problem(s) due for review.\n"
                    f"Open your review queue: {settings.FRONTEND_URL}/reviews\n",
                    "Reviews are due",
                    f"{count} problem(s) are waiting in your review queue.",
                    Notification.Kind.REVIEW,
                    "/reviews",
                    dry_run,
                )
                result["review_emails"] += 1 if sent or dry_run else 0

        if profile.notify_contests:
            soon = (
                Contest.objects.filter(user=user, start_at__gte=now, start_at__lte=now + CONTEST_WINDOW)
                .order_by("start_at")
            )
            contests = list(soon[:3])
            if contests and not _sent_recently(user, Notification.Kind.CONTEST, "/contests"):
                names = ", ".join(contest.name for contest in contests)
                sent = _send(
                    user,
                    "CODEPULSE: contest reminder",
                    f"Contest starting soon: {names}\nCheck the times: {settings.FRONTEND_URL}/contests\n",
                    "Contest starting soon",
                    names,
                    Notification.Kind.CONTEST,
                    "/contests",
                    dry_run,
                )
                result["contest_emails"] += 1 if sent or dry_run else 0

    return result
