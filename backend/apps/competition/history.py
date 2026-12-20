"""Competition history helpers for the control center.

All deletions are explicit, transactional, and return counts for messages.
Deleting a player's tournament history is refused while the player is in an
active tournament, so a bracket is never broken by a history cleanup.
"""
from django.db import transaction
from django.db.models import Q

from apps.contests.models import Contest, RatingHistory

from .models import (
    Battle,
    MatchmakingTicket,
    TeamInvitation,
    TeamSubmission,
    Tournament,
    TournamentMatch,
    TournamentRegistration,
    Trophy,
)

ACTIVE_TOURNAMENT_STATUSES = (
    Tournament.Status.REGISTRATION,
    Tournament.Status.QUALIFICATION,
    Tournament.Status.KNOCKOUT,
)


class HistoryError(Exception):
    pass


def player_history_counts(user):
    return {
        "battles": Battle.objects.filter(Q(player1=user) | Q(player2=user)).count(),
        "tournaments": TournamentRegistration.objects.filter(user=user).count(),
        "trophies": Trophy.objects.filter(user=user).count(),
        "team_submissions": TeamSubmission.objects.filter(user=user).count(),
        "contests": Contest.objects.filter(user=user).count(),
        "rating_points": RatingHistory.objects.filter(user=user).count(),
    }


def delete_player_battle_history(user):
    battles = Battle.objects.filter(Q(player1=user) | Q(player2=user))
    count = battles.count()
    with transaction.atomic():
        battles.delete()
        MatchmakingTicket.objects.filter(user=user).delete()
    return count


def delete_player_tournament_history(user):
    active = TournamentRegistration.objects.filter(
        user=user,
        status=TournamentRegistration.Status.REGISTERED,
        tournament__status__in=ACTIVE_TOURNAMENT_STATUSES,
    )
    if active.exists():
        raise HistoryError(
            "This player is in an active tournament. Finish or delete that tournament first."
        )
    with transaction.atomic():
        trophies = Trophy.objects.filter(user=user)
        trophy_count = trophies.count()
        trophies.delete()
        registrations = TournamentRegistration.objects.filter(user=user)
        registration_count = registrations.count()
        registrations.delete()
        matches = TournamentMatch.objects.filter(
            Q(player1=user) | Q(player2=user) | Q(winner=user)
        )
        match_count = matches.count()
        if match_count:
            matches.filter(player1=user).update(player1=None)
            matches.filter(player2=user).update(player2=None)
            matches.filter(winner=user).update(winner=None)
    return registration_count, trophy_count, match_count


def delete_player_team_history(user):
    with transaction.atomic():
        submissions = TeamSubmission.objects.filter(user=user)
        count = submissions.count()
        submissions.delete()
        TeamInvitation.objects.filter(invited_user=user).delete()
    return count


def delete_player_contest_history(user):
    with transaction.atomic():
        rating_count = RatingHistory.objects.filter(user=user).count()
        contest_count = Contest.objects.filter(user=user).count()
        RatingHistory.objects.filter(user=user).delete()
        Contest.objects.filter(user=user).delete()
    return contest_count, rating_count


def delete_all_player_history(user):
    with transaction.atomic():
        battles = delete_player_battle_history(user)
        registrations, trophies, matches = delete_player_tournament_history(user)
        team_submissions = delete_player_team_history(user)
        contests, rating_points = delete_player_contest_history(user)
    return {
        "battles": battles,
        "registrations": registrations,
        "trophies": trophies,
        "matches": matches,
        "team_submissions": team_submissions,
        "contests": contests,
        "rating_points": rating_points,
    }
