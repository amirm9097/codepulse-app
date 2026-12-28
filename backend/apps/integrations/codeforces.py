"""Client for the public Codeforces API.

Only official endpoints are used. Data is deduplicated by contest and problem
index, and each solved problem keeps its earliest accepted submission. The
problemset catalog is used to fill missing ratings and tags so stored statistics
match the official problem metadata.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

USER_AGENT = "CODEPULSE/1.0 (competitive programming progress tracker)"
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
MAX_SUBMISSIONS = 100_000
PROFILE_SOLVED_PATTERN = re.compile(
    r'_UserActivityFrame_counterValue[^>]*>\s*(\d+)\s+problems?\s*</div>\s*'
    r'<div[^>]*_UserActivityFrame_counterDescription[^>]*>\s*'
    r'solved for all time',
    re.IGNORECASE,
)


class CodeforcesError(Exception):
    pass


def _request(method, params=None, cache_seconds=300, timeout=20, attempts=2):
    params = params or {}
    cache_key = f"cf:{method}:{urllib.parse.urlencode(sorted(params.items()))}"
    if cache_seconds:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
    query = urllib.parse.urlencode(params)
    url = f"{settings.CODEFORCES_API_BASE}/{method}" + (f"?{query}" if query else "")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})

    payload = None
    last_error = None
    for attempt in range(max(attempts, 1)):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            break
        except urllib.error.HTTPError as exc:
            # Do not retry client errors such as an unknown handle.
            if exc.code < 500:
                raise CodeforcesError(f"Codeforces returned HTTP {exc.code}. Try again later.") from exc
            last_error = exc
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last_error = exc
        if attempt + 1 < attempts:
            time.sleep(0.5)

    if payload is None:
        if isinstance(last_error, urllib.error.HTTPError):
            raise CodeforcesError(f"Codeforces returned HTTP {last_error.code}. Try again later.")
        raise CodeforcesError("Could not reach the Codeforces API. Check your connection and try again.")
    if not isinstance(payload, dict):
        raise CodeforcesError("Codeforces returned an unreadable response.")
    if payload.get("status") != "OK":
        comment = payload.get("comment") or "Codeforces rejected the request."
        raise CodeforcesError(str(comment))
    result = payload.get("result")
    if cache_seconds:
        cache.set(cache_key, result, cache_seconds)
    return result


def fetch_user_info(handle, cache_seconds=300):
    result = _request("user.info", {"handles": handle}, cache_seconds=cache_seconds, timeout=12)
    if not isinstance(result, list) or not result:
        raise CodeforcesError(f'Codeforces handle "{handle}" was not found.')
    return result[0]


def fetch_user_status(handle, cache_seconds=300):
    """Fetch every submission, not only the newest 10,000.

    Live match checks pass cache_seconds=0 so a new acceptance is seen at once.
    """
    submissions = []
    page_size = 10_000
    offset = 1
    while offset <= MAX_SUBMISSIONS:
        try:
            page = _request(
                "user.status",
                {"handle": handle, "from": offset, "count": page_size},
                cache_seconds=cache_seconds,
                timeout=20,
            )
        except CodeforcesError as exc:
            message = str(exc).lower()
            if "not found" in message or "handle" in message:
                raise CodeforcesError(f'Codeforces handle "{handle}" was not found.') from exc
            raise
        if not isinstance(page, list):
            raise CodeforcesError("Codeforces returned an invalid submission list.")
        submissions.extend(page)
        if len(page) < page_size:
            return submissions
        offset += page_size
        time.sleep(0.25)
    raise CodeforcesError(
        "This account has more than 100,000 submissions. Sync was stopped to avoid incomplete data."
    )


def fetch_user_ratings(handle):
    try:
        result = _request("user.rating", {"handle": handle}, cache_seconds=600, timeout=12)
    except CodeforcesError as exc:
        if "not found" in str(exc).lower():
            return []
        raise
    if not isinstance(result, list):
        return []
    return result


def parse_profile_solved_total(html):
    """Read the all-time solved counter from a Codeforces profile page."""
    if not isinstance(html, str):
        return None
    match = PROFILE_SOLVED_PATTERN.search(html)
    if not match:
        return None
    try:
        return int(match.group(1))
    except (TypeError, ValueError):
        return None


def fetch_profile_solved_total(handle):
    """Fetch the profile solved total, which the official API does not send.

    codeforces.me serves the same profile data as codeforces.com. The main
    domain blocks automated requests, so this count is best effort. A failure
    returns None and never stops a sync.
    """
    cache_key = f"cf:profile_solved:{handle.lower()}"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    url = f"{settings.CODEFORCES_PROFILE_BASE}/{urllib.parse.quote(handle)}?locale=en"
    request = urllib.request.Request(
        url,
        headers={"User-Agent": BROWSER_USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
    )
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            html = response.read().decode("utf-8", errors="ignore")
    except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
        return None
    total = parse_profile_solved_total(html)
    if total is not None:
        cache.set(cache_key, total, 600)
    return total


CATALOG_TTL_SECONDS = 6 * 3600


def _catalog_cache_get(name):
    """Return (payload, fresh) from the database, or (None, False)."""
    try:
        from .models import RemoteCatalog

        row = RemoteCatalog.objects.filter(pk=name).first()
    except Exception:
        return None, False
    if not row:
        return None, False
    fresh = row.fetched_at >= timezone.now() - timedelta(seconds=CATALOG_TTL_SECONDS)
    return row.payload, fresh


def _catalog_cache_set(name, payload):
    try:
        from .models import RemoteCatalog

        RemoteCatalog.objects.update_or_create(pk=name, defaults={"payload": payload})
    except Exception:
        # The catalog cache is an optimization only. Never fail a request for it.
        return


def _problem_catalog_from_payload(payload):
    catalog = {}
    for problem in payload or []:
        if not isinstance(problem, dict):
            continue
        contest_id = problem.get("contestId")
        index = problem.get("index")
        if contest_id is None or not index:
            continue
        catalog[(contest_id, index)] = problem
    return catalog


def fetch_problem_catalog():
    """Return {(contestId, index): problem} from the official problemset."""
    stored, fresh = _catalog_cache_get("problemset")
    if stored and fresh:
        return _problem_catalog_from_payload(stored)
    try:
        # Optional enrichment: one short attempt only, never retry a large download.
        result = _request("problemset.problems", cache_seconds=CATALOG_TTL_SECONDS, timeout=15, attempts=1)
    except CodeforcesError:
        return _problem_catalog_from_payload(stored) if stored else {}
    if not isinstance(result, dict):
        return _problem_catalog_from_payload(stored) if stored else {}
    trimmed = []
    catalog = {}
    for problem in result.get("problems", []):
        if not isinstance(problem, dict):
            continue
        contest_id = problem.get("contestId")
        index = problem.get("index")
        if contest_id is None or not index:
            continue
        item = {
            "contestId": contest_id,
            "index": index,
            "name": problem.get("name") or "",
            "rating": problem.get("rating"),
            "tags": [tag for tag in problem.get("tags", []) if isinstance(tag, str)],
        }
        catalog[(contest_id, index)] = item
        trimmed.append(item)
    if trimmed:
        _catalog_cache_set("problemset", trimmed)
    return catalog


def _contest_catalog_from_payload(payload):
    return {
        contest["id"]: contest
        for contest in (payload or [])
        if isinstance(contest, dict) and isinstance(contest.get("id"), int)
    }


def fetch_contest_catalog():
    """Return {contestId: contest} for rated contest metadata."""
    stored, fresh = _catalog_cache_get("contests")
    if stored and fresh:
        return _contest_catalog_from_payload(stored)
    try:
        # Optional metadata: one short attempt only, never retry a large download.
        result = _request("contest.list", {"gym": "false"}, cache_seconds=CATALOG_TTL_SECONDS, timeout=15, attempts=1)
    except CodeforcesError:
        return _contest_catalog_from_payload(stored) if stored else {}
    if not isinstance(result, list):
        return _contest_catalog_from_payload(stored) if stored else {}
    trimmed = []
    for contest in result:
        if not isinstance(contest, dict) or not isinstance(contest.get("id"), int):
            continue
        trimmed.append({
            "id": contest["id"],
            "name": contest.get("name", ""),
            "type": contest.get("type", ""),
            "phase": contest.get("phase", ""),
            "startTimeSeconds": contest.get("startTimeSeconds"),
            "durationSeconds": contest.get("durationSeconds"),
        })
    if trimmed:
        _catalog_cache_set("contests", trimmed)
    return _contest_catalog_from_payload(trimmed)


def fetch_upcoming_contests():
    contests = fetch_contest_catalog()
    upcoming = []
    now = datetime.now(dt_timezone.utc)
    for contest in contests.values():
        if contest.get("phase") != "BEFORE":
            continue
        start_timestamp = contest.get("startTimeSeconds")
        if not start_timestamp:
            continue
        start = datetime.fromtimestamp(start_timestamp, tz=dt_timezone.utc)
        if start <= now:
            continue
        upcoming.append({
            "name": contest.get("name", "Codeforces contest"),
            "platform": "codeforces",
            "external_id": str(contest.get("id", "")),
            "url": f"https://codeforces.com/contest/{contest.get('id')}",
            "start_at": start.isoformat(),
            "duration_minutes": round(contest.get("durationSeconds", 0) / 60),
            "kind": contest.get("type", ""),
        })
    upcoming.sort(key=lambda item: item["start_at"])
    return upcoming[:12]


def difficulty_for_rating(rating):
    if rating is None:
        return "unknown"
    if rating < 1400:
        return "easy"
    if rating < 1900:
        return "medium"
    return "hard"


def problem_url(contest_id, index):
    section = "gym" if contest_id >= 100_000 else "contest"
    return f"https://codeforces.com/{section}/{contest_id}/problem/{index}"


def problemset_url(problemset, index):
    """URL for a problem that is not part of a contest (for example acmsguru)."""
    return f"https://codeforces.com/problemsets/{problemset}/problem/99999/{index}"


def _problem_reference(problem):
    """Return (external_id, url, catalog_key, contest_id) for a submission problem.

    Codeforces returns contest and gym problems with contestId. Problems from
    the ACM SGU problemset (problemsetName "acmsguru") have no contestId, but
    they count toward the profile "solved for all time" total, so they are
    kept with their own stable external id and URL.
    """
    if not isinstance(problem, dict):
        return None
    index = problem.get("index")
    if not isinstance(index, str) or not index:
        return None
    contest_id = problem.get("contestId")
    if isinstance(contest_id, int) and not isinstance(contest_id, bool):
        return (
            f"{contest_id}{index}",
            problem_url(contest_id, index),
            (contest_id, index),
            contest_id,
        )
    problemset = problem.get("problemsetName")
    if isinstance(problemset, str) and problemset.strip():
        slug = problemset.strip().lower()
        return (f"{slug}-{index}", problemset_url(slug, index), None, None)
    return None


def map_submissions(submissions, catalog=None):
    """Map submissions to one row per solved problem using the first acceptance."""
    catalog = catalog or {}
    solved = {}
    for submission in submissions:
        if not isinstance(submission, dict) or submission.get("verdict") != "OK":
            continue
        problem = submission.get("problem") or {}
        reference = _problem_reference(problem)
        if reference is None:
            continue
        external_id, url, catalog_key, contest_id = reference
        index = problem.get("index")
        created = submission.get("creationTimeSeconds")
        if not isinstance(created, int):
            continue
        solved_at = datetime.fromtimestamp(created, tz=dt_timezone.utc)
        existing = solved.get(external_id)
        if existing and existing["solved_at"] <= solved_at:
            continue
        official = catalog.get(catalog_key, {}) if catalog_key is not None else {}
        rating = official.get("rating", problem.get("rating"))
        if not isinstance(rating, int):
            rating = None
        tags = official.get("tags", problem.get("tags", []))
        name = official.get("name") or problem.get("name") or external_id
        solved[external_id] = {
            "external_id": external_id,
            "contest_id": contest_id,
            "index": index,
            "title": name,
            "url": url,
            "difficulty": difficulty_for_rating(rating),
            "rating": rating,
            "topics": [tag for tag in tags if isinstance(tag, str)],
            "solved_at": solved_at,
        }
    return sorted(solved.values(), key=lambda item: item["solved_at"])
