import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone as dt_timezone

from django.db import transaction
from django.utils import timezone

from apps.contests.models import Contest, ContestProblem, RatingHistory
from apps.problems.models import Problem

from .codeforces import (
    CodeforcesError,
    fetch_contest_catalog,
    fetch_problem_catalog,
    fetch_profile_solved_total,
    fetch_user_info,
    fetch_user_ratings,
    fetch_user_status,
    map_submissions,
)
from .models import PlatformAccount, SyncRecord

PLATFORM_META = {
    "codeforces": {
        "label": "Codeforces",
        "official_api": True,
        "sync": True,
        "manual_import": True,
        "color": "#1f8efa",
        "docs": "https://codeforces.com/apiHelp",
        "note": "Official public API. Solved problems, topics, difficulty, and rating history sync automatically.",
    },
    "codechef": {
        "label": "CodeChef",
        "official_api": False,
        "sync": False,
        "manual_import": True,
        "color": "#a06a3f",
        "docs": "https://www.codechef.com/",
        "note": "No public API. Connect your handle for reference and import solved problems manually as JSON.",
    },
    "atcoder": {
        "label": "AtCoder",
        "official_api": False,
        "sync": False,
        "manual_import": True,
        "color": "#8a8f98",
        "docs": "https://atcoder.jp/",
        "note": "No official public API. Use manual import to track AtCoder problems.",
    },
    "leetcode": {
        "label": "LeetCode",
        "official_api": False,
        "sync": False,
        "manual_import": True,
        "color": "#f0a020",
        "docs": "https://leetcode.com/",
        "note": "No supported public API. Use manual import for your LeetCode records.",
    },
    "quera": {
        "label": "Quera",
        "official_api": False,
        "sync": False,
        "manual_import": True,
        "color": "#4fc3a1",
        "docs": "https://quera.org/",
        "note": "No public API. Use manual import to track Quera problems.",
    },
}


class SyncError(Exception):
    pass


# Optional enrichment (profile total and problem/contest catalogs) is skipped
# when the required Codeforces calls already used this much time. This keeps a
# sync inside serverless function time limits instead of timing out.
OPTIONAL_ENRICHMENT_BUDGET_SECONDS = 25


def sync_account(account):
    if account.platform != PlatformAccount.Platform.CODEFORCES:
        raise SyncError("This platform does not offer a supported public API. Use manual import instead.")
    if not account.handle:
        raise SyncError("Connect a handle before synchronizing.")
    meta = PLATFORM_META[account.platform]
    if not meta["sync"]:
        raise SyncError("Synchronization is not supported for this platform.")

    started = time.monotonic()
    record = SyncRecord.objects.create(account=account, status=SyncRecord.Status.FAILED)
    try:
        def has_budget():
            return time.monotonic() - started < OPTIONAL_ENRICHMENT_BUDGET_SECONDS

        # Run the independent Codeforces requests at the same time. The slowest
        # request sets the sync time instead of the sum of every request.
        with ThreadPoolExecutor(max_workers=4) as pool:
            info_future = pool.submit(fetch_user_info, account.handle)
            profile_future = pool.submit(fetch_profile_solved_total, account.handle)
            status_future = pool.submit(fetch_user_status, account.handle)
            ratings_future = pool.submit(fetch_user_ratings, account.handle)
            info = info_future.result()
            profile_solved = profile_future.result()
            submissions = status_future.result()
            ratings = ratings_future.result()
        if profile_solved is None:
            # A temporary profile-page failure must not erase the last known total.
            profile_solved = (account.metadata or {}).get("profile_solved_total")
        # The official catalog is the source of truth for rating and tags.
        # It is stored in the database, so this is cheap after the first fetch.
        catalog = fetch_problem_catalog() if has_budget() else {}
        mapped = map_submissions(submissions, catalog)
        # Problems outside a contest (ACM SGU) have no contest id and are not
        # part of any rated contest breakdown.
        contest_solved = Counter(
            item["contest_id"] for item in mapped if item["contest_id"] is not None
        )
        contest_mapped = defaultdict(list)
        for item in mapped:
            if item["contest_id"] is None:
                continue
            contest_mapped[item["contest_id"]].append(item)
        # Fetch metadata before opening the write transaction so no database
        # locks are held during the network call.
        contest_catalog = fetch_contest_catalog() if ratings and has_budget() else {}

        with transaction.atomic():
            existing = {
                problem.external_id: problem
                for problem in Problem.objects.filter(
                    user=account.user, platform="codeforces"
                ).exclude(external_id="")
            }
            now = timezone.now()
            to_create = []
            to_update = []
            problem_fields = (
                "title", "url", "difficulty", "rating", "topics",
                "status", "solved_at", "source", "updated_at",
            )
            for item in mapped:
                values = {
                    "title": item["title"],
                    "url": item["url"],
                    "difficulty": item["difficulty"],
                    "rating": item["rating"],
                    "topics": item["topics"],
                    "status": Problem.Status.SOLVED,
                    "solved_at": item["solved_at"],
                    "source": Problem.Source.SYNC,
                }
                problem = existing.get(item["external_id"])
                if problem is not None:
                    for field, value in values.items():
                        setattr(problem, field, value)
                    problem.updated_at = now
                    to_update.append(problem)
                else:
                    to_create.append(Problem(
                        user=account.user,
                        platform="codeforces",
                        external_id=item["external_id"],
                        **values,
                    ))
            if to_create:
                Problem.objects.bulk_create(to_create, batch_size=500)
            if to_update:
                Problem.objects.bulk_update(to_update, fields=list(problem_fields), batch_size=500)
            created = len(to_create)
            updated = len(to_update)

            rating_created = 0
            contests_synced = 0
            for entry in ratings:
                contest_id = entry.get("contestId")
                updated_at = entry.get("ratingUpdateTimeSeconds")
                if contest_id is None or not isinstance(updated_at, int):
                    continue
                meta = contest_catalog.get(contest_id, {})
                start_timestamp = meta.get("startTimeSeconds") or updated_at
                start_at = datetime.fromtimestamp(start_timestamp, tz=dt_timezone.utc)
                duration = meta.get("durationSeconds")
                defaults = {
                    "name": entry.get("contestName") or meta.get("name") or f"Codeforces contest {contest_id}",
                    "url": f"https://codeforces.com/contest/{contest_id}",
                    "start_at": start_at,
                    "status": Contest.Status.COMPLETED,
                    "rank": entry.get("rank"),
                    "rating_before": entry.get("oldRating"),
                    "rating_after": entry.get("newRating"),
                    "solved_count": contest_solved.get(contest_id, 0),
                }
                if isinstance(duration, int) and duration > 0:
                    defaults["end_at"] = start_at + timedelta(seconds=duration)
                contest, _ = Contest.objects.update_or_create(
                    user=account.user,
                    platform="codeforces",
                    external_id=str(contest_id),
                    defaults=defaults,
                )
                for item in contest_mapped.get(contest_id, []):
                    ContestProblem.objects.update_or_create(
                        contest=contest,
                        external_id=item["external_id"],
                        defaults={
                            "name": f"{item['index']}. {item['title']}"[:120],
                            "solved": True,
                        },
                    )
                contests_synced += 1
                when = datetime.fromtimestamp(updated_at, tz=dt_timezone.utc)
                _, was_created = RatingHistory.objects.update_or_create(
                    user=account.user,
                    platform="codeforces",
                    recorded_at=when,
                    defaults={
                        "rating": entry["newRating"],
                        "rank": entry.get("rank"),
                        "contest": contest,
                    },
                )
                rating_created += 1 if was_created else 0
        account.status = PlatformAccount.Status.CONNECTED
        account.last_error = ""
        account.last_synced_at = timezone.now()
        account.metadata = {
            **(account.metadata or {}),
            "rating": info.get("rating"),
            "max_rating": info.get("maxRating"),
            "rank": info.get("rank"),
            "max_rank": info.get("maxRank"),
            "solved_total": len(mapped),
            "profile_solved_total": profile_solved,
            "rated_contests": len(ratings),
        }
        account.save(update_fields=["status", "last_error", "last_synced_at", "metadata", "updated_at"])

        elapsed = int((time.monotonic() - started) * 1000)
        record.status = SyncRecord.Status.SUCCESS
        record.message = (
            f"Synchronized {len(mapped)} solved problems and {contests_synced} rated contests."
        )
        record.problems_created = created
        record.problems_updated = updated
        record.ratings_created = rating_created
        record.contests_synced = contests_synced
        record.duration_ms = elapsed
        record.save()
        return record
    except CodeforcesError as exc:
        elapsed = int((time.monotonic() - started) * 1000)
        account.status = PlatformAccount.Status.ERROR
        account.last_error = str(exc)[:400]
        account.save(update_fields=["status", "last_error", "updated_at"])
        record.status = SyncRecord.Status.FAILED
        record.message = str(exc)[:400]
        record.duration_ms = elapsed
        record.save()
        raise SyncError(str(exc)) from exc


def import_items(account, items):
    if not account.handle:
        raise SyncError("Connect a handle before importing.")
    with transaction.atomic():
        created = 0
        updated = 0
        for item in items:
            defaults = {
                "title": item["title"],
                "url": item.get("url") or "",
                "difficulty": item.get("difficulty") or Problem.Difficulty.UNKNOWN,
                "rating": item.get("rating"),
                "topics": item.get("topics") or [],
                "status": Problem.Status.SOLVED,
                "solved_at": item.get("solved_at") or timezone.now(),
                "source": Problem.Source.IMPORT,
            }
            _, was_created = Problem.objects.update_or_create(
                user=account.user,
                platform=account.platform,
                external_id=item["external_id"],
                defaults=defaults,
            )
            created += 1 if was_created else 0
            updated += 0 if was_created else 1
        account.status = PlatformAccount.Status.CONNECTED
        account.last_synced_at = timezone.now()
        account.last_error = ""
        account.save(update_fields=["status", "last_synced_at", "last_error", "updated_at"])
        SyncRecord.objects.create(
            account=account,
            status=SyncRecord.Status.SUCCESS,
            message=f"Imported {created} new and updated {updated} existing problems.",
            problems_created=created,
            problems_updated=updated,
        )
    return {"created": created, "updated": updated}
