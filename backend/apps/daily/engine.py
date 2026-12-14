"""Recommendation engine for the three daily stages.

Every recommendation is built from real records:
- the user's verified or locally stored rating,
- solved and unsolved problem metadata,
- topic performance with a minimum sample size,
- past recommendations (to prevent repetition),
- the active learning path.

Nothing is invented. When the evidence is too thin, the stage says so.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from apps.contests.models import RatingHistory, UpcomingContest
from apps.core.services.analytics import profile_solved_total, topic_stats
from apps.goals.models import Goal
from apps.integrations.models import PlatformAccount
from apps.problems.models import Problem

from .models import DailyStage, RecommendationFeedback, RecommendationLog

MIN_TOPIC_SAMPLE = 3
REPEAT_DAYS = 30
UNSUITABLE_DAYS = 90
REQUIRED_STAGES = (DailyStage.Stage.WORKOUT, DailyStage.Stage.CHALLENGER)
ALL_STAGES = REQUIRED_STAGES + (DailyStage.Stage.BONUS,)

ADVANCED_TOPICS = (
    "dp", "dynamic programming", "graphs", "graph theory", "trees",
    "number theory", "combinatorics", "data structures", "flows",
    "string suffix structures", "geometry",
)


class InsufficientData(Exception):
    pass


def current_rating(user):
    account = PlatformAccount.objects.filter(
        user=user, platform=PlatformAccount.Platform.CODEFORCES
    ).first()
    if account:
        value = (account.metadata or {}).get("rating")
        if isinstance(value, int) and value > 0:
            return value, "codeforces"
    latest = RatingHistory.objects.filter(user=user).order_by("recorded_at").last()
    if latest:
        return latest.rating, "local"
    return None, None


def recent_solved_ratings(user, limit=20):
    """Ratings of the problems this user recently solved, newest first."""
    return list(
        Problem.objects.filter(user=user, status=Problem.Status.SOLVED, rating__isnull=False)
        .order_by("-solved_at")
        .values_list("rating", flat=True)[:limit]
    )


def practice_rating(user):
    """Combine the account rating with the ratings of solved problems.

    Rating history can lag behind practice. A median of recent solves keeps the
    picks close to the level the user actually works at.
    """
    rating, source = current_rating(user)
    recent = sorted(recent_solved_ratings(user))
    median = recent[len(recent) // 2] if recent else None
    if rating and median:
        return round(rating * 0.6 + median * 0.4), "blend"
    if rating:
        return rating, source
    if median:
        return median, "solved"
    return None, None


def _recent_stages(user, stage, day, limit=3):
    return list(
        DailyStage.objects.filter(user=user, stage=stage, date__lt=day)
        .order_by("-date")[:limit]
    )


def _difficulty_delta(user, stage, day):
    recent = _recent_stages(user, stage, day)
    if len(recent) < 3:
        return 0
    if all(item.status == DailyStage.Status.COMPLETED for item in recent):
        return 100
    if all(item.status != DailyStage.Status.COMPLETED for item in recent):
        return -100
    return 0


def weak_topics(user):
    """Topics with enough evidence to call them weak."""
    rows = []
    for row in topic_stats(user):
        if row["total"] < MIN_TOPIC_SAMPLE:
            continue
        if row["rate"] >= 70:
            continue
        rows.append(row)
    rows.sort(key=lambda row: (row["rate"], -row["total"]))
    return rows


def strong_topics(user):
    rows = [row for row in topic_stats(user) if row["total"] >= MIN_TOPIC_SAMPLE and row["rate"] >= 70]
    rows.sort(key=lambda row: (-row["rate"], -row["total"]))
    return rows


def active_learning_topics(user):
    """Topics from the one active learning path, if that app is installed."""
    try:
        from apps.learning.models import PathEnrollment
    except Exception:  # pragma: no cover - the app is always present in production
        return []
    enrollment = (
        PathEnrollment.objects.filter(user=user, status=PathEnrollment.Status.ACTIVE)
        .select_related("path")
        .first()
    )
    if not enrollment:
        return []
    return list(enrollment.path.topics.order_by("order").values_list("title", flat=True)[:8])


def _solved_keys(user):
    return {
        (problem.platform, problem.external_id)
        for problem in Problem.objects.filter(user=user, status=Problem.Status.SOLVED)
        .exclude(external_id="")
        .only("platform", "external_id")
    }


def _excluded_keys(user, day):
    solved = _solved_keys(user)
    recent = RecommendationLog.objects.filter(
        user=user, created_at__gte=timezone.now() - timedelta(days=REPEAT_DAYS)
    ).values_list("external_id", flat=True)
    unsuitable = RecommendationFeedback.objects.filter(
        user=user,
        verdict=RecommendationFeedback.Verdict.UNSUITABLE,
        created_at__gte=timezone.now() - timedelta(days=UNSUITABLE_DAYS),
    ).values_list("stage__external_id", flat=True)
    return solved | {key for key in recent if key} | {key for key in unsuitable if key}


def _local_candidates(user):
    rows = (
        Problem.objects.filter(user=user, status__in=[Problem.Status.UNSOLVED, Problem.Status.ATTEMPTED])
        .exclude(url="")
        .only("id", "title", "url", "platform", "external_id", "rating", "difficulty", "topics")
    )
    for problem in rows:
        yield {
            "problem_id": problem.id,
            "external_id": problem.external_id,
            "title": problem.title,
            "url": problem.url,
            "platform": problem.platform,
            "rating": problem.rating,
            "difficulty": problem.difficulty,
            "topics": list(problem.topics or []),
            "source": "library",
        }


def _catalog_candidates(user):
    """Official Codeforces problems that the user has not solved yet."""
    from apps.integrations.codeforces import CodeforcesError, fetch_problem_catalog

    try:
        catalog = fetch_problem_catalog()
    except CodeforcesError:
        return
    for (contest_id, index), problem in catalog.items():
        rating = problem.get("rating")
        if not isinstance(rating, int):
            continue
        external_id = f"{contest_id}{index}"
        yield {
            "problem_id": None,
            "external_id": external_id,
            "title": problem.get("name") or external_id,
            "url": f"https://codeforces.com/contest/{contest_id}/problem/{index}",
            "platform": "codeforces",
            "rating": rating,
            "difficulty": (
                "easy" if rating < 1400 else "medium" if rating < 1900 else "hard"
            ),
            "topics": [tag for tag in problem.get("tags", []) if isinstance(tag, str)],
            "source": "codeforces",
        }


def _pick(candidates, *, target, topic, used, banned):
    """Choose the candidate closest to the target, preferring the topic."""
    best = None
    best_score = None
    for item in candidates:
        key = item["external_id"] or f"problem:{item['problem_id']}"
        if key in used or key in banned:
            continue
        rating = item.get("rating")
        gap = abs((rating or target) - target) if rating else 300
        if gap > 400:
            continue
        item_topics = {str(tag).lower() for tag in item.get("topics") or []}
        matches = bool(topic) and topic.lower() in item_topics
        score = gap * 2 + (-80 if matches else 120)
        if best_score is None or score < best_score:
            best = item
            best_score = score
    return best


def _reason_text(reason, item, topic, target):
    title = item["title"]
    if reason == "weak_topic":
        return f"{topic} is your weakest practiced topic, and {title} sits near your practice rating ({target})."
    if reason == "learning_path":
        return f"{topic} is the next topic on your active learning path, and {title} matches its level."
    if reason == "difficulty_progression":
        return f"You completed your last three workouts, so this problem steps up toward {target}."
    if reason == "advanced_topic":
        return f"Bonus practice in an advanced topic at rating {item.get('rating') or target}."
    if reason == "insufficient_data":
        return "There is not enough topic evidence yet, so this problem comes from your target rating band."
    return f"{title} fits your current practice rating band ({target})."


@transaction.atomic
def generate_day(user, day):
    # Serialize generation for one user so two parallel page loads cannot
    # insert the same stage twice.
    get_user_model().objects.select_for_update().get(pk=user.pk)
    existing = list(DailyStage.objects.filter(user=user, date=day))
    if existing:
        return existing

    rating, _source = practice_rating(user)
    base = rating or 1200
    weak = weak_topics(user)
    strong = strong_topics(user)
    learning_topics = active_learning_topics(user)

    banned = _excluded_keys(user, day)
    used = set()
    candidates = list(_local_candidates(user))
    seen = {item["external_id"] or f"problem:{item['problem_id']}" for item in candidates}
    for item in _catalog_candidates(user):
        key = item["external_id"]
        if key in seen:
            continue
        seen.add(key)
        candidates.append(item)

    stages = []
    specs = []
    workout_delta = _difficulty_delta(user, DailyStage.Stage.WORKOUT, day)
    specs.append({
        "stage": DailyStage.Stage.WORKOUT,
        "target": max(800, base + workout_delta),
        "topic": learning_topics[0] if learning_topics else (weak[0]["topic"] if weak else ""),
        "reason": "learning_path" if learning_topics else ("weak_topic" if weak else "target_rating"),
    })
    if weak:
        challenger_topic = weak[0]["topic"]
        challenger_reason = "weak_topic"
    elif learning_topics:
        challenger_topic = learning_topics[0]
        challenger_reason = "learning_path"
    else:
        challenger_topic = ""
        challenger_reason = "insufficient_data"
    specs.append({
        "stage": DailyStage.Stage.CHALLENGER,
        "target": base + 100 + _difficulty_delta(user, DailyStage.Stage.CHALLENGER, day),
        "topic": challenger_topic,
        "reason": challenger_reason,
    })
    advanced = [row["topic"] for row in strong if row["topic"].lower() in ADVANCED_TOPICS]
    specs.append({
        "stage": DailyStage.Stage.BONUS,
        "target": base + 300,
        "topic": advanced[0] if advanced else "",
        "reason": "advanced_topic",
    })

    for spec in specs:
        target = min(max(spec["target"], 800), 3500)
        item = _pick(candidates, target=target, topic=spec["topic"], used=used, banned=banned)
        if item is None:
            # Try the target band again without the topic filter, then fail honestly.
            item = _pick(candidates, target=target, topic="", used=used, banned=banned)
        if item is None:
            stage = DailyStage.objects.create(
                user=user,
                date=day,
                stage=spec["stage"],
                title="No suitable problem available",
                platform="codeforces",
                topic=spec["topic"],
                reason="insufficient_data",
                reason_text=(
                    "CODEPULSE could not find an unsolved problem near your level. "
                    "Add problems to your library or connect Codeforces, then reload."
                ),
                status=DailyStage.Status.PENDING,
            )
            stages.append(stage)
            continue
        key = item["external_id"] or f"problem:{item['problem_id']}"
        used.add(key)
        reason_text = _reason_text(spec["reason"], item, spec["topic"], target)
        if item.get("rating") and item["rating"] > base + 200:
            reason_text += f" It is above your current rating so it is a stretch goal."
        stage = DailyStage.objects.create(
            user=user,
            date=day,
            stage=spec["stage"],
            problem_id=item["problem_id"],
            external_id=item["external_id"] or "",
            title=item["title"][:200],
            url=item["url"],
            platform=item["platform"],
            rating=item.get("rating"),
            difficulty=item.get("difficulty") or "unknown",
            topics=list(item.get("topics") or [])[:12],
            topic=spec["topic"][:80],
            reason=spec["reason"],
            reason_text=reason_text[:300],
        )
        RecommendationLog.objects.create(
            user=user,
            stage=stage,
            problem_id=item["problem_id"],
            external_id=item["external_id"] or "",
            title=stage.title,
            topic=stage.topic,
            reason=stage.reason,
        )
        stages.append(stage)

    return stages


def today_payload(user):
    day = timezone.localdate()
    stages = generate_day(user, day)
    by_stage = {stage.stage: stage for stage in stages}
    ordered = [by_stage[stage] for stage in ALL_STAGES if stage in by_stage]

    history = []
    for offset in range(13, -1, -1):
        past = day - timedelta(days=offset)
        rows = list(DailyStage.objects.filter(user=user, date=past))
        if not rows:
            continue
        history.append({
            "date": past.isoformat(),
            "required_completed": sum(
                1 for row in rows
                if row.stage in REQUIRED_STAGES and row.status == DailyStage.Status.COMPLETED
            ),
            "required_total": len(REQUIRED_STAGES),
            "bonus_completed": any(
                row.stage == DailyStage.Stage.BONUS and row.status == DailyStage.Status.COMPLETED
                for row in rows
            ),
        })

    now = timezone.now()
    upcoming = UpcomingContest.objects.filter(start_at__gte=now).order_by("start_at")[:3]
    solved_today = Problem.objects.filter(
        user=user, status=Problem.Status.SOLVED, solved_at__date=day
    ).count()
    practice_goals = Goal.objects.filter(
        user=user, category=Goal.Category.PRACTICE, status=Goal.Status.ACTIVE
    ).order_by("deadline")[:3]

    rating, source = practice_rating(user)
    return {
        "date": day.isoformat(),
        "generated_at": now.isoformat(),
        "rating": rating,
        "rating_source": source,
        "profile_solved": profile_solved_total(user),
        "stages": ordered,
        "progress": {
            "required_completed": sum(
                1 for row in ordered
                if row.stage in REQUIRED_STAGES and row.status == DailyStage.Status.COMPLETED
            ),
            "required_total": len(REQUIRED_STAGES),
            "bonus_completed": any(
                row.stage == DailyStage.Stage.BONUS and row.status == DailyStage.Status.COMPLETED
                for row in ordered
            ),
        },
        "history": history,
        "solved_today": solved_today,
        "practice_goals": [
            {
                "id": goal.id,
                "title": goal.title,
                "current_value": goal.current_value,
                "target_value": goal.target_value,
            }
            for goal in practice_goals
        ],
        "upcoming_contests": [
            {
                "id": contest.id,
                "name": contest.name,
                "start_at": contest.start_at.isoformat(),
                "url": contest.url,
            }
            for contest in upcoming
        ],
    }
