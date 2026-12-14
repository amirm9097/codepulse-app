from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from . import teams as team_service
from .models import Team, TeamMembership

User = get_user_model()


class TeamVisibilityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", email="owner@example.com", password="StrongPass123!")
        self.player = User.objects.create_user(username="player", email="player@example.com", password="StrongPass123!")
        self.client = APIClient()

    def test_code_team_gets_code_and_player_joins(self):
        team = team_service.create_team(self.owner, "Code Team", visibility="code")
        self.assertEqual(team.visibility, Team.Visibility.CODE)
        self.assertTrue(team.join_code)

        joined = team_service.join_by_code(self.player, team.join_code.lower())
        self.assertEqual(joined.pk, team.pk)
        self.assertTrue(TeamMembership.objects.filter(team=team, user=self.player).exists())

    def test_wrong_code_is_rejected(self):
        team_service.create_team(self.owner, "Code Team", visibility="code")
        with self.assertRaises(team_service.TeamError):
            team_service.join_by_code(self.player, "NOPE0000")

    def test_invite_team_cannot_be_joined_directly(self):
        team = team_service.create_team(self.owner, "Invite Team", visibility="invite")
        with self.assertRaises(team_service.TeamError):
            team_service.join_team(self.player, team)

    def test_public_team_can_be_joined(self):
        team = team_service.create_team(self.owner, "Open Team", visibility="public")
        team_service.join_team(self.player, team)
        self.assertTrue(TeamMembership.objects.filter(team=team, user=self.player).exists())

    def test_switching_to_code_creates_a_code(self):
        team = team_service.create_team(self.owner, "Switch Team")
        self.assertFalse(team.join_code)
        team_service.update_team(self.owner, team, visibility="code")
        team.refresh_from_db()
        self.assertEqual(team.visibility, Team.Visibility.CODE)
        self.assertTrue(team.join_code)

    def test_api_join_by_code(self):
        team_service.create_team(self.owner, "Code Team", visibility="code")
        code = Team.objects.get(name="Code Team").join_code
        self.client.force_authenticate(self.player)
        response = self.client.post("/api/teams/join-code/", {"code": code}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["name"], "Code Team")
        self.assertEqual(response.data["join_code"], code)

    def test_non_member_cannot_read_code_team(self):
        team = team_service.create_team(self.owner, "Secret Team", visibility="code")
        self.client.force_authenticate(self.player)
        response = self.client.get(f"/api/teams/{team.slug}/")
        self.assertEqual(response.status_code, 403)
