"""CODEPULSE competitive rating (Elo).

This rating is separate from the official Codeforces rating and from
achievement points. CODEPULSE never changes a Codeforces rating.
"""
from .models import CompetitiveProfile

K_FACTOR = 32
MIN_RATING = 100


def profile_for(user):
    profile, _ = CompetitiveProfile.objects.get_or_create(
        user=user, defaults={"rating": 1200, "peak_rating": 1200}
    )
    return profile


def expected_score(rating, opponent_rating):
    return 1.0 / (1.0 + 10 ** ((opponent_rating - rating) / 400))


def apply_battle_result(player1, player2, winner):
    """Return the deltas and persist the new ratings in one transaction."""
    from django.db import transaction

    with transaction.atomic():
        profiles = {
            user.pk: CompetitiveProfile.objects.select_for_update().get_or_create(
                user=user, defaults={"rating": 1200, "peak_rating": 1200}
            )[0]
            for user in (player1, player2)
        }
        p1 = profiles[player1.pk]
        p2 = profiles[player2.pk]
        if winner is None:
            score1 = score2 = 0.5
            p1.draws += 1
            p2.draws += 1
        elif winner.pk == player1.pk:
            score1, score2 = 1.0, 0.0
            p1.wins += 1
            p2.losses += 1
        else:
            score1, score2 = 0.0, 1.0
            p1.losses += 1
            p2.wins += 1

        delta1 = round(K_FACTOR * (score1 - expected_score(p1.rating, p2.rating)))
        delta2 = round(K_FACTOR * (score2 - expected_score(p2.rating, p1.rating)))

        p1.rating = max(MIN_RATING, p1.rating + delta1)
        p2.rating = max(MIN_RATING, p2.rating + delta2)
        p1.peak_rating = max(p1.peak_rating, p1.rating)
        p2.peak_rating = max(p2.peak_rating, p2.rating)
        p1.save(update_fields=["rating", "peak_rating", "wins", "losses", "draws", "updated_at"])
        p2.save(update_fields=["rating", "peak_rating", "wins", "losses", "draws", "updated_at"])
    return delta1, delta2


def apply_ranked_result(user, delta, *, wins=0, losses=0, draws=0):
    """Apply a final rank rating change to one player and return the real change."""
    from django.db import transaction

    with transaction.atomic():
        profile, _ = CompetitiveProfile.objects.select_for_update().get_or_create(
            user=user, defaults={"rating": 1200, "peak_rating": 1200}
        )
        before = profile.rating
        profile.rating = max(MIN_RATING, before + delta)
        profile.peak_rating = max(profile.peak_rating, profile.rating)
        profile.wins += wins
        profile.losses += losses
        profile.draws += draws
        profile.save(update_fields=["rating", "peak_rating", "wins", "losses", "draws", "updated_at"])
        return profile.rating - before


def apply_team_result(winner_team, loser_team):
    """A small, explicit team result change. Documented in the API response."""
    if winner_team is None or loser_team is None:
        return
    from django.db import transaction

    from .models import Team

    with transaction.atomic():
        teams = {
            team.pk: Team.objects.select_for_update().get(pk=team.pk)
            for team in (winner_team, loser_team)
        }
        winning = teams[winner_team.pk]
        losing = teams[loser_team.pk]
        winning.rating += 25
        losing.rating = max(MIN_RATING, losing.rating - 25)
        winning.wins += 1
        losing.losses += 1
        winning.save(update_fields=["rating", "wins"])
        losing.save(update_fields=["rating", "losses"])
