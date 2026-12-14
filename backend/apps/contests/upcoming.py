"""Keep the official Codeforces contest list fresh.

The list is shared, so one sync serves every user. A sync runs only when the
oldest stored row is older than the configured interval (12 hours by default).
"""
from datetime import datetime, timedelta

from django.conf import settings
from django.utils import timezone

from apps.integrations.codeforces import CodeforcesError, fetch_upcoming_contests

from .models import UpcomingContest


def sync_upcoming_contests(force=False):
    hours = max(int(getattr(settings, "UPCOMING_CONTEST_SYNC_HOURS", 12)), 1)
    latest = UpcomingContest.objects.order_by("-synced_at").first()
    if (
        not force
        and latest is not None
        and latest.synced_at >= timezone.now() - timedelta(hours=hours)
    ):
        return {"synced": 0, "skipped": True}

    try:
        rows = fetch_upcoming_contests()
    except CodeforcesError as exc:
        raise CodeforcesError(str(exc)) from exc
    if not rows:
        return {"synced": 0, "skipped": False}

    keep = []
    count = 0
    for row in rows:
        external_id = row.get("external_id")
        if not external_id:
            continue
        start = datetime.fromisoformat(row["start_at"])
        UpcomingContest.objects.update_or_create(
            external_id=external_id,
            defaults={
                "name": row["name"][:200],
                "url": row["url"],
                "start_at": start,
                "duration_minutes": row.get("duration_minutes") or 0,
                "kind": (row.get("kind") or "")[:40],
            },
        )
        keep.append(external_id)
        count += 1

    UpcomingContest.objects.filter(start_at__lt=timezone.now()).delete()
    UpcomingContest.objects.exclude(external_id__in=keep).filter(
        start_at__gte=timezone.now()
    ).delete()
    return {"synced": count, "skipped": False}


def upcoming_contests(limit=12):
    return UpcomingContest.objects.filter(start_at__gte=timezone.now())[:limit]
