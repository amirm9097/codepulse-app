"""Direct battles and matchmaking.

Both players must have a verified Codeforces account. A win is decided by the
earliest accepted Codeforces submission for the assigned problem after the
server-side start time. The frontend cannot report a result.
"""
import secrets
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.integrations.models import PlatformAccount
from apps.notifications.models import Notification
from apps.notifications.services import notify

from .display import display_name
from .judging import JudgingError, accepted_at, choose_problem, solved_ids, verified_handle
from .models import Battle, CompetitionSetting, MatchmakingTicket
from .ratings import profile_for

INVITE_MINUTES = 10
MATCH_MINUTES = 45
RATING_WINDOW = 400
ACTIVE_STATUSES = (Battle.Status.ACCEPTED, Battle.Status.READY, Battle.Status.RUNNING)


class BattleError(Exception):
    pass


def _base_rating(*users):
    ratings = [profile_for(user).rating for user in users]
    return round(sum(ratings) / len(ratings)) if ratings else 1200


def _battle_problem(*users, exclude=()):
    """Pick the battle problem from the admin-controlled rating settings.

    Auto mode targets the players' average rating. Fixed mode always targets
    the rating set in the admin panel. The result stays inside the admin
    minimum/maximum band and is chosen deterministically by closest rating.
    """
    setting = CompetitionSetting.load()
    if setting.battle_rating_mode == CompetitionSetting.BattleRatingMode.FIXED:
        target = setting.battle_rating
    else:
        target = _base_rating(*users)
    target = max(setting.battle_rating_min, min(target, setting.battle_rating_max))
    return choose_problem(
        target,
        exclude=exclude,
        min_rating=setting.battle_rating_min,
        max_rating=setting.battle_rating_max,
        spread=setting.battle_rating_spread,
    )[0]


def expire_stale():
    now = timezone.now()
    Battle.objects.filter(status=Battle.Status.PENDING, expires_at__lt=now).update(
        status=Battle.Status.EXPIRED
    )
    MatchmakingTicket.objects.filter(
        status=MatchmakingTicket.Status.WAITING, created_at__lt=now - timedelta(minutes=15)
    ).update(status=MatchmakingTicket.Status.CANCELLED)


def active_battle_for(user):
    from django.db.models import Q

    return Battle.objects.filter(
        Q(player1=user) | Q(player2=user), status__in=ACTIVE_STATUSES
    ).first()


def create_invite(user, opponent):
    if user.pk == opponent.pk:
        raise BattleError("You cannot challenge yourself.")
    if not opponent.is_active:
        raise BattleError("This player is not available.")
    if not verified_handle(user) or not verified_handle(opponent):
        raise BattleError(
            "Both players need a verified Codeforces account, because results are judged "
            "from accepted Codeforces submissions."
        )
    expire_stale()
    if active_battle_for(user) or active_battle_for(opponent):
        raise BattleError("One of the players already has an active battle.")
    with transaction.atomic():
        battle = Battle.objects.create(
            player1=user,
            player2=opponent,
            kind=Battle.Kind.DIRECT,
            status=Battle.Status.PENDING,
            expires_at=timezone.now() + timedelta(minutes=INVITE_MINUTES),
        )
    notify(
        opponent,
        "Battle invitation",
        f"{display_name(user)} challenged you to a 1v1 battle.",
        kind=Notification.Kind.CONTEST,
        url="/battles",
    )
    return battle


def accept(user, battle):
    expire_stale()
    battle.refresh_from_db()
    if battle.player2_id != user.pk:
        raise BattleError("Only the invited player can accept.")
    if battle.status != Battle.Status.PENDING:
        raise BattleError("This invitation is no longer pending.")
    if battle.expires_at and battle.expires_at < timezone.now():
        battle.status = Battle.Status.EXPIRED
        battle.save(update_fields=["status"])
        raise BattleError("This invitation expired.")
    battle.status = Battle.Status.ACCEPTED
    battle.accepted_at = timezone.now()
    battle.save(update_fields=["status", "accepted_at"])
    notify(
        battle.player1,
        "Battle accepted",
        f"{display_name(user)} accepted your challenge. Both players must be ready.",
        kind=Notification.Kind.CONTEST,
        url="/battles",
    )
    return battle


def decline(user, battle):
    if battle.player2_id != user.pk:
        raise BattleError("Only the invited player can decline.")
    if battle.status != Battle.Status.PENDING:
        raise BattleError("This invitation is no longer pending.")
    battle.status = Battle.Status.DECLINED
    battle.save(update_fields=["status"])
    return battle


def cancel(user, battle):
    if battle.player1_id != user.pk:
        raise BattleError("Only the challenger can cancel.")
    if battle.status not in (Battle.Status.PENDING, Battle.Status.ACCEPTED):
        raise BattleError("This battle can no longer be cancelled.")
    battle.status = Battle.Status.CANCELLED
    battle.save(update_fields=["status"])
    return battle


def _start(battle):
    handles = [verified_handle(battle.player1), verified_handle(battle.player2)]
    if not all(handles):
        raise BattleError("Both players need a verified Codeforces account to start.")
    excluded = solved_ids(battle.player1) | solved_ids(battle.player2)
    problem = _battle_problem(battle.player1, battle.player2, exclude=excluded)
    now = timezone.now()
    battle.problem_external_id = problem["external_id"]
    battle.problem_title = problem["title"]
    battle.problem_url = problem["url"]
    battle.problem_rating = problem["rating"]
    battle.problem_topics = problem["topics"]
    battle.status = Battle.Status.RUNNING
    battle.started_at = now
    battle.ends_at = now + timedelta(minutes=MATCH_MINUTES)
    battle.save(update_fields=[
        "problem_external_id", "problem_title", "problem_url", "problem_rating",
        "problem_topics", "status", "started_at", "ends_at",
    ])
    for player in (battle.player1, battle.player2):
        notify(
            player,
            "Battle started",
            f"Problem: {battle.problem_title}. You have {MATCH_MINUTES} minutes.",
            kind=Notification.Kind.CONTEST,
            url="/battles",
        )
    return battle


def ready(user, battle):
    if user.pk not in (battle.player1_id, battle.player2_id):
        raise BattleError("You are not part of this battle.")
    if battle.status not in (Battle.Status.ACCEPTED, Battle.Status.READY):
        raise BattleError("Both players must accept before readiness.")
    now = timezone.now()
    if user.pk == battle.player1_id:
        battle.ready1_at = battle.ready1_at or now
    else:
        battle.ready2_at = battle.ready2_at or now
    battle.status = Battle.Status.READY
    battle.save(update_fields=["ready1_at", "ready2_at", "status"])
    if battle.ready1_at and battle.ready2_at:
        return _start(battle)
    return battle


def _finish(battle, winner, result):
    with transaction.atomic():
        locked = Battle.objects.select_for_update().get(pk=battle.pk)
        if locked.status == Battle.Status.FINISHED:
            return locked
        if locked.status != Battle.Status.RUNNING:
            raise BattleError("This battle is not running.")
        locked.winner = winner
        locked.result = result
        locked.status = Battle.Status.FINISHED
        locked.finished_at = timezone.now()
        from .ratings import apply_battle_result

        locked.p1_delta, locked.p2_delta = apply_battle_result(
            locked.player1, locked.player2, winner
        )
        locked.save(update_fields=[
            "winner", "result", "status", "finished_at", "p1_delta", "p2_delta",
        ])
    for player in (locked.player1, locked.player2):
        notify(
            player,
            "Battle finished",
            (
                "It was a draw."
                if winner is None
                else f"{display_name(winner)} won the battle."
            ),
            kind=Notification.Kind.CONTEST,
            url="/battles",
        )
    return locked


def resolve(battle):
    """Check both players' real submissions and finish the battle when decided."""
    battle.refresh_from_db()
    if battle.status != Battle.Status.RUNNING:
        return battle
    handle1 = verified_handle(battle.player1)
    handle2 = verified_handle(battle.player2)
    if not handle1 or not handle2:
        raise BattleError("A player's Codeforces account is no longer verified.")
    p1_at = accepted_at(handle1, battle.problem_external_id, battle.started_at)
    p2_at = accepted_at(handle2, battle.problem_external_id, battle.started_at)
    if p1_at and p2_at:
        winner = battle.player1 if p1_at <= p2_at else battle.player2
    elif p1_at:
        winner = battle.player1
    elif p2_at:
        winner = battle.player2
    else:
        winner = None
    if winner is not None:
        battle = Battle.objects.get(pk=battle.pk)
        battle.p1_submission_at = p1_at
        battle.p2_submission_at = p2_at
        battle.save(update_fields=["p1_submission_at", "p2_submission_at"])
        return _finish(battle, winner, Battle.Result.ACCEPTED_SOLUTION)
    if battle.ends_at and battle.ends_at <= timezone.now():
        return _finish(battle, None, Battle.Result.TIMEOUT)
    return battle


def forfeit(user, battle):
    if user.pk not in (battle.player1_id, battle.player2_id):
        raise BattleError("You are not part of this battle.")
    if battle.status != Battle.Status.RUNNING:
        raise BattleError("Only a running battle can be forfeited.")
    winner = battle.player2 if user.pk == battle.player1_id else battle.player1
    return _finish(battle, winner, Battle.Result.FORFEIT)


def join_queue(user):
    if not CompetitionSetting.load().random_battles_enabled:
        raise BattleError("Random battles are turned off by the admin.")
    if not verified_handle(user):
        raise BattleError("Verify your Codeforces account to use matchmaking.")
    expire_stale()
    if active_battle_for(user):
        raise BattleError("Finish your current battle first.")
    ticket, _ = MatchmakingTicket.objects.get_or_create(
        user=user,
        status=MatchmakingTicket.Status.WAITING,
        defaults={"rating": profile_for(user).rating},
    )
    partner = (
        MatchmakingTicket.objects.filter(
            status=MatchmakingTicket.Status.WAITING,
            rating__gte=ticket.rating - RATING_WINDOW,
            rating__lte=ticket.rating + RATING_WINDOW,
        )
        .exclude(user=user)
        .order_by("created_at")
        .first()
    )
    if not partner or not verified_handle(partner.user):
        return {"status": "waiting", "ticket": ticket, "battle": None}
    if active_battle_for(partner.user):
        return {"status": "waiting", "ticket": ticket, "battle": None}

    excluded = solved_ids(user) | solved_ids(partner.user)
    problem = _battle_problem(user, partner.user, exclude=excluded)
    now = timezone.now()
    with transaction.atomic():
        locked_ticket = MatchmakingTicket.objects.select_for_update().get(pk=ticket.pk)
        locked_partner = MatchmakingTicket.objects.select_for_update().get(pk=partner.pk)
        if (
            locked_ticket.status != MatchmakingTicket.Status.WAITING
            or locked_partner.status != MatchmakingTicket.Status.WAITING
        ):
            raise BattleError("The opponent was matched with another player. Try again.")
        battle = Battle.objects.create(
            player1=partner.user,
            player2=user,
            kind=Battle.Kind.MATCHMAKING,
            status=Battle.Status.RUNNING,
            problem_external_id=problem["external_id"],
            problem_title=problem["title"],
            problem_url=problem["url"],
            problem_rating=problem["rating"],
            problem_topics=problem["topics"],
            accepted_at=now,
            ready1_at=now,
            ready2_at=now,
            started_at=now,
            ends_at=now + timedelta(minutes=MATCH_MINUTES),
        )
        for row in (locked_ticket, locked_partner):
            row.status = MatchmakingTicket.Status.MATCHED
            row.battle = battle
            row.matched_at = now
            row.save(update_fields=["status", "battle", "matched_at"])
    for player in (battle.player1, battle.player2):
        notify(
            player,
            "Match found",
            f"Problem: {battle.problem_title}. You have {MATCH_MINUTES} minutes.",
            kind=Notification.Kind.CONTEST,
            url="/battles",
        )
    return {"status": "matched", "ticket": locked_ticket, "battle": battle}


def leave_queue(user):
    updated = MatchmakingTicket.objects.filter(
        user=user, status=MatchmakingTicket.Status.WAITING
    ).update(status=MatchmakingTicket.Status.CANCELLED)
    return updated


def eligible_verified_users():
    """Active players with a verified Codeforces handle."""
    from django.contrib.auth import get_user_model

    User = get_user_model()
    accounts = PlatformAccount.objects.filter(
        platform=PlatformAccount.Platform.CODEFORCES
    ).select_related("user")
    user_ids = {
        account.user_id for account in accounts
        if account.is_verified and account.user.is_active
    }
    return list(User.objects.filter(pk__in=user_ids, is_active=True).order_by("pk"))


def start_random_battle(player1=None, player2=None):
    """Start a real matchmaking battle now, with random or chosen players."""
    expire_stale()
    if (player1 is None) != (player2 is None):
        raise BattleError("Choose both players, or leave both blank for random players.")
    if player1 is not None and player2 is not None:
        if player1.pk == player2.pk:
            raise BattleError("Choose two different players.")
        players = [player1, player2]
    else:
        candidates = [
            user for user in eligible_verified_users() if not active_battle_for(user)
        ]
        if len(candidates) < 2:
            raise BattleError(
                "At least two active verified Codeforces players without an active battle are required."
            )
        players = secrets.SystemRandom().sample(candidates, 2)
    for user in players:
        if not user.is_active:
            raise BattleError("Both players must be active.")
        if not verified_handle(user):
            raise BattleError("Both players need a verified Codeforces account.")
        if active_battle_for(user):
            raise BattleError("One of the players already has an active battle.")
    player1, player2 = players
    excluded = solved_ids(player1) | solved_ids(player2)
    problem = _battle_problem(player1, player2, exclude=excluded)
    now = timezone.now()
    battle = Battle.objects.create(
        player1=player1,
        player2=player2,
        kind=Battle.Kind.MATCHMAKING,
        status=Battle.Status.RUNNING,
        problem_external_id=problem["external_id"],
        problem_title=problem["title"],
        problem_url=problem["url"],
        problem_rating=problem["rating"],
        problem_topics=problem["topics"],
        accepted_at=now,
        ready1_at=now,
        ready2_at=now,
        started_at=now,
        ends_at=now + timedelta(minutes=MATCH_MINUTES),
    )
    for player in (player1, player2):
        notify(
            player,
            "Battle started by admin",
            f"Problem: {battle.problem_title}. You have {MATCH_MINUTES} minutes.",
            kind=Notification.Kind.CONTEST,
            url="/battles",
        )
    return battle
