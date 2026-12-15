from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.competition.models import Team, TeamCompetition, TeamMembership, TeamRegistration, Tournament
from apps.groups.models import Group, GroupMember
from apps.integrations.models import PlatformAccount, VerificationChallenge

User = get_user_model()


class GroupOwnershipTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="gowner", email="gowner@example.com", password="StrongPass123!")
        self.member = User.objects.create_user(username="gmember", email="gmember@example.com", password="StrongPass123!")
        self.group = Group.objects.create(name="Safe Group", owner=self.owner)
        GroupMember.objects.create(group=self.group, user=self.owner)
        GroupMember.objects.create(group=self.group, user=self.member)

    def test_member_cannot_rename_group(self):
        client = APIClient()
        client.force_authenticate(self.member)
        response = client.patch(f"/api/groups/{self.group.id}/", {"name": "Hijacked"}, format="json")
        self.assertEqual(response.status_code, 403)
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "Safe Group")

    def test_owner_can_rename_group(self):
        client = APIClient()
        client.force_authenticate(self.owner)
        response = client.patch(f"/api/groups/{self.group.id}/", {"name": "New Name"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.group.refresh_from_db()
        self.assertEqual(self.group.name, "New Name")


class VerifiedHandleChangeTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="verified1", email="verified1@example.com", password="StrongPass123!")
        self.account = PlatformAccount.objects.create(
            user=self.user,
            platform="codeforces",
            handle="verified_old",
            status="connected",
            metadata={"verified_at": timezone.now().isoformat(), "verified_handle": "verified_old"},
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_verified_handle_cannot_be_changed(self):
        response = self.client.patch(
            f"/api/integrations/{self.account.id}/", {"handle": "someone_else"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.account.refresh_from_db()
        self.assertEqual(self.account.handle, "verified_old")
        self.assertTrue(self.account.is_verified)

    def test_platform_cannot_be_changed(self):
        response = self.client.patch(
            f"/api/integrations/{self.account.id}/", {"platform": "leetcode"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.account.refresh_from_db()
        self.assertEqual(self.account.platform, "codeforces")

    def test_unverified_handle_can_still_be_edited(self):
        other = PlatformAccount.objects.create(
            user=self.user, platform="leetcode", handle="old_handle", status="connected"
        )
        response = self.client.patch(
            f"/api/integrations/{other.id}/", {"handle": "new_handle"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        other.refresh_from_db()
        self.assertEqual(other.handle, "new_handle")


class TeamCompetitionAccessTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="tcowner", email="tcowner@example.com", password="StrongPass123!")
        self.player = User.objects.create_user(username="tcplayer", email="tcplayer@example.com", password="StrongPass123!")
        self.outsider = User.objects.create_user(username="tcoutsider", email="tcoutsider@example.com", password="StrongPass123!")
        now = timezone.now()
        self.competition = TeamCompetition.objects.create(
            name="Access Cup",
            slug="access-cup-test",
            mode="scheduled",
            status="registration",
            max_teams=4,
            starts_at=now + timedelta(minutes=10),
            ends_at=now + timedelta(hours=2),
            registration_deadline=now + timedelta(minutes=5),
            problem_set=[{"external_id": "1A", "rating": 800, "title": "Hidden"}],
            created_by=self.owner,
        )
        self.team = Team.objects.create(name="Players", slug="tc-players", owner=self.owner)
        TeamMembership.objects.create(team=self.team, user=self.owner, role="owner")
        TeamMembership.objects.create(team=self.team, user=self.player, role="member")
        TeamRegistration.objects.create(competition=self.competition, team=self.team)

    def test_problem_set_is_hidden_before_start(self):
        client = APIClient()
        client.force_authenticate(self.outsider)
        response = client.get(f"/api/team-competitions/{self.competition.slug}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["competition"]["problem_set"], [])

    def test_staff_sees_problem_set_before_start(self):
        staff = User.objects.create_user(
            username="tcstaff", email="tcstaff@example.com", password="StrongPass123!", is_staff=True
        )
        client = APIClient()
        client.force_authenticate(staff)
        response = client.get(f"/api/team-competitions/{self.competition.slug}/")
        self.assertEqual(len(response.data["competition"]["problem_set"]), 1)

    @patch("apps.competition.teams.verify_submissions", return_value=0)
    def test_outsider_cannot_trigger_verification(self, verify):
        self.competition.status = "running"
        self.competition.save(update_fields=["status"])
        client = APIClient()
        client.force_authenticate(self.outsider)
        response = client.post(f"/api/team-competitions/{self.competition.slug}/verify/")
        self.assertEqual(response.status_code, 403)
        verify.assert_not_called()

    @patch("apps.competition.teams.verify_submissions", return_value=0)
    def test_registered_member_can_trigger_verification(self, verify):
        self.competition.status = "running"
        self.competition.save(update_fields=["status"])
        client = APIClient()
        client.force_authenticate(self.player)
        response = client.post(f"/api/team-competitions/{self.competition.slug}/verify/")
        self.assertEqual(response.status_code, 200)
        verify.assert_called_once()


class DraftTournamentTests(TestCase):
    def setUp(self):
        self.outsider = User.objects.create_user(username="doutside", email="doutside@example.com", password="StrongPass123!")
        now = timezone.now()
        self.tournament = Tournament.objects.create(
            name="Draft Cup",
            slug="draft-cup-test",
            status="draft",
            registration_deadline=now,
            starts_at=now + timedelta(hours=1),
        )

    def test_draft_tournament_hidden_from_non_staff(self):
        client = APIClient()
        client.force_authenticate(self.outsider)
        self.assertEqual(client.get(f"/api/tournaments/{self.tournament.slug}/").status_code, 404)

    def test_staff_can_view_draft_tournament(self):
        staff = User.objects.create_user(
            username="dstaff", email="dstaff@example.com", password="StrongPass123!", is_staff=True
        )
        client = APIClient()
        client.force_authenticate(staff)
        self.assertEqual(client.get(f"/api/tournaments/{self.tournament.slug}/").status_code, 200)


class DocsAccessTests(TestCase):
    def test_api_docs_require_staff(self):
        anon = APIClient()
        self.assertIn(anon.get("/api/docs/").status_code, (401, 403))
        self.assertIn(anon.get("/api/schema/").status_code, (401, 403))

    def test_staff_can_read_schema(self):
        staff = User.objects.create_user(
            username="docstaff", email="docstaff@example.com", password="StrongPass123!", is_staff=True
        )
        client = APIClient()
        client.force_authenticate(staff)
        self.assertEqual(client.get("/api/schema/").status_code, 200)


class VerificationFreshnessTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="fresh", email="fresh@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    @patch("apps.integrations.verification.fetch_user_info")
    def test_confirm_reads_fresh_profile(self, fetch):
        started = self.client.post(
            "/api/integrations/verification/start/", {"handle": "fresh_handle"}, format="json"
        )
        code = started.data["code"]
        fetch.return_value = {"handle": "fresh_handle", "firstName": code}
        response = self.client.post(
            "/api/integrations/verification/confirm/",
            {"challenge_id": started.data["challenge"]["id"]},
            format="json",
        )
        self.assertEqual(response.data["status"], "verified")
        fetch.assert_called_once_with("fresh_handle", cache_seconds=0)
        self.assertEqual(VerificationChallenge.objects.get(pk=started.data["challenge"]["id"]).state, "verified")
