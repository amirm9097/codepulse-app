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
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Case, Count, Exists, ExpressionWrapper, F, IntegerField
from django.db.models import OuterRef, Q, Subquery, Sum, Value, When
from django.db.models.functions import Coalesce, Least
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


def _count_subquery(model, user_field, **filters):
    """SQL subquery that counts rows for the outer user."""
    rows = (
        model.objects.filter(**filters, **{user_field: OuterRef("pk")})
        .values(user_field)
        .annotate(total=Count("id"))
        .values("total")[:1]
    )
    return Coalesce(Subquery(rows, output_field=IntegerField()), Value(0))


def _profile_subquery(field, default):
    rows = CompetitiveProfile.objects.filter(user_id=OuterRef("pk")).values(field)[:1]
    return Coalesce(Subquery(rows, output_field=IntegerField()), Value(default))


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

    solved_filter = {"status": Problem.Status.SOLVED}
    trophy_filter = {}
    finished_battles = {"status": Battle.Status.FINISHED}
    daily_filter = {"status": DailyStage.Status.COMPLETED}
    learning_filter = {"checkpoint_passed": True}
    tournament_filter = {
        "status": TournamentMatch.Status.FINISHED,
        "winner__isnull": False,
    }
    if start is not None:
        solved_filter["solved_at__gte"] = start
        trophy_filter["awarded_at__gte"] = start
        finished_battles["finished_at__gte"] = start
        daily_filter["date__gte"] = start.date()
        learning_filter["checkpoint_passed_at__gte"] = start
        tournament_filter["finished_at__gte"] = start

    trophy_points_rows = (
        Trophy.objects.filter(**trophy_filter, user_id=OuterRef("pk"))
        .values("user_id")
        .annotate(
            total=Sum(
                Case(
                    When(kind=Trophy.Kind.DIAMOND, then=Value(Trophy.POINTS[Trophy.Kind.DIAMOND])),
                    When(kind=Trophy.Kind.SILVER, then=Value(Trophy.POINTS[Trophy.Kind.SILVER])),
                    When(kind=Trophy.Kind.BRONZE, then=Value(Trophy.POINTS[Trophy.Kind.BRONZE])),
                    default=Value(0),
                    output_field=IntegerField(),
                )
            )
        )
        .values("total")[:1]
    )
    trophy_points = Coalesce(Subquery(trophy_points_rows, output_field=IntegerField()), Value(0))

    from apps.integrations.models import PlatformAccount

    verified_exists = Exists(
        PlatformAccount.objects.filter(
            user_id=OuterRef("pk"),
            platform=PlatformAccount.Platform.CODEFORCES,
            metadata__has_key="verified_at",
        )
    )
    has_competitive = Exists(CompetitiveProfile.objects.filter(user_id=OuterRef("pk")))

    queryset = (
        get_user_model()
        .objects.filter(is_active=True)
        .select_related("profile")
        # A missing profile is allowed; only an explicit "hide stats" is skipped.
        .filter(Q(profile__isnull=True) | Q(profile__privacy_show_stats=True))
        .annotate(
            solved_count=_count_subquery(Problem, "user_id", **solved_filter),
            trophy_points=trophy_points,
            trophy_count=_count_subquery(Trophy, "user_id"),
            battle_wins=_count_subquery(
                Battle, "winner_id", **finished_battles, winner__isnull=False
            ),
            battle_draws=_count_subquery(
                Battle, "player1_id", **finished_battles, winner__isnull=True
            ),
            daily_raw=_count_subquery(DailyStage, "user_id", **daily_filter),
            learning_checkpoints=_count_subquery(
                LearningProgress, "user_id", **learning_filter
            ),
            tournament_wins=_count_subquery(
                TournamentMatch, "winner_id", **tournament_filter
            ),
            competitive_rating=_profile_subquery("rating", 1200),
            peak_rating=_profile_subquery("peak_rating", 1200),
            battles_lost=_profile_subquery("losses", 0),
            has_competitive=has_competitive,
            verified=verified_exists,
        )
        .annotate(daily_completed=Least(F("daily_raw"), Value(60)))
        .annotate(
            achievement_points=ExpressionWrapper(
                Least(F("solved_count"), Value(500)) * Value(10)
                + F("trophy_points")
                + F("battle_wins") * Value(25)
                + F("battle_draws") * Value(10)
                + F("daily_completed") * Value(5)
                + F("learning_checkpoints") * Value(20)
                + F("tournament_wins") * Value(15),
                output_field=IntegerField(),
            )
        )
        .filter(
            Q(achievement_points__gt=0) | Q(solved_count__gt=0) | Q(has_competitive=True)
        )
    )
    if kind == "verified":
        queryset = queryset.filter(verified=True)
    if kind == "friends":
        from apps.friends.services import friend_ids as friend_id_set

        queryset = queryset.filter(pk__in=friend_id_set(viewer))

    total_players = queryset.count()
    rows = list(
        queryset.order_by("-achievement_points", "-competitive_rating", "id")[:limit]
    )
    result = []
    for index, user in enumerate(rows, start=1):
        profile = getattr(user, "profile", None)
        result.append({
            "rank": index,
            "user_id": user.pk,
            "display_name": (profile.display_name if profile and profile.display_name else user.username),
            "avatar_url": _avatar(profile, request),
            "achievement_points": user.achievement_points,
            "competitive_rating": user.competitive_rating,
            "peak_rating": user.peak_rating,
            "solved": user.solved_count,
            "trophies": user.trophy_count,
            "battles_won": user.battle_wins,
            "battles_lost": user.battles_lost,
            "daily_completed": user.daily_completed,
            "learning_checkpoints": user.learning_checkpoints,
            "tournament_wins": user.tournament_wins,
            "verified": user.verified,
            "is_me": user.pk == viewer.pk,
        })
    return {
        "kind": kind,
        "period": period,
        "formula": FORMULA,
        "generated_at": timezone.now().isoformat(),
        "rows": result,
        "total_players": total_players,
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
