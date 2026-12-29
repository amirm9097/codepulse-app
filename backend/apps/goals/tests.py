from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.integrations.models import PlatformAccount
from apps.notifications.models import Notification
from apps.problems.models import Problem

from .models import Goal, GoalProgress

User = get_user_model()


class SolvedTotalGoalTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="auto-goal", email="auto-goal@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        PlatformAccount.objects.create(
            user=self.user,
            platform="codeforces",
            handle="auto-goal",
            status=PlatformAccount.Status.CONNECTED,
            metadata={"profile_solved_total": 70},
        )
        Problem.objects.create(user=self.user, title="Stored A", status=Problem.Status.SOLVED)
        Problem.objects.create(user=self.user, title="Stored B", status=Problem.Status.SOLVED)

    def test_automatic_goal_shows_synced_solved_total(self):
        goal = Goal.objects.create(
            user=self.user, title="Solve 200", target_value=200, track_solved_total=True
        )
        response = self.client.get(f"/api/goals/{goal.id}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["current_value"], 2)
        self.assertEqual(response.data["progress_percent"], 1)

    def test_automatic_goal_reaches_completed_and_keeps_real_total(self):
        goal = Goal.objects.create(
            user=self.user, title="Solve 1", target_value=1, track_solved_total=True
        )
        response = self.client.get(f"/api/goals/{goal.id}/")
        self.assertEqual(response.data["status"], Goal.Status.COMPLETED)
        self.assertEqual(response.data["current_value"], 2)
        goal.refresh_from_db()
        self.assertEqual(goal.current_value, 1)
        self.assertEqual(goal.status, Goal.Status.COMPLETED)

    def test_manual_progress_is_refused_for_automatic_goal(self):
        goal = Goal.objects.create(
            user=self.user, title="Solve 200", target_value=200, track_solved_total=True
        )
        response = self.client.post(f"/api/goals/{goal.id}/progress/", {"increment": 1}, format="json")
        self.assertEqual(response.status_code, 400)
        goal.refresh_from_db()
        self.assertEqual(goal.current_value, 0)


class GoalValidationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="goaluser", email="goal@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_progress_cannot_exceed_target(self):
        response = self.client.post("/api/goals/", {"title": "Practice", "target_value": 5, "current_value": 6}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Goal.objects.filter(user=self.user).exists())

    def test_target_must_be_positive(self):
        response = self.client.post("/api/goals/", {"title": "Practice", "target_value": 0}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_goal_completes_when_target_is_reached(self):
        response = self.client.post("/api/goals/", {"title": "Practice", "target_value": 3, "current_value": 3}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], Goal.Status.COMPLETED)
        self.assertEqual(response.data["progress_percent"], 100)

    def test_completed_goal_returns_to_active_when_progress_is_reduced(self):
        goal = Goal.objects.create(user=self.user, title="Practice", target_value=3, current_value=3)
        response = self.client.patch(f"/api/goals/{goal.id}/", {"current_value": 2}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], Goal.Status.ACTIVE)

    def test_users_only_see_their_own_goals(self):
        another = User.objects.create_user(username="another", email="another@example.com", password="StrongPass123!")
        Goal.objects.create(user=another, title="Private goal")
        response = self.client.get("/api/goals/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

    def test_progress_endpoint_logs_increment_and_completes_goal(self):
        goal = Goal.objects.create(user=self.user, title="Solve 3", target_value=3)
        response = self.client.post(f"/api/goals/{goal.id}/progress/", {"increment": 2, "note": "Session"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["current_value"], 2)
        self.assertEqual(GoalProgress.objects.filter(goal=goal).count(), 1)
        response = self.client.post(f"/api/goals/{goal.id}/progress/", {"increment": 1}, format="json")
        self.assertEqual(response.data["status"], Goal.Status.COMPLETED)
        self.assertTrue(Notification.objects.filter(user=self.user, kind=Notification.Kind.GOAL).exists())

    def test_progress_beyond_target_is_rejected(self):
        goal = Goal.objects.create(user=self.user, title="Solve 3", target_value=3, current_value=2)
        response = self.client.post(f"/api/goals/{goal.id}/progress/", {"increment": 5}, format="json")
        self.assertEqual(response.status_code, 400)
        goal.refresh_from_db()
        self.assertEqual(goal.current_value, 2)

    def test_archive_and_stats(self):
        goal = Goal.objects.create(user=self.user, title="Old goal", target_value=3)
        Goal.objects.create(
            user=self.user, title="Overdue", target_value=3,
            deadline=timezone.localdate() - timedelta(days=2),
        )
        response = self.client.post(f"/api/goals/{goal.id}/archive/")
        self.assertEqual(response.status_code, 200)
        goal.refresh_from_db()
        self.assertEqual(goal.status, Goal.Status.ARCHIVED)
        stats = self.client.get("/api/goals/stats/").data
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["archived"], 1)
        self.assertEqual(stats["overdue"], 1)
