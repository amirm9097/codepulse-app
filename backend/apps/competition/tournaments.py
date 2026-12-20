"""Swiss qualification and single-elimination knockout with permanent trophies.

Pairings are generated on the server. Results come from accepted Codeforces
submissions only. Trophies are issued exactly once per tournament and kind.
"""
import math
import random
from collections import defaultdict
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .display import display_name
from .judging import JudgingError, accepted_at, choose_problem, verified_handle
from .models import Tournament, TournamentMatch, TournamentRegistration, Trophy
from .ratings import apply_ranked_result, profile_for

POINTS_WIN = 3.0
POINTS_DRAW = 1.0
POINTS_BYE = 3.0
MAX_QUALIFIERS = 8


class TournamentError(Exception):
    pass


def register(tournament, user):
    if tournament.status != Tournament.Status.REGISTRATION:
        raise TournamentError("Registration is closed.")
    if tournament.registration_deadline <= timezone.now():
        raise TournamentError("The registration deadline has passed.")
    if not verified_handle(user):
        raise TournamentError(
            "This tournament judges results from Codeforces submissions, so a verified "
            "Codeforces account is required."
        )
    count = tournament.registrations.filter(status=TournamentRegistration.Status.REGISTERED).count()
    if count >= tournament.max_players:
        raise TournamentError("This tournament is full.")
    registration, created = TournamentRegistration.objects.get_or_create(
        tournament=tournament, user=user,
        defaults={"status": TournamentRegistration.Status.REGISTERED},
    )
    if not created and registration.status == TournamentRegistration.Status.REGISTERED:
        raise TournamentError("You are already registered.")
    if not created:
        registration.status = TournamentRegistration.Status.REGISTERED
        registration.save(update_fields=["status"])
    return registration


def withdraw(tournament, user):
    if tournament.status not in (Tournament.Status.REGISTRATION,):
        raise TournamentError("You cannot withdraw after the tournament started.")
    updated = tournament.registrations.filter(
        user=user, status=TournamentRegistration.Status.REGISTERED
    ).update(status=TournamentRegistration.Status.WITHDRAWN)
    if not updated:
        raise TournamentError("You are not registered.")
    return True


def _active_registrations(tournament):
    return list(
        tournament.registrations.filter(status=TournamentRegistration.Status.REGISTERED)
        .select_related("user", "user__profile")
    )


def standings(tournament):
    registrations = _active_registrations(tournament)
    index = {row.user_id: row for row in registrations}
    opponents = defaultdict(list)
    for match in tournament.matches.filter(
        stage=TournamentMatch.Stage.QUALIFICATION, status=TournamentMatch.Status.FINISHED
    ):
        if match.player1_id and match.player2_id:
            opponents[match.player1_id].append(match.player2_id)
            opponents[match.player2_id].append(match.player1_id)
    rows = []
    for registration in registrations:
        buchholz = sum(
            index[user_id].points for user_id in opponents[registration.user_id] if user_id in index
        )
        rows.append({
            "user_id": registration.user_id,
            "display_name": display_name(registration.user),
            "seed": registration.seed,
            "points": registration.points,
            "wins": registration.wins,
            "losses": registration.losses,
            "draws": registration.draws,
            "buchholz": buchholz,
            "rating_delta": registration.rating_delta,
            "final_rank": registration.final_rank,
        })
    rows.sort(key=lambda row: (-row["points"], -row["buchholz"], -row["wins"], row["seed"], row["user_id"]))
    for position, row in enumerate(rows, start=1):
        row["rank"] = position
    return rows


def _record_result(match, winner):
    qualification = match.stage == TournamentMatch.Stage.QUALIFICATION
    for player, outcome in ((match.player1, "p1"), (match.player2, "p2")):
        if not player:
            continue
        registration = match.tournament.registrations.filter(user=player).first()
        if not registration:
            continue
        if winner is None:
            registration.draws += 1
            if qualification:
                registration.points += POINTS_DRAW
        elif winner.pk == player.pk:
            registration.wins += 1
            if qualification:
                registration.points += POINTS_WIN
        else:
            registration.losses += 1
        registration.save(update_fields=["points", "wins", "losses", "draws"])


def _used_problems(tournament):
    return set(
        tournament.matches.exclude(problem_external_id="")
        .values_list("problem_external_id", flat=True)
    )


def _schedule_match(match, tournament):
    if match.status in (TournamentMatch.Status.FINISHED, TournamentMatch.Status.BYE):
        return match
    if not match.player1_id and not match.player2_id:
        return match
    if not match.player1_id or not match.player2_id:
        present = match.player1 or match.player2
        match.status = TournamentMatch.Status.BYE
        match.winner = present
        match.started_at = timezone.now()
        match.finished_at = timezone.now()
        match.save(update_fields=["status", "winner", "started_at", "finished_at"])
        _advance(match, tournament)
        return match
    excluded = _used_problems(tournament)
    ratings = [
        profile_for(player).rating
        for player in (match.player1, match.player2)
        if player is not None
    ]
    target = round(sum(ratings) / len(ratings)) if ratings else 1200
    try:
        problem = choose_problem(target, exclude=excluded)[0]
    except JudgingError as exc:
        raise TournamentError(str(exc)) from exc
    now = timezone.now()
    match.problem_external_id = problem["external_id"]
    match.problem_title = problem["title"]
    match.problem_url = problem["url"]
    match.problem_rating = problem["rating"]
    match.status = TournamentMatch.Status.RUNNING
    match.started_at = now
    match.ends_at = now + timedelta(minutes=tournament.round_minutes)
    match.save(update_fields=[
        "problem_external_id", "problem_title", "problem_url", "problem_rating",
        "status", "started_at", "ends_at",
    ])
    return match


def _advance(match, tournament):
    winner = match.winner
    if match.next_match_id and winner:
        target = match.next_match
        if match.next_slot == 2:
            target.player2 = winner
        else:
            target.player1 = winner
        target.save(update_fields=["player1", "player2"])
        if target.player1 and target.player2 and target.status == TournamentMatch.Status.SCHEDULED:
            _schedule_match(target, tournament)
    _maybe_create_third_place(tournament)
    _maybe_finish_tournament(tournament)


def finish_match(match, winner):
    with transaction.atomic():
        locked = TournamentMatch.objects.select_for_update().get(pk=match.pk)
        if locked.status == TournamentMatch.Status.FINISHED:
            return locked
        locked.winner = winner
        locked.status = TournamentMatch.Status.FINISHED
        locked.finished_at = timezone.now()
        locked.save(update_fields=["winner", "status", "finished_at"])
    _record_result(locked, winner)
    if locked.stage == TournamentMatch.Stage.THIRD_PLACE:
        _maybe_finish_tournament(locked.tournament)
    else:
        _advance(locked, locked.tournament)
    return locked


def resolve_match(match):
    match.refresh_from_db()
    if match.status != TournamentMatch.Status.RUNNING:
        return match
    if not match.started_at:
        return match
    handle1 = verified_handle(match.player1) if match.player1 else None
    handle2 = verified_handle(match.player2) if match.player2 else None
    if not handle1 and not handle2:
        raise TournamentError("Neither player has a verified Codeforces account.")
    p1_at = accepted_at(handle1, match.problem_external_id, match.started_at) if handle1 else None
    p2_at = accepted_at(handle2, match.problem_external_id, match.started_at) if handle2 else None
    if p1_at and p2_at:
        winner = match.player1 if p1_at <= p2_at else match.player2
    elif p1_at:
        winner = match.player1
    elif p2_at:
        winner = match.player2
    else:
        winner = None
    if winner is None and (not handle1 or not handle2):
        winner = match.player1 if handle1 else match.player2
    match.p1_submission_at = p1_at
    match.p2_submission_at = p2_at
    match.save(update_fields=["p1_submission_at", "p2_submission_at"])
    if winner is not None:
        return finish_match(match, winner)
    if match.ends_at and match.ends_at <= timezone.now():
        # A knockout match cannot stay open with no winner. A timeout advances one player.
        if (
            match.stage != TournamentMatch.Stage.QUALIFICATION
            and match.player1_id
            and match.player2_id
        ):
            winner = random.SystemRandom().choice([match.player1, match.player2])
            return finish_match(match, winner)
        return finish_match(match, None)
    return match


def start_qualification(tournament):
    if tournament.status != Tournament.Status.REGISTRATION:
        raise TournamentError("The tournament is not in registration.")
    registrations = _active_registrations(tournament)
    if len(registrations) < 2:
        raise TournamentError("At least two registered players are required.")
    with transaction.atomic():
        for seed, registration in enumerate(
            sorted(registrations, key=lambda row: -row.registered_at.timestamp()), start=1
        ):
            registration.seed = seed
            registration.save(update_fields=["seed"])
        tournament.status = Tournament.Status.QUALIFICATION
        tournament.current_round = 1
        tournament.save(update_fields=["status", "current_round"])
        _create_swiss_round(tournament, 1)
    return tournament


def _create_swiss_round(tournament, round_number):
    rows = standings(tournament)
    players = [row["user_id"] for row in rows]
    half = len(players) // 2
    matchups = []
    for index in range(half):
        matchups.append((players[index], players[index + half]))
    bye_user = players[-1] if len(players) % 2 == 1 else None
    played = {
        frozenset((match.player1_id, match.player2_id))
        for match in tournament.matches.filter(stage=TournamentMatch.Stage.QUALIFICATION)
        if match.player1_id and match.player2_id
    }
    # Avoid an immediate rematch by swapping the second player with a later pair.
    for index, (left, right) in enumerate(matchups):
        if frozenset((left, right)) in played:
            for other in range(index + 1, len(matchups)):
                candidate = matchups[other][1]
                if frozenset((left, candidate)) not in played:
                    matchups[index] = (left, candidate)
                    matchups[other] = (matchups[other][0], right)
                    break
    from django.contrib.auth import get_user_model

    User = get_user_model()
    for position, (left, right) in enumerate(matchups, start=1):
        match, _ = TournamentMatch.objects.get_or_create(
            tournament=tournament,
            stage=TournamentMatch.Stage.QUALIFICATION,
            round=round_number,
            position=position,
            defaults={"player1_id": left, "player2_id": right},
        )
        _schedule_match(match, tournament)
        for player_id in (left, right):
            notify(
                User.objects.get(pk=player_id),
                f"{tournament.name}: round {round_number}",
                "Your opponent and problem are ready on the tournament page.",
                kind=Notification.Kind.CONTEST,
                url=f"/tournaments/{tournament.slug}",
            )
    if bye_user:
        match, _ = TournamentMatch.objects.get_or_create(
            tournament=tournament,
            stage=TournamentMatch.Stage.QUALIFICATION,
            round=round_number,
            position=len(matchups) + 1,
            defaults={"player1_id": bye_user, "status": TournamentMatch.Status.BYE},
        )
        if match.status != TournamentMatch.Status.FINISHED:
            match.status = TournamentMatch.Status.FINISHED
            match.winner_id = bye_user
            match.started_at = match.started_at or timezone.now()
            match.finished_at = timezone.now()
            match.save(update_fields=["status", "winner", "started_at", "finished_at"])
            registration = tournament.registrations.filter(user_id=bye_user).first()
            if registration:
                registration.points += POINTS_BYE
                registration.wins += 1
                registration.save(update_fields=["points", "wins"])


def close_round(tournament):
    if tournament.status != Tournament.Status.QUALIFICATION:
        raise TournamentError("The qualification stage is not active.")
    matches = list(
        tournament.matches.filter(
            stage=TournamentMatch.Stage.QUALIFICATION, round=tournament.current_round
        )
    )
    for match in matches:
        if match.status == TournamentMatch.Status.RUNNING:
            try:
                resolve_match(match)
            except Exception:
                pass
        match.refresh_from_db()
    pending = [
        match for match in matches
        if match.status == TournamentMatch.Status.RUNNING
        and (not match.ends_at or match.ends_at > timezone.now())
    ]
    if pending:
        raise TournamentError("Some matches are still running. Wait for them to finish.")
    # A round that is past its end counts unsolved matches as draws.
    for match in matches:
        if match.status == TournamentMatch.Status.RUNNING:
            finish_match(match, None)

    if tournament.current_round < tournament.qualification_rounds:
        tournament.current_round += 1
        tournament.save(update_fields=["current_round"])
        _create_swiss_round(tournament, tournament.current_round)
    elif tournament.format == Tournament.Format.RANKED:
        finish_ranked(tournament)
        tournament.refresh_from_db()
    else:
        build_knockout(tournament)
    return tournament


RANKED_K_FACTOR = 32


def ranked_rating_delta(rank, total):
    """Rating change by final rank: first place gains the most, last loses the most."""
    if total <= 1:
        return 0
    return round(RANKED_K_FACTOR * (total + 1 - 2 * rank) / (total - 1))


def finish_ranked(tournament):
    """Finish a ranked competition and give every player a rating change by rank."""
    posted = []
    with transaction.atomic():
        locked = Tournament.objects.select_for_update().get(pk=tournament.pk)
        if locked.status == Tournament.Status.FINISHED:
            return locked
        if locked.format != Tournament.Format.RANKED or locked.status != Tournament.Status.QUALIFICATION:
            raise TournamentError("Only a running ranked competition can finish by rank.")
        rows = standings(locked)
        if len(rows) < 2:
            raise TournamentError("At least two players are required for a ranked competition.")
        registrations = {
            row.user_id: row
            for row in locked.registrations.select_related("user")
        }
        total = len(rows)
        for row in rows:
            registration = registrations[row["user_id"]]
            wanted = ranked_rating_delta(row["rank"], total)
            actual = apply_ranked_result(
                registration.user,
                wanted,
                wins=registration.wins,
                losses=registration.losses,
                draws=registration.draws,
            )
            registration.final_rank = row["rank"]
            registration.rating_delta = actual
            registration.save(update_fields=["final_rank", "rating_delta"])
            posted.append((registration.user, row["rank"], actual))
        locked.status = Tournament.Status.FINISHED
        locked.save(update_fields=["status"])
    for user, rank, delta in posted:
        change = f"{delta:+d}" if delta else "0"
        notify(
            user,
            "Ranked competition finished",
            f"{locked.name}: you ranked #{rank}. Rating change: {change}.",
            kind=Notification.Kind.CONTEST,
            url=f"/tournaments/{locked.slug}",
        )
    return locked


def _active_tournament_user_ids():
    return set(
        TournamentRegistration.objects.filter(
            status=TournamentRegistration.Status.REGISTERED,
            tournament__status__in=[
                Tournament.Status.REGISTRATION,
                Tournament.Status.QUALIFICATION,
                Tournament.Status.KNOCKOUT,
            ],
        ).values_list("user_id", flat=True)
    )


def create_random_competition(*, created_by, format, player_count=4, rounds=3, round_minutes=45, players=None):
    """Create and start a random competition with verified players.

    Elimination: each round pairs players; losers are removed until one winner stays.
    Ranked: every player plays each round; all players get a rating change by final rank.
    """
    if format not in (Tournament.Format.ELIMINATION, Tournament.Format.RANKED):
        raise TournamentError("Choose elimination or ranked competition.")
    active_ids = _active_tournament_user_ids()
    if players:
        selected = list(players)
        if len({player.pk for player in selected}) != len(selected):
            raise TournamentError("Choose each player only once.")
        if len(selected) < 2:
            raise TournamentError("Choose at least two players.")
        for user in selected:
            if not user.is_active:
                raise TournamentError("All players must be active.")
            if not verified_handle(user):
                raise TournamentError("All players need a verified Codeforces account.")
            if user.pk in active_ids:
                raise TournamentError(f"{display_name(user)} is already in an active competition.")
    else:
        from .battles import eligible_verified_users

        candidates = [
            user for user in eligible_verified_users() if user.pk not in active_ids
        ]
        count = max(2, min(int(player_count or 4), 16))
        if len(candidates) < count:
            raise TournamentError(
                f"At least {count} available verified players are required. "
                f"Only {len(candidates)} are available."
            )
        selected = random.SystemRandom().sample(candidates, count)

    count = len(selected)
    if format == Tournament.Format.RANKED:
        actual_rounds = max(1, min(int(rounds or 3), max(1, count - 1)))
        description = (
            "Random ranked competition: all players play one opponent each round. "
            "Every player gets a competitive rating change by final rank."
        )
        label = "Random ranked competition"
    else:
        actual_rounds = 0
        description = (
            "Random elimination: every player plays one opponent each round. "
            "The loser is removed and the winner advances."
        )
        label = "Random elimination"

    now = timezone.now()
    minutes = max(15, min(int(round_minutes or 45), 120))
    name = f"{label} · {timezone.localtime(now).strftime('%b %d, %Y %H:%M')}"[:140]
    with transaction.atomic():
        tournament = Tournament.objects.create(
            name=name,
            slug=Tournament.make_slug(name),
            description=description,
            format=format,
            status=Tournament.Status.REGISTRATION,
            max_players=count,
            qualification_rounds=actual_rounds,
            qualifiers=0,
            round_minutes=minutes,
            registration_deadline=now,
            starts_at=now,
            created_by=created_by,
        )
        random.SystemRandom().shuffle(selected)
        for user in selected:
            TournamentRegistration.objects.create(tournament=tournament, user=user)
        if format == Tournament.Format.ELIMINATION:
            start_random_knockout(tournament)
        else:
            start_qualification(tournament)

    if format == Tournament.Format.ELIMINATION:
        for user in selected:
            notify(
                user,
                "Random elimination started",
                f"{tournament.name}: your first opponent and problem are ready.",
                kind=Notification.Kind.CONTEST,
                url=f"/tournaments/{tournament.slug}",
            )
    return tournament


def _build_knockout_bracket(tournament, player_ids):
    players = list(player_ids)
    if len(players) < 2:
        raise TournamentError("At least two players are required for the knockout stage.")
    size = 2 ** math.ceil(math.log2(len(players)))
    players += [None] * (size - len(players))
    rounds = int(math.log2(size))

    with transaction.atomic():
        skeleton = {}
        for round_number in range(1, rounds + 1):
            positions = size // (2 ** round_number)
            for position in range(1, positions + 1):
                match = TournamentMatch.objects.create(
                    tournament=tournament,
                    stage=TournamentMatch.Stage.KNOCKOUT,
                    round=round_number,
                    position=position,
                )
                skeleton[(round_number, position)] = match
        for (round_number, position), match in skeleton.items():
            if round_number < rounds:
                match.next_match = skeleton[(round_number + 1, (position + 1) // 2)]
                match.next_slot = 1 if position % 2 == 1 else 2
                match.save(update_fields=["next_match", "next_slot"])

        # Standard seeding: 1 plays the last seed, 2 plays the second last, and so on.
        pairings = []
        for index in range(size // 2):
            pairings.append((players[index], players[size - 1 - index]))
        for position, (left, right) in enumerate(pairings, start=1):
            match = skeleton[(1, position)]
            match.player1_id = left
            match.player2_id = right
            match.save(update_fields=["player1", "player2"])
            if left or right:
                _schedule_match(match, tournament)
    return tournament


def build_knockout(tournament):
    rows = standings(tournament)
    slot_count = min(tournament.qualifiers, len(rows))
    if slot_count < 2:
        raise TournamentError("At least two players must qualify.")
    # Trophies need a third-place match, so use at least four players when possible.
    if slot_count < 4 and len(rows) >= 4:
        slot_count = 4
    players = [row["user_id"] for row in rows[:slot_count]]
    with transaction.atomic():
        tournament.status = Tournament.Status.KNOCKOUT
        tournament.current_round = 1
        tournament.save(update_fields=["status", "current_round"])
        _build_knockout_bracket(tournament, players)
    return tournament


def start_random_knockout(tournament):
    """Start a random single-elimination bracket immediately.

    The admin can start this before the scheduled registration deadline. Losers
    leave the bracket and the final creates the normal CODEPULSE trophies.
    """
    if tournament.status not in (Tournament.Status.DRAFT, Tournament.Status.REGISTRATION):
        raise TournamentError("The tournament is not open for a new knockout bracket.")
    registrations = _active_registrations(tournament)
    if len(registrations) < 2:
        raise TournamentError("At least two registered players are required.")
    players = [row.user_id for row in registrations]
    random.SystemRandom().shuffle(players)
    with transaction.atomic():
        for seed, user_id in enumerate(players, start=1):
            tournament.registrations.filter(user_id=user_id).update(seed=seed)
        tournament.status = Tournament.Status.KNOCKOUT
        tournament.current_round = 1
        tournament.save(update_fields=["status", "current_round"])
        _build_knockout_bracket(tournament, players)
    return tournament


def disqualify(tournament, user):
    """Remove a player from a tournament after cheating or a rule violation."""
    registration = tournament.registrations.filter(user=user).first()
    if not registration:
        raise TournamentError(f"{display_name(user)} is not registered in {tournament.name}.")
    if registration.status == TournamentRegistration.Status.DISQUALIFIED:
        return registration
    registration.status = TournamentRegistration.Status.DISQUALIFIED
    registration.save(update_fields=["status"])

    matches = (
        TournamentMatch.objects.filter(tournament=tournament)
        .filter(Q(player1=user) | Q(player2=user))
        .exclude(status__in=[TournamentMatch.Status.FINISHED, TournamentMatch.Status.BYE])
        .order_by("stage", "round", "position")
    )
    for match in matches:
        other = match.player2 if match.player1_id == user.pk else match.player1
        match.refresh_from_db()
        if user.pk not in (match.player1_id, match.player2_id):
            continue
        if match.status == TournamentMatch.Status.RUNNING and match.player1_id and match.player2_id:
            finish_match(match, other)
            continue
        if match.player1_id == user.pk:
            match.player1 = None
        if match.player2_id == user.pk:
            match.player2 = None
        match.save(update_fields=["player1", "player2"])
        if match.player1_id or match.player2_id:
            match.status = TournamentMatch.Status.SCHEDULED
            match.save(update_fields=["status"])
            _schedule_match(match, tournament)
        else:
            match.status = TournamentMatch.Status.BYE
            match.finished_at = timezone.now()
            match.save(update_fields=["status", "finished_at"])
    notify(
        user,
        "Removed from tournament",
        f"An admin removed you from {tournament.name}.",
        kind=Notification.Kind.CONTEST,
        url=f"/tournaments/{tournament.slug}",
    )
    return registration


def _semifinal_matches(tournament):
    final = tournament.matches.filter(
        stage=TournamentMatch.Stage.KNOCKOUT
    ).order_by("-round").first()
    if not final:
        return []
    return list(
        tournament.matches.filter(stage=TournamentMatch.Stage.KNOCKOUT, round=final.round - 1)
    )


def _maybe_create_third_place(tournament):
    if tournament.status != Tournament.Status.KNOCKOUT:
        return
    if tournament.matches.filter(stage=TournamentMatch.Stage.THIRD_PLACE).exists():
        return
    semifinals = _semifinal_matches(tournament)
    if len(semifinals) != 2:
        return
    if any(match.status != TournamentMatch.Status.FINISHED for match in semifinals):
        return
    losers = []
    for match in semifinals:
        if not match.player1_id or not match.player2_id:
            return
        loser = match.player2 if match.winner_id == match.player1_id else match.player1
        losers.append(loser)
    match = TournamentMatch.objects.create(
        tournament=tournament,
        stage=TournamentMatch.Stage.THIRD_PLACE,
        round=1,
        position=1,
        player1=losers[0],
        player2=losers[1],
    )
    _schedule_match(match, tournament)


def _maybe_finish_tournament(tournament):
    tournament.refresh_from_db()
    if tournament.status != Tournament.Status.KNOCKOUT:
        return
    final = (
        tournament.matches.filter(stage=TournamentMatch.Stage.KNOCKOUT)
        .order_by("-round", "-position")
        .first()
    )
    if not final or final.status != TournamentMatch.Status.FINISHED:
        return
    if not final.winner_id:
        return
    # The Bronze Cup needs the third-place match. Do not close the tournament before it.
    third = tournament.matches.filter(stage=TournamentMatch.Stage.THIRD_PLACE).first()
    if third and third.status != TournamentMatch.Status.FINISHED:
        return
    finalists = [final.player1, final.player2]
    runner_up = final.player2 if final.winner_id == final.player1_id else final.player1
    with transaction.atomic():
        Trophy.objects.get_or_create(
            tournament=tournament,
            kind=Trophy.Kind.DIAMOND,
            defaults={"user": final.winner, "placement": 1},
        )
        if runner_up:
            Trophy.objects.get_or_create(
                tournament=tournament,
                kind=Trophy.Kind.SILVER,
                defaults={"user": runner_up, "placement": 2},
            )
        if third and third.winner_id:
            Trophy.objects.get_or_create(
                tournament=tournament,
                kind=Trophy.Kind.BRONZE,
                defaults={"user": third.winner, "placement": 3},
            )
        tournament.status = Tournament.Status.FINISHED
        tournament.save(update_fields=["status"])

    winners = [("Diamond Cup", final.winner, Trophy.Kind.DIAMOND)]
    if runner_up:
        winners.append(("Silver Cup", runner_up, Trophy.Kind.SILVER))
    if third and third.winner_id:
        winners.append(("Bronze Cup", third.winner, Trophy.Kind.BRONZE))
    for label, player, _kind in winners:
        if player:
            notify(
                player,
                f"{label} earned",
                f"You earned the {label} in {tournament.name}.",
                kind=Notification.Kind.CONTEST,
                url="/profile/trophies",
            )
    for player in finalists:
        if player and player.pk != final.winner_id:
            notify(
                player,
                "Tournament finished",
                f"{tournament.name} is complete. Your placement is recorded.",
                kind=Notification.Kind.CONTEST,
                url=f"/tournaments/{tournament.slug}",
            )
