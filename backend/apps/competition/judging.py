"""Server-side judging through the official Codeforces submission history.

CODEPULSE does not run untrusted code on its own servers. A competitive
solution counts only when the player's own verified Codeforces account has an
accepted submission for the exact problem, created after the match started.
The check runs on the backend with a fresh API call.
"""
import re
from datetime import datetime, timezone as dt_timezone

from apps.integrations.codeforces import CodeforcesError, fetch_problem_catalog, fetch_user_status
from apps.integrations.models import PlatformAccount
from apps.problems.models import Problem


class JudgingError(Exception):
    pass


def verified_handle(user):
    account = PlatformAccount.objects.filter(
        user=user, platform=PlatformAccount.Platform.CODEFORCES
    ).first()
    if not account or not account.handle or not account.is_verified:
        return None
    return account.handle


def accepted_at(handle, external_id, after=None):
    """Earliest accepted submission for one problem, if any.

    `after` limits the search to recent submissions. Leave it empty to accept
    an older solve, which the daily check needs.
    """
    try:
        submissions = fetch_user_status(handle, cache_seconds=0)
    except CodeforcesError as exc:
        raise JudgingError(str(exc)) from exc
    after_ts = int(after.timestamp()) if after else 0
    best = None
    for submission in submissions:
        if not isinstance(submission, dict) or submission.get("verdict") != "OK":
            continue
        created = submission.get("creationTimeSeconds")
        if not isinstance(created, int) or created < after_ts:
            continue
        problem = submission.get("problem") or {}
        contest_id = problem.get("contestId")
        index = problem.get("index")
        if contest_id is None or not index:
            continue
        if f"{contest_id}{index}" != external_id:
            continue
        moment = datetime.fromtimestamp(created, tz=dt_timezone.utc)
        if best is None or moment < best:
            best = moment
    return best


def solved_ids(user):
    return set(
        Problem.objects.filter(user=user, status=Problem.Status.SOLVED)
        .exclude(external_id="")
        .values_list("external_id", flat=True)
    )


def _problem_bank_pick(target, exclude, count, min_rating, max_rating, spread):
    """Pick from the admin-managed problem bank when enough active rows match."""
    from apps.contests.models import ProblemBankEntry

    query = ProblemBankEntry.objects.filter(is_active=True).exclude(external_id="")
    if min_rating is not None:
        query = query.filter(rating__gte=min_rating)
    if max_rating is not None:
        query = query.filter(rating__lte=max_rating)
    rows = []
    for entry in query:
        if entry.external_id in exclude:
            continue
        gap = abs(entry.rating - target)
        if gap > spread:
            continue
        rows.append((gap, entry.rating, entry.pk, entry))
    if len(rows) < count:
        return None
    rows.sort(key=lambda row: (row[0], row[1], row[2]))
    picked = []
    step = max(1, len(rows) // count)
    for offset in range(count):
        entry = rows[min(offset * step, len(rows) - 1)][3]
        if entry.external_id in {item["external_id"] for item in picked}:
            continue
        match = re.match(r"^(\d+)([A-Za-z]\w*)$", entry.external_id)
        contest_id = int(match.group(1)) if match else None
        index = match.group(2) if match else ""
        picked.append({
            "external_id": entry.external_id,
            "contest_id": contest_id,
            "index": index,
            "title": entry.title,
            "url": entry.url or (
                f"https://codeforces.com/contest/{contest_id}/problem/{index}" if contest_id else ""
            ),
            "rating": entry.rating,
            "topics": [tag for tag in (entry.topics or []) if isinstance(tag, str)][:8],
        })
    if len(picked) < count:
        return None
    return picked


def choose_problem(rating, exclude=(), count=1, *, min_rating=None, max_rating=None, spread=300):
    """Pick real, unsolved problems near a rating.

    The admin-managed problem bank is preferred. If it has no matching active
    entries, the official Codeforces catalog is used as the fallback. Selection
    is deterministic: the smallest rating gap wins, then the lowest rating,
    contest id, and index. Optional bounds restrict the rating band.
    """
    target = rating or 1200
    bank_pick = _problem_bank_pick(target, set(exclude), count, min_rating, max_rating, spread)
    if bank_pick is not None:
        return bank_pick
    try:
        catalog = fetch_problem_catalog()
    except CodeforcesError as exc:
        raise JudgingError("The Codeforces problem catalog is unavailable right now.") from exc
    if not catalog:
        raise JudgingError("The Codeforces problem catalog is unavailable right now.")
    rows = []
    for (contest_id, index), problem in catalog.items():
        problem_rating = problem.get("rating")
        external_id = f"{contest_id}{index}"
        if not isinstance(problem_rating, int) or external_id in exclude:
            continue
        if min_rating is not None and problem_rating < min_rating:
            continue
        if max_rating is not None and problem_rating > max_rating:
            continue
        gap = abs(problem_rating - target)
        if gap > spread:
            continue
        rows.append((gap, problem_rating, contest_id, index, problem))
    if len(rows) < count:
        raise JudgingError("No suitable unsolved problem is available near this rating.")
    rows.sort(key=lambda row: (row[0], row[1], row[2], row[3]))
    picked = []
    step = max(1, len(rows) // count)
    for offset in range(count):
        gap, problem_rating, contest_id, index, problem = rows[min(offset * step, len(rows) - 1)]
        external_id = f"{contest_id}{index}"
        if external_id in {item["external_id"] for item in picked}:
            continue
        picked.append({
            "external_id": external_id,
            "contest_id": contest_id,
            "index": index,
            "title": problem.get("name") or external_id,
            "url": f"https://codeforces.com/contest/{contest_id}/problem/{index}",
            "rating": problem_rating,
            "topics": [tag for tag in problem.get("tags", []) if isinstance(tag, str)][:8],
        })
    if len(picked) < count:
        raise JudgingError("Not enough distinct problems are available near this rating.")
    return picked
