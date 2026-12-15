"""Individual and team leaderboards.

Formula (documented, no hidden weights):
- solved tracked problems: 10 points each, at most 500 problems (5000 points)
- Diamond / Silver / Bronze Cup: 300 / 200 / 100 points, once each
- battle wins: 25 points; draws: 10 points
- completed daily stages: 5 points each, at most 60 stages (300 points)
- learning checkpoints passed: 20 points each
- tournament match wins: 15 points each

Official Codeforces rating is never used as points and never changed here.
The CODEPULSE competitive rating is shown as a separate column.
"""
from collections import defaultdict
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils import timezone

from apps.daily.models import DailyStage
from apps.learning.models import LearningProgress
from apps.problems.models import Problem

from .models import Battle, CompetitiveProfile, Team, TournamentMatch, Trophy

PERIODS = {
    "global": None,
    "weekly": 7,
    "monthly": 30,
    "season": 90,
}

FORMULA = (
    "10 per tracked solved problem (max 500), 300/200/100 per Diamond/Silver/Bronze Cup, "
    "25 per battle win and 10 per draw, 5 per completed daily stage (max 60), "
    "20 per learning checkpoint, 15 per tournament match win."
)


def _start(kind):
    days = PERIODS.get(kind)
    return timezone.now() - timedelta(days=days) if days else None


def _filtered_lookup(queryset, field, start):
    if start is not None:
        queryset = queryset.filter(**{f"{field}__gte": start})
    return queryset


def _solved_counts(start):
    rows = _filtered_lookup(
        Problem.objects.filter(status=Problem.Status.SOLVED), "solved_at", start
    ).values("user_id").annotate(count=Count("id"))
    return {row["user_id"]: row["count"] for row in rows}


def _trophy_points(start):
    rows = _filtered_lookup(Trophy.objects.all(), "awarded_at", start).values("user_id", "kind")
    totals = defaultdict(int)
    for row in rows:
        totals[row["user_id"]] += Trophy.POINTS.get(row["kind"], 0)
    return totals


def _battle_counts(start):
    wins = defaultdict(int)
    draws = defaultdict(int)
    finished = Battle.objects.filter(status=Battle.Status.FINISHED)
    if start is not None:
        finished = finished.filter(finished_at__gte=start)
    for row in finished.filter(winner__isnull=False).values("winner_id").annotate(count=Count("id")):
        wins[row["winner_id"]] = row["count"]
    for row in finished.filter(winner__isnull=True).values("player1_id").annotate(count=Count("id")):
        draws[row["player1_id"]] = row["count"]
    return wins, draws


def _daily_counts(start):
    query = DailyStage.objects.filter(status=DailyStage.Status.COMPLETED)
    if start is not None:
        query = query.filter(date__gte=start.date())
    rows = query.values("user_id").annotate(count=Count("id"))
    return {row["user_id"]: min(row["count"], 60) for row in rows}


def _learning_counts(start):
    query = LearningProgress.objects.filter(checkpoint_passed=True)
    if start is not None:
        query = query.filter(checkpoint_passed_at__gte=start)
    rows = query.values("user_id").annotate(count=Count("id"))
    return {row["user_id"]: row["count"] for row in rows}


def _tournament_wins(start):
    query = TournamentMatch.objects.filter(
        status=TournamentMatch.Status.FINISHED, winner__isnull=False
    )
    if start is not None:
        query = query.filter(finished_at__gte=start)
    rows = query.values("winner_id").annotate(count=Count("id"))
    return {row["winner_id"]: row["count"] for row in rows}


def _verified_user_ids():
    from apps.integrations.models import PlatformAccount

    ids = set()
    for account in PlatformAccount.objects.filter(
        platform=PlatformAccount.Platform.CODEFORCES
    ).only("user_id", "metadata"):
        if account.is_verified:
            ids.add(account.user_id)
    return ids


def achievement_points(rows, user_id):
    solved = rows["solved"].get(user_id, 0)
    return (
        min(solved, 500) * 10
        + rows["trophies"].get(user_id, 0)
        + rows["battle_wins"].get(user_id, 0) * 25
        + rows["battle_draws"].get(user_id, 0) * 10
        + rows["daily"].get(user_id, 0) * 5
        + rows["learning"].get(user_id, 0) * 20
        + rows["tournament_wins"].get(user_id, 0) * 15
    )


def _avatar(profile, request=None):
    if not profile or not profile.avatar:
        return ""
    try:
        url = profile.avatar.url
    except ValueError:
        return ""
    return request.build_absolute_uri(url) if request is not None else url


def leaderboard(viewer, kind="global", limit=50, request=None):
    if kind not in (*PERIODS.keys(), "verified", "friends"):
        raise ValueError("Unknown leaderboard category.")
    period = "global" if kind in ("verified", "friends") else kind
    start = _start(period)

    rows = {
        "solved": _solved_counts(start),
        "trophies": _trophy_points(start),
        "daily": _daily_counts(start),
        "learning": _learning_counts(start),
        "tournament_wins": _tournament_wins(start),
    }
    rows["battle_wins"], rows["battle_draws"] = _battle_counts(start)

    verified_ids = _verified_user_ids()
    User = get_user_model()
    users = list(
        User.objects.filter(is_active=True)
        .select_related("profile")
        .prefetch_related("trophies")
    )
    if kind == "verified":
        users = [user for user in users if user.pk in verified_ids]
    if kind == "friends":
        from apps.friends.services import friend_ids as friend_id_set

        ids = friend_id_set(viewer)
        users = [user for user in users if user.pk in ids]

    competitive = {
        row["user_id"]: row
        for row in CompetitiveProfile.objects.filter(
            user_id__in=[user.pk for user in users]
        ).values("user_id", "rating", "wins", "losses", "draws", "peak_rating")
    }

    result = []
    for user in users:
        profile = getattr(user, "profile", None)
        if profile is not None and not profile.privacy_show_stats:
            continue
        points = achievement_points(rows, user.pk)
        solved = rows["solved"].get(user.pk, 0)
        if points == 0 and solved == 0 and user.pk not in competitive:
            continue
        trophy_count = len(list(user.trophies.all()))
        result.append({
            "user_id": user.pk,
            "display_name": (profile.display_name if profile and profile.display_name else user.username),
            "avatar_url": _avatar(profile, request),
            "achievement_points": points,
            "competitive_rating": competitive.get(user.pk, {}).get("rating", 1200),
            "peak_rating": competitive.get(user.pk, {}).get("peak_rating", 1200),
            "solved": solved,
            "trophies": trophy_count,
            "battles_won": rows["battle_wins"].get(user.pk, 0),
            "battles_lost": competitive.get(user.pk, {}).get("losses", 0),
            "daily_completed": rows["daily"].get(user.pk, 0),
            "learning_checkpoints": rows["learning"].get(user.pk, 0),
            "tournament_wins": rows["tournament_wins"].get(user.pk, 0),
            "verified": user.pk in verified_ids,
            "is_me": user.pk == viewer.pk,
        })
    result.sort(key=lambda row: (-row["achievement_points"], -row["competitive_rating"], row["user_id"]))
    seen = set()
    unique = []
    for row in result:
        if row["user_id"] in seen:
            continue
        seen.add(row["user_id"])
        unique.append(row)
    result = unique
    for index, row in enumerate(result[:limit], start=1):
        row["rank"] = index
    return {
        "kind": kind,
        "period": period,
        "formula": FORMULA,
        "generated_at": timezone.now().isoformat(),
        "rows": result[:limit],
        "total_players": len(result),
    }


def team_leaderboard(limit=50):
    rows = []
    teams = Team.objects.prefetch_related("memberships").order_by("-rating", "-wins", "name")[:limit]
    for team in teams:
        rows.append({
            "team_id": team.pk,
            "name": team.name,
            "slug": team.slug,
            "rating": team.rating,
            "wins": team.wins,
            "losses": team.losses,
            "members": team.memberships.count(),
        })
    for index, row in enumerate(rows, start=1):
        row["rank"] = index
    return {"generated_at": timezone.now().isoformat(), "rows": rows}
