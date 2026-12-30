import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import OfflineAction, Problem

User = get_user_model()


class OfflineSyncTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="offlineuser", email="offline@example.com", password="StrongPass123!")
        self.other = User.objects.create_user(username="offlineother", email="offlineother@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.problem = Problem.objects.create(user=self.user, title="Offline note", personal_notes="old")

    def _updated_at(self):
        response = self.client.get(f"/api/problems/{self.problem.id}/")
        return response.data["updated_at"]

    def _send(self, actions):
        return self.client.post("/api/offline/sync/", {"actions": actions}, format="json")

    def test_applies_note_when_base_version_matches(self):
        action_id = str(uuid.uuid4())
        response = self._send([{
            "id": action_id,
            "type": "problem_notes",
            "payload": {
                "problem_id": self.problem.id,
                "personal_notes": "new offline note",
                "base_updated_at": self._updated_at(),
            },
        }])
        self.assertEqual(response.status_code, 200)
        result = response.data["results"][0]
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["server"]["personal_notes"], "new offline note")
        self.problem.refresh_from_db()
        self.assertEqual(self.problem.personal_notes, "new offline note")

    def test_repeated_action_id_is_not_applied_twice(self):
        action_id = str(uuid.uuid4())
        before = self._updated_at()
        payload = {
            "id": action_id,
            "type": "problem_bookmark",
            "payload": {"problem_id": self.problem.id, "is_bookmarked": True, "base_updated_at": before},
        }
        first = self._send([payload]).data["results"][0]
        self.assertEqual(first["status"], "applied")
        second = self._send([payload]).data["results"][0]
        self.assertEqual(second["status"], "duplicate")
        self.assertEqual(second["server"]["id"], self.problem.id)
        self.assertEqual(OfflineAction.objects.filter(user=self.user, action_id=action_id).count(), 1)

    def test_conflict_keeps_newer_server_data(self):
        stale_base = self._updated_at()
        self.problem.personal_notes = "server newer"
        self.problem.save()
        response = self._send([{
            "id": str(uuid.uuid4()),
            "type": "problem_notes",
            "payload": {"problem_id": self.problem.id, "personal_notes": "stale offline", "base_updated_at": stale_base},
        }])
        result = response.data["results"][0]
        self.assertEqual(result["status"], "conflict")
        self.assertEqual(result["server"]["personal_notes"], "server newer")
        self.problem.refresh_from_db()
        self.assertEqual(self.problem.personal_notes, "server newer")

    def test_missing_base_or_bad_type_is_invalid(self):
        response = self._send([
            {"id": str(uuid.uuid4()), "type": "problem_notes", "payload": {"problem_id": self.problem.id, "personal_notes": "x"}},
            {"id": str(uuid.uuid4()), "type": "problem_bookmark", "payload": {"problem_id": self.problem.id, "is_bookmarked": "yes", "base_updated_at": self._updated_at()}},
            {"id": "not-a-uuid", "type": "problem_notes", "payload": {}},
            {"id": str(uuid.uuid4()), "type": "drop_table", "payload": {}},
        ])
        self.assertEqual([item["status"] for item in response.data["results"]], ["invalid", "invalid", "invalid", "invalid"])

    def test_cannot_sync_another_users_problem(self):
        base = self._updated_at()
        self.client.force_authenticate(self.other)
        response = self._send([{
            "id": str(uuid.uuid4()),
            "type": "problem_notes",
            "payload": {"problem_id": self.problem.id, "personal_notes": "hack", "base_updated_at": base},
        }])
        self.assertEqual(response.data["results"][0]["status"], "not_found")
        self.problem.refresh_from_db()
        self.assertEqual(self.problem.personal_notes, "old")

    def test_requires_authentication(self):
        self.client.force_authenticate(None)
        response = self._send([{"id": str(uuid.uuid4()), "type": "problem_notes", "payload": {}}])
        self.assertEqual(response.status_code, 401)

    def test_rejects_too_many_actions(self):
        response = self._send([{"id": str(uuid.uuid4()), "type": "problem_notes", "payload": {}}] * 101)
        self.assertEqual(response.status_code, 400)

    def test_marks_problem_solved_offline(self):
        response = self._send([{
            "id": str(uuid.uuid4()),
            "type": "problem_status",
            "payload": {"problem_id": self.problem.id, "status": "solved", "base_updated_at": self._updated_at()},
        }])
        result = response.data["results"][0]
        self.assertEqual(result["status"], "applied")
        self.assertEqual(result["server"]["status"], "solved")
        self.problem.refresh_from_db()
        self.assertEqual(self.problem.status, Problem.Status.SOLVED)
        self.assertIsNotNone(self.problem.solved_at)

    def test_status_action_rejects_unknown_status(self):
        response = self._send([{
            "id": str(uuid.uuid4()),
            "type": "problem_status",
            "payload": {"problem_id": self.problem.id, "status": "done", "base_updated_at": self._updated_at()},
        }])
        self.assertEqual(response.data["results"][0]["status"], "invalid")

    def test_completes_review_offline(self):
        from apps.reviews.models import Review

        review = Review.objects.create(user=self.user, problem=self.problem)
        action = {
            "id": str(uuid.uuid4()),
            "type": "review_complete",
            "payload": {"review_id": review.id, "rating": "good"},
        }
        result = self._send([action]).data["results"][0]
        self.assertEqual(result["status"], "applied")
        review.refresh_from_db()
        self.assertEqual(review.last_rating, "good")
        self.assertEqual(review.repetitions, 1)
        self.assertEqual(self._send([action]).data["results"][0]["status"], "duplicate")

    def test_completes_review_rejects_bad_rating(self):
        from apps.reviews.models import Review

        review = Review.objects.create(user=self.user, problem=self.problem)
        response = self._send([{
            "id": str(uuid.uuid4()),
            "type": "review_complete",
            "payload": {"review_id": review.id, "rating": "perfect"},
        }])
        self.assertEqual(response.data["results"][0]["status"], "invalid")

    def test_logs_goal_progress_offline(self):
        from apps.goals.models import Goal

        goal = Goal.objects.create(user=self.user, title="Solve 10", target_value=10)
        goal_base = self.client.get(f"/api/goals/{goal.id}/").data["updated_at"]
        response = self._send([{
            "id": str(uuid.uuid4()),
            "type": "goal_progress",
            "payload": {"goal_id": goal.id, "increment": 2, "note": "offline", "base_updated_at": goal_base},
        }])
        result = response.data["results"][0]
        self.assertEqual(result["status"], "applied")
        goal.refresh_from_db()
        self.assertEqual(goal.current_value, 2)

    def test_goal_progress_detects_conflict_and_overshoot(self):
        from apps.goals.models import Goal

        goal = Goal.objects.create(user=self.user, title="Solve 2", target_value=2)
        stale = self.client.get(f"/api/goals/{goal.id}/").data["updated_at"]
        goal.current_value = 1
        goal.save()
        conflict = self._send([{
            "id": str(uuid.uuid4()),
            "type": "goal_progress",
            "payload": {"goal_id": goal.id, "increment": 1, "base_updated_at": stale},
        }]).data["results"][0]
        self.assertEqual(conflict["status"], "conflict")
        fresh = self.client.get(f"/api/goals/{goal.id}/").data["updated_at"]
        overshoot = self._send([{
            "id": str(uuid.uuid4()),
            "type": "goal_progress",
            "payload": {"goal_id": goal.id, "increment": 5, "base_updated_at": fresh},
        }]).data["results"][0]
        self.assertEqual(overshoot["status"], "invalid")
        goal.refresh_from_db()
        self.assertEqual(goal.current_value, 1)
