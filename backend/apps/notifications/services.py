from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone

from .models import Notification, NotificationPreference

CATEGORY_FIELD = {
    Notification.Kind.REVIEW: "daily",
    Notification.Kind.GOAL: "daily",
    Notification.Kind.DAILY: "daily",
    Notification.Kind.LEARNING: "learning",
    Notification.Kind.CONTEST: "competition",
    Notification.Kind.TEAM: "team",
    Notification.Kind.SYNC: "account",
    Notification.Kind.ACCOUNT: "account",
    Notification.Kind.ACHIEVEMENT: "achievements",
}

# Account messages always arrive, even during quiet hours.
ALWAYS_DELIVER = {Notification.Kind.ACCOUNT}


def preferences_for(user):
    prefs, _ = NotificationPreference.objects.get_or_create(
        user=user,
        defaults={
            "timezone": getattr(getattr(user, "profile", None), "timezone", "UTC") or "UTC"
        },
    )
    return prefs


def _in_quiet_hours(prefs):
    if prefs.quiet_start is None or prefs.quiet_end is None:
        return False
    if prefs.quiet_start == prefs.quiet_end:
        return False
    try:
        tz = ZoneInfo(prefs.timezone or settings.TIME_ZONE)
    except Exception:
        tz = ZoneInfo("UTC")
    hour = timezone.localtime(timezone.now(), tz).hour
    if prefs.quiet_start < prefs.quiet_end:
        return prefs.quiet_start <= hour < prefs.quiet_end
    return hour >= prefs.quiet_start or hour < prefs.quiet_end


def notify(user, title, message="", kind=Notification.Kind.SYSTEM, url="", respect_preferences=True):
    """Create one in-app notification, or None when the user turned it off.

    The same user, kind, title and link inside ten minutes creates one row only.
    Email and push are not sent: this project has no tested delivery provider.
    """
    prefs = preferences_for(user) if respect_preferences else None
    if prefs is not None:
        if not prefs.in_app:
            return None
        field = CATEGORY_FIELD.get(kind)
        if field and not getattr(prefs, field, True):
            return None
        # Also honor the older switches stored on the profile so turning one
        # off in the profile settings always stops that notification kind.
        profile = getattr(user, "profile", None)
        legacy_switch = {
            Notification.Kind.REVIEW: "notify_reviews",
            Notification.Kind.GOAL: "notify_goals",
            Notification.Kind.CONTEST: "notify_contests",
        }.get(kind)
        if profile is not None and legacy_switch and not getattr(profile, legacy_switch, True):
            return None
        if kind not in ALWAYS_DELIVER and _in_quiet_hours(prefs):
            return None
        recent = Notification.objects.filter(
            user=user,
            kind=kind,
            title=title[:180],
            url=url,
            created_at__gte=timezone.now() - timedelta(minutes=10),
        ).exists()
        if recent:
            return None
    return Notification.objects.create(user=user, title=title, message=message, kind=kind, url=url)
