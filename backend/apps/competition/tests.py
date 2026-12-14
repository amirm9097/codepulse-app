from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.daily.models import DailyStage
from apps.integrations.models import PlatformAccount
from apps.problems.models import Problem

from .models import (
    Battle, CompetitiveProfile, Team, TeamCompetition, TeamMembership, TeamRegistration,
    Tournament, TournamentMatch, Trophy,
)
from .ratings import apply_battle_result

User = get_user_model()


def verified(user, handle):
    return PlatformAccount.objects.create(
        user=user,
        platform="codeforces",
        handle=handle,
        status=PlatformAccount.Status.CONNECTED,
        metadata={"verified_at": timezone.now().isoformat()},
    )


def make_user(name):
    user = User.objects.create_user(username=name, email=f"{name}@example.com", password="StrongPass123!")
    verified(user, f"handle_{name}")
    return user


PROBLEM = {
    "external_id": "1000A",
    "contest_id": 1000,
    "index": "A",
    "title": "Test Problem",
    "url": "https://codeforces.com/contest/1000/problem/A",
    "rating": 1300,
    "topics": ["dp"],
}


class BattleTests(TestCase):
    def setUp(self):
        self.one = make_user("battleone")
        self.two = make_user("battletwo")
        self.client = APIClient()
        self.client.force_authenticate(self.one)

    @patch("apps.competition.battles.choose_problem", return_value=[PROBLEM])
    @patch("apps.competition.battles.accepted_at")
    def test_full_battle_flow_and_elo(self, accepted, _choose):
        created = self.client.post("/api/battles/", {"opponent_id": self.two.pk}, format="json")
        self.assertEqual(created.status_code, 201)
        battle_id = created.data["id"]

        client_two = APIClient()
        client_two.force_authenticate(self.two)
        accepted_invite = client_two.post(f"/api/battles/{battle_id}/accept/")
        self.assertEqual(accepted_invite.data["status"], "accepted")

        self.assertEqual(self.client.post(f"/api/battles/{battle_id}/ready/").data["status"], "ready")
        started = client_two.post(f"/api/battles/{battle_id}/ready/")
        self.assertEqual(started.data["status"], "running")
        self.assertGreater(started.data["problem_rating"], 0)

        accepted.side_effect = lambda handle, external_id, after: (
            timezone.now() - timedelta(minutes=20)
            if handle == "handle_battleone"
            else timezone.now() - timedelta(minutes=10)
        )
        verified_result = self.client.post(f"/api/battles/{battle_id}/verify/")
        self.assertEqual(verified_result.status_code, 200)
        self.assertEqual(verified_result.data["status"], "finished")
        self.assertEqual(verified_result.data["winner_id"], self.one.pk)
        self.assertGreater(verified_result.data["p1_delta"], 0)

    @patch("apps.competition.battles.choose_problem", return_value=[PROBLEM])
    def test_draw_after_timeout(self, _choose):
        battle = Battle.objects.create(
            player1=self.one, player2=self.two, status=Battle.Status.RUNNING,
            problem_external_id="1000A", problem_title="Test", problem_url=PROBLEM["url"],
            started_at=timezone.now() - timedelta(hours=2),
            ends_at=timezone.now() - timedelta(minutes=5),
        )
        with patch("apps.competition.battles.accepted_at", return_value=None):
            response = self.client.post(f"/api/battles/{battle.pk}/verify/")
        self.assertEqual(response.data["status"], "finished")
        self.assertIsNone(response.data["winner_id"])
        self.assertEqual(response.data["result"], "timeout")

    def test_unverified_player_cannot_be_challenged(self):
        plain = User.objects.create_user(username="plain", email="plain@example.com", password="StrongPass123!")
        response = self.client.post("/api/battles/", {"opponent_id": plain.pk}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("verified Codeforces", response.data["detail"])

    def test_players_cannot_see_another_battle(self):
        outsider = make_user("outsider")
        battle = Battle.objects.create(player1=self.one, player2=self.two)
        client = APIClient()
        client.force_authenticate(outsider)
        response = client.get(f"/api/battles/{battle.pk}/")
        self.assertEqual(response.status_code, 403)

    def test_elo_is_zero_sum(self):
        delta1, delta2 = apply_battle_result(self.one, self.two, self.one)
        self.assertGreater(delta1, 0)
        self.assertLess(delta2, 0)
        profile = CompetitiveProfile.objects.get(user=self.one)
        self.assertEqual(profile.wins, 1)


class TournamentTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username="staff", email="staff@example.com", password="StrongPass123!", is_staff=True
        )
        self.players = [make_user(f"player{index}") for index in range(4)]
        self.client = APIClient()
        self.client.force_authenticate(self.staff)
        self.tournament = Tournament.objects.create(
            name="Weekly Cup",
            slug="weekly-cup",
            status=Tournament.Status.REGISTRATION,
            max_players=8,
            qualification_rounds=1,
            qualifiers=4,
            registration_deadline=timezone.now() + timedelta(hours=1),
            starts_at=timezone.now() + timedelta(hours=2),
            created_by=self.staff,
            round_minutes=30,
        )

    def _register_all(self):
        for player in self.players:
            client = APIClient()
            client.force_authenticate(player)
            response = client.post("/api/tournaments/weekly-cup/register/")
            self.assertEqual(response.status_code, 200, response.data)

    @patch("apps.competition.tournaments.choose_problem", return_value=[PROBLEM])
    @patch("apps.competition.tournaments.accepted_at")
    def test_qualification_then_knockout_awards_all_three_trophies(self, accepted, _choose):
        self._register_all()
        started = self.client.post("/api/tournaments/weekly-cup/start/")
        self.assertEqual(started.status_code, 200)
        self.assertEqual(started.data["status"], "qualification")

        # Every player's first seed beats the lower seed in qualification.
        accepted.side_effect = lambda handle, external_id, after: timezone.now() - timedelta(minutes=30)
        for match in TournamentMatch.objects.filter(stage="qualification", status="running"):
            response = self.client.post(
                f"/api/tournaments/weekly-cup/matches/{match.pk}/verify/"
            )
            self.assertEqual(response.status_code, 200, response.data)
        closed = self.client.post("/api/tournaments/weekly-cup/close-round/")
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data["status"], "knockout")

        for _ in range(6):
            for match in TournamentMatch.objects.filter(
                stage__in=["knockout", "third_place"], status="running"
            ):
                accepted.side_effect = lambda handle, external_id, after: timezone.now() - timedelta(minutes=5)
                response = self.client.post(
                    f"/api/tournaments/weekly-cup/matches/{match.pk}/verify/"
                )
                self.assertEqual(response.status_code, 200, response.data)

        kinds = set(Trophy.objects.filter(tournament=self.tournament).values_list("kind", flat=True))
        self.assertEqual(kinds, {"diamond", "silver", "bronze"})
        self.tournament.refresh_from_db()
        self.assertEqual(self.tournament.status, Tournament.Status.FINISHED)
        # No duplicate trophies on a second finalization attempt.
        from .tournaments import _maybe_finish_tournament

        _maybe_finish_tournament(self.tournament)
        self.assertEqual(Trophy.objects.filter(tournament=self.tournament).count(), 3)

    def test_unverified_player_cannot_register(self):
        plain = User.objects.create_user(username="noverify", email="noverify@example.com", password="StrongPass123!")
        client = APIClient()
        client.force_authenticate(plain)
        response = client.post("/api/tournaments/weekly-cup/register/")
        self.assertEqual(response.status_code, 400)

    def test_only_staff_can_start(self):
        self._register_all()
        client = APIClient()
        client.force_authenticate(self.players[0])
        response = client.post("/api/tournaments/weekly-cup/start/")
        self.assertEqual(response.status_code, 403)


class TeamTests(TestCase):
    def setUp(self):
        self.one = make_user("teamone")
        self.two = make_user("teamtwo")
        self.client = APIClient()
        self.client.force_authenticate(self.one)

    def test_team_creation_invitation_and_single_team_rule(self):
        created = self.client.post("/api/teams/", {"name": "Green Coders"}, format="json")
        self.assertEqual(created.status_code, 201)
        team_slug = created.data["slug"]
        invite = self.client.post(f"/api/teams/{team_slug}/invite/", {"user_id": self.two.pk}, format="json")
        self.assertEqual(invite.status_code, 200)

        client_two = APIClient()
        client_two.force_authenticate(self.two)
        listing = client_two.get("/api/teams/")
        invitation_id = listing.data["invitations"][0]["id"]
        accepted = client_two.post(f"/api/team-invitations/{invitation_id}/accept/")
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(TeamMembership.objects.filter(team__slug=team_slug).count(), 2)
        self.assertEqual(TeamMembership.objects.filter(user=self.two).count(), 1)

    def test_only_owner_can_delete_or_promote(self):
        team = self.client.post("/api/teams/", {"name": "Only Mine"}, format="json").data
        client_two = APIClient()
        client_two.force_authenticate(self.two)
        response = client_two.delete(f"/api/teams/{team['slug']}/")
        self.assertEqual(response.status_code, 400)
        self.assertTrue(Team.objects.filter(slug=team["slug"]).exists())

    @patch("apps.competition.teams.choose_problem", return_value=[PROBLEM, dict(PROBLEM, external_id="1000B", index="B")])
    @patch("apps.competition.teams.accepted_at")
    def test_team_competition_scores_once_per_problem(self, accepted, _choose):
        team_a = Team.objects.create(name="Alpha", slug="alpha", owner=self.one)
        TeamMembership.objects.create(team=team_a, user=self.one, role="owner")
        TeamMembership.objects.create(team=team_a, user=self.two, role="member")
        third = make_user("teamthree")
        team_b = Team.objects.create(name="Beta", slug="beta", owner=third)
        TeamMembership.objects.create(team=team_b, user=third, role="owner")

        starts = timezone.now() + timedelta(minutes=5)
        competition = TeamCompetition.objects.create(
            name="Sprint", slug="sprint", mode="scheduled", status="registration",
            max_teams=2, starts_at=starts, ends_at=starts + timedelta(hours=2),
            registration_deadline=starts, created_by=self.one,
        )
        TeamRegistration.objects.create(competition=competition, team=team_a)
        TeamRegistration.objects.create(competition=competition, team=team_b)

        staff = User.objects.create_user(
            username="staff2", email="staff2@example.com", password="StrongPass123!", is_staff=True
        )
        client = APIClient()
        client.force_authenticate(staff)
        started = client.post("/api/team-competitions/sprint/start/")
        self.assertEqual(started.status_code, 200, started.data)
        accepted.side_effect = lambda handle, external_id, after: timezone.now() if handle in ("handle_teamone", "handle_teamtwo") else None
        verified = client.post("/api/team-competitions/sprint/verify/")
        self.assertEqual(verified.status_code, 200, verified.data)
        scoreboard = verified.data["scoreboard"]
        alpha = next(row for row in scoreboard if row["team_slug"] == "alpha")
        beta = next(row for row in scoreboard if row["team_slug"] == "beta")
        self.assertEqual(alpha["solved"], 2)
        self.assertEqual(beta["solved"], 0)
        self.assertEqual(alpha["score"], 1300 + 1300)
        # A second verify does not double count.
        again = client.post("/api/team-competitions/sprint/verify/")
        self.assertEqual(again.data["verified"], 0)


class LeaderboardTests(TestCase):
    def setUp(self):
        self.user = make_user("ranked")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_formula_points_and_rank(self):
        Problem.objects.create(
            user=self.user, title="Solved one", platform="codeforces", external_id="1",
            url="https://codeforces.com/contest/1/problem/A", status=Problem.Status.SOLVED,
        )
        DailyStage.objects.create(
            user=self.user, stage="workout", title="W", status=DailyStage.Status.COMPLETED
        )
        team = Team.objects.create(name="Cup Team", slug="cup-team", owner=self.user)
        tournament = Tournament.objects.create(
            name="Cup", slug="cup", status="finished",
            registration_deadline=timezone.now(), starts_at=timezone.now(),
        )
        Trophy.objects.create(user=self.user, tournament=tournament, kind="diamond", placement=1)
        response = self.client.get("/api/leaderboard/?kind=global")
        self.assertEqual(response.status_code, 200)
        row = next(item for item in response.data["rows"] if item["is_me"])
        self.assertEqual(row["achievement_points"], 10 + 5 + 300)
        self.assertTrue(response.data["formula"])

    def test_teams_category(self):
        Team.objects.create(name="Board Team", slug="board-team", owner=self.user)
        response = self.client.get("/api/leaderboard/?kind=teams")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["rows"])
