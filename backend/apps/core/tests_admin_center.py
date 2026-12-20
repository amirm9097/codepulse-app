from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken

from apps.competition import tournaments as tournament_service
from apps.competition.judging import choose_problem
from apps.competition.models import (
    CompetitiveProfile,
    Team,
    TeamCompetition,
    TeamRegistration,
    Tournament,
    TournamentMatch,
    TournamentRegistration,
)
from apps.contests.models import ProblemBankEntry
from apps.integrations.models import PlatformAccount
from apps.notifications.models import Notification

User = get_user_model()

PROBLEM = {
    "external_id": "1000A",
    "contest_id": 1000,
    "index": "A",
    "title": "Test Problem",
    "url": "https://codeforces.com/contest/1000/problem/A",
    "rating": 1300,
    "topics": ["dp"],
}


def make_user(name, *, verified=False, is_staff=False, is_superuser=False):
    user = User.objects.create_user(
        username=name,
        email=f"{name}@example.com",
        password="StrongPass12345!",
        is_staff=is_staff,
        is_superuser=is_superuser,
    )
    if verified:
        PlatformAccount.objects.create(
            user=user,
            platform=PlatformAccount.Platform.CODEFORCES,
            handle=f"handle_{name}",
            status=PlatformAccount.Status.CONNECTED,
            metadata={"verified_at": timezone.now().isoformat()},
        )
    return user


class AdminCenterTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = make_user("controladmin", is_staff=True, is_superuser=True)
        self.client.force_login(self.admin)

    def test_dashboard_and_all_sidebar_pages_load(self):
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Overview")
        self.assertContains(response, "Random competition")
        self.assertNotContains(response, "Start random battle")
        self.assertContains(response, "Send email / notice")
        self.assertContains(response, "CODEPULSE")

        names = [
            "admin:accounts_user_changelist",
            "admin:accounts_profile_changelist",
            "admin:token_blacklist_outstandingtoken_changelist",
            "admin:token_blacklist_blacklistedtoken_changelist",
            "admin:friends_friendrequest_changelist",
            "admin:friends_friendship_changelist",
            "admin:groups_group_changelist",
            "admin:groups_groupmember_changelist",
            "admin:goals_goal_changelist",
            "admin:goals_goalprogress_changelist",
            "admin:competition_competitionsetting_changelist",
            "admin:competition_battle_changelist",
            "admin:competition_matchmakingticket_changelist",
            "admin:competition_tournament_changelist",
            "admin:competition_tournamentregistration_changelist",
            "admin:competition_tournamentmatch_changelist",
            "admin:competition_trophy_changelist",
            "admin:competition_team_changelist",
            "admin:competition_teammembership_changelist",
            "admin:competition_teaminvitation_changelist",
            "admin:competition_teamcompetition_changelist",
            "admin:competition_teamregistration_changelist",
            "admin:competition_teamsubmission_changelist",
            "admin:contests_contest_changelist",
            "admin:contests_contestproblem_changelist",
            "admin:contests_problembankentry_changelist",
            "admin:contests_ratinghistory_changelist",
            "admin:contests_upcomingcontest_changelist",
            "admin:problems_problem_changelist",
            "admin:problems_problemattempt_changelist",
            "admin:reviews_review_changelist",
            "admin:reviews_reviewevent_changelist",
            "admin:daily_dailystage_changelist",
            "admin:daily_recommendationlog_changelist",
            "admin:daily_recommendationfeedback_changelist",
            "admin:learning_learningpath_changelist",
            "admin:learning_learningtopic_changelist",
            "admin:learning_pathenrollment_changelist",
            "admin:learning_learningprogress_changelist",
            "admin:integrations_platformaccount_changelist",
            "admin:integrations_verificationchallenge_changelist",
            "admin:integrations_syncrecord_changelist",
            "admin:integrations_remotecatalog_changelist",
            "admin:notifications_notification_changelist",
            "admin:notifications_notificationpreference_changelist",
            "admin:core_sitemodule_changelist",
            "admin:codepulse_email",
            "admin:codepulse_random_competition",
            "admin:codepulse_create_admin",
            "admin:codepulse_admin_access",
            "admin:codepulse_competition_history",
            "admin:codepulse_player_history",
        ]
        for name in names:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_custom_email_sends_to_selected_active_users(self):
        active = make_user("emailtarget")
        make_user("emailother")
        banned = make_user("emailbanned")
        banned.is_active = False
        banned.save(update_fields=["is_active"])

        response = self.client.post(
            reverse("admin:codepulse_email"),
            {
                "recipients": "selected",
                "selected_emails": active.email,
                "subject": "Scheduled maintenance",
                "message": "The service will restart tonight.",
                "channels": ["email", "notification"],
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [active.email])
        self.assertEqual(mail.outbox[0].subject, "Scheduled maintenance")
        self.assertEqual(Notification.objects.filter(user=active).count(), 1)
        self.assertFalse(Notification.objects.filter(user__email="emailother@example.com").exists())

    def test_custom_email_form_rejects_empty_selected_recipients(self):
        response = self.client.post(
            reverse("admin:codepulse_email"),
            {
                "recipients": "selected",
                "selected_emails": "",
                "subject": "Hello",
                "message": "Body",
                "channels": ["notification"],
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Enter at least one email address.")

    @patch("apps.competition.tournaments.choose_problem", return_value=[PROBLEM])
    def test_random_competition_view_creates_elimination_bracket(self, _choose):
        players = [make_user(f"randomelemination{i}", verified=True) for i in range(4)]
        response = self.client.post(
            reverse("admin:codepulse_random_competition"),
            {
                "format": "elimination",
                "player_count": 4,
                "players": [player.pk for player in players],
                "rounds": 3,
                "round_minutes": 45,
            },
        )
        self.assertEqual(response.status_code, 302)
        tournament = Tournament.objects.get(format=Tournament.Format.ELIMINATION)
        self.assertEqual(tournament.status, Tournament.Status.KNOCKOUT)
        self.assertEqual(tournament.registrations.count(), 4)
        first_round = list(tournament.matches.filter(round=1))
        self.assertEqual(len(first_round), 2)
        ids = {match.player1_id for match in first_round} | {match.player2_id for match in first_round}
        self.assertEqual(ids, {player.pk for player in players})
        self.assertTrue(all(match.problem_external_id == "1000A" for match in first_round))

    @patch("apps.competition.tournaments.choose_problem", return_value=[PROBLEM])
    def test_random_competition_view_creates_ranked_rounds(self, _choose):
        players = [make_user(f"randomranked{i}", verified=True) for i in range(4)]
        response = self.client.post(
            reverse("admin:codepulse_random_competition"),
            {
                "format": "ranked",
                "player_count": 4,
                "players": [player.pk for player in players],
                "rounds": 3,
                "round_minutes": 30,
            },
        )
        self.assertEqual(response.status_code, 302)
        tournament = Tournament.objects.get(format=Tournament.Format.RANKED)
        self.assertEqual(tournament.status, Tournament.Status.QUALIFICATION)
        self.assertEqual(tournament.qualification_rounds, 3)
        self.assertEqual(tournament.registrations.count(), 4)
        self.assertEqual(tournament.matches.filter(round=1, status="running").count(), 2)

    @patch("apps.competition.tournaments.choose_problem", return_value=[PROBLEM])
    @patch("apps.competition.tournaments.accepted_at", return_value=timezone.now())
    def test_ranked_competition_gives_every_player_rating_by_rank(self, _accepted, _choose):
        players = [make_user(f"rankedrating{i}", verified=True) for i in range(4)]
        tournament = tournament_service.create_random_competition(
            created_by=self.admin,
            format=Tournament.Format.RANKED,
            players=players,
            rounds=3,
            round_minutes=30,
        )
        for _ in range(3):
            tournament.refresh_from_db()
            if tournament.status == Tournament.Status.FINISHED:
                break
            tournament_service.close_round(tournament)
        tournament.refresh_from_db()
        self.assertEqual(tournament.status, Tournament.Status.FINISHED)
        registrations = list(tournament.registrations.order_by("final_rank"))
        self.assertEqual([row.final_rank for row in registrations], [1, 2, 3, 4])
        self.assertEqual([row.rating_delta for row in registrations], [32, 11, -11, -32])
        self.assertEqual(sum(row.rating_delta for row in registrations), 0)
        profiles = {row.user_id: CompetitiveProfile.objects.get(user_id=row.user_id) for row in registrations}
        self.assertEqual(profiles[registrations[0].user_id].rating, 1232)
        self.assertEqual(profiles[registrations[-1].user_id].rating, 1168)
        self.assertEqual(profiles[registrations[0].user_id].wins, registrations[0].wins)
        # Running a second close on a finished event must not add rating again.
        tournament.refresh_from_db()
        self.assertEqual(profiles[registrations[0].user_id].rating, 1232)

    @patch("apps.competition.tournaments.choose_problem", return_value=[PROBLEM])
    @patch("apps.competition.tournaments.accepted_at", return_value=None)
    def test_elimination_timeout_advances_a_winner(self, _accepted, _choose):
        players = [make_user(f"elimtimeout{i}", verified=True) for i in range(4)]
        tournament = tournament_service.create_random_competition(
            created_by=self.admin,
            format=Tournament.Format.ELIMINATION,
            players=players,
            round_minutes=15,
        )
        match = tournament.matches.filter(stage=TournamentMatch.Stage.KNOCKOUT, round=1).first()
        match.ends_at = timezone.now() - timedelta(minutes=1)
        match.save(update_fields=["ends_at"])
        with patch(
            "apps.competition.tournaments.random.SystemRandom.choice",
            side_effect=lambda options: options[0],
        ):
            resolved = tournament_service.resolve_match(match)
        resolved.refresh_from_db()
        self.assertEqual(resolved.status, TournamentMatch.Status.FINISHED)
        self.assertIsNotNone(resolved.winner_id)
        final = tournament.matches.filter(stage=TournamentMatch.Stage.KNOCKOUT, round=2).first()
        self.assertIn(resolved.winner_id, (final.player1_id, final.player2_id))
        registrations = {
            row.user_id: row for row in tournament.registrations.all()
        }
        self.assertEqual(registrations[resolved.winner_id].wins, 1)
        loser_id = resolved.player2_id if resolved.winner_id == resolved.player1_id else resolved.player1_id
        self.assertEqual(registrations[loser_id].losses, 1)

    def test_user_admin_shows_verified_status_and_bans_with_token_revoke(self):
        verified = make_user("verifieduser", verified=True)
        plain = make_user("plainuser")
        RefreshToken.for_user(verified)

        list_response = self.client.get(reverse("admin:accounts_user_changelist"), {"verified": "yes"})
        self.assertEqual(list_response.status_code, 200)
        self.assertContains(list_response, verified.email)
        self.assertNotContains(list_response, plain.email)

        response = self.client.post(
            reverse("admin:accounts_user_changelist"),
            {
                "action": "ban_users",
                "_selected_action": [plain.pk, verified.pk],
                "select_across": "0",
                "index": "0",
            },
        )
        self.assertEqual(response.status_code, 302)
        verified.refresh_from_db()
        plain.refresh_from_db()
        self.assertFalse(verified.is_active)
        self.assertFalse(plain.is_active)
        self.assertTrue(BlacklistedToken.objects.filter(token__user=verified).exists())

        unban = self.client.post(
            reverse("admin:accounts_user_changelist"),
            {
                "action": "unban_users",
                "_selected_action": [verified.pk],
                "select_across": "0",
                "index": "0",
            },
        )
        self.assertEqual(unban.status_code, 302)
        verified.refresh_from_db()
        self.assertTrue(verified.is_active)


class ProblemBankTests(TestCase):
    @patch("apps.competition.judging.fetch_problem_catalog")
    def test_active_problem_bank_is_used_before_codeforces(self, fetch_catalog):
        ProblemBankEntry.objects.create(
            title="Admin custom problem",
            external_id="1900A",
            url="https://codeforces.com/contest/1900/problem/A",
            rating=1500,
            topics=["math"],
        )
        picked = choose_problem(1500)
        self.assertEqual(picked[0]["title"], "Admin custom problem")
        self.assertEqual(picked[0]["external_id"], "1900A")
        fetch_catalog.assert_not_called()

    @patch("apps.competition.judging.fetch_problem_catalog")
    def test_codeforces_is_fallback_when_bank_has_no_match(self, fetch_catalog):
        ProblemBankEntry.objects.create(
            title="Inactive problem", external_id="1800A", rating=1500, is_active=False
        )
        fetch_catalog.return_value = {
            (1000, "A"): {"name": "Codeforces fallback", "rating": 1500, "tags": ["dp"]}
        }
        picked = choose_problem(1500)
        self.assertEqual(picked[0]["title"], "Codeforces fallback")
        self.assertEqual(picked[0]["external_id"], "1000A")
        fetch_catalog.assert_called_once()


class AdminCompetitionActionTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = make_user("competitionadmin", is_staff=True, is_superuser=True)
        self.client.force_login(self.admin)
        self.players = [make_user(f"tourplayer{i}", verified=True) for i in range(4)]
        self.tournament = Tournament.objects.create(
            name="Admin Cup",
            slug="admin-cup",
            status=Tournament.Status.REGISTRATION,
            registration_deadline=timezone.now() + timedelta(days=1),
            starts_at=timezone.now() + timedelta(days=2),
            created_by=self.admin,
        )
        for player in self.players:
            TournamentRegistration.objects.create(tournament=self.tournament, user=player)

    @patch("apps.competition.tournaments.choose_problem", return_value=[PROBLEM])
    def test_start_random_knockout_creates_bracket(self, _choose):
        tournament_service.start_random_knockout(self.tournament)
        self.tournament.refresh_from_db()
        self.assertEqual(self.tournament.status, Tournament.Status.KNOCKOUT)
        matches = list(self.tournament.matches.filter(stage=TournamentMatch.Stage.KNOCKOUT))
        self.assertEqual(len(matches), 3)
        first_round = [match for match in matches if match.round == 1]
        self.assertEqual(len(first_round), 2)
        ids = {match.player1_id for match in first_round} | {match.player2_id for match in first_round}
        self.assertEqual(ids, {player.pk for player in self.players})
        seeds = set(
            self.tournament.registrations.values_list("seed", flat=True)
        )
        self.assertEqual(seeds, {1, 2, 3, 4})

    @patch("apps.competition.tournaments.choose_problem", return_value=[PROBLEM])
    def test_disqualify_removes_player_and_forwards_opponent(self, _choose):
        tournament_service.start_random_knockout(self.tournament)
        semifinal = self.tournament.matches.filter(
            stage=TournamentMatch.Stage.KNOCKOUT, round=1
        ).first()
        removed = semifinal.player1
        opponent = semifinal.player2
        tournament_service.disqualify(self.tournament, removed)

        registration = self.tournament.registrations.get(user=removed)
        self.assertEqual(registration.status, TournamentRegistration.Status.DISQUALIFIED)
        semifinal.refresh_from_db()
        self.assertEqual(semifinal.status, TournamentMatch.Status.FINISHED)
        self.assertEqual(semifinal.winner_id, opponent.pk)
        final = self.tournament.matches.filter(
            stage=TournamentMatch.Stage.KNOCKOUT, round=2
        ).first()
        self.assertIn(opponent.pk, {final.player1_id, final.player2_id})

    @patch("apps.competition.teams.choose_problem", return_value=[PROBLEM] * 4)
    def test_team_competition_admin_action_starts_now(self, _choose):
        from apps.competition.models import TeamMembership

        team_users = [make_user(f"teamowner{i}") for i in range(2)]
        teams = []
        for index, user in enumerate(team_users):
            team = Team.objects.create(
                name=f"Admin Team {index}", slug=f"admin-team-{index}", owner=user
            )
            TeamMembership.objects.create(team=team, user=user, role=TeamMembership.Role.OWNER)
            teams.append(team)
        now = timezone.now()
        competition = TeamCompetition.objects.create(
            name="Admin Team Cup",
            slug="admin-team-cup",
            status=TeamCompetition.Status.REGISTRATION,
            starts_at=now + timedelta(hours=1),
            ends_at=now + timedelta(hours=2),
            registration_deadline=now + timedelta(minutes=30),
            created_by=self.admin,
        )
        for team in teams:
            TeamRegistration.objects.create(competition=competition, team=team)

        response = self.client.post(
            reverse("admin:competition_teamcompetition_changelist"),
            {
                "action": "start_competition_now",
                "_selected_action": [competition.pk],
                "select_across": "0",
                "index": "0",
            },
        )
        self.assertEqual(response.status_code, 302)
        competition.refresh_from_db()
        self.assertEqual(competition.status, TeamCompetition.Status.RUNNING)
        self.assertEqual(len(competition.problem_set), 4)
