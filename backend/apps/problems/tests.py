from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Problem, ProblemAttempt

User = get_user_model()


class ProblemAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="problemuser", email="problem@example.com", password="StrongPass123!")
        self.other = User.objects.create_user(username="otherproblem", email="otherproblem@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_users_only_see_their_own_problems(self):
        Problem.objects.create(user=self.user, title="A problem")
        Problem.objects.create(user=self.other, title="B problem")
        response = self.client.get("/api/problems/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "A problem")

    def test_duplicate_external_problem_is_rejected(self):
        Problem.objects.create(user=self.user, title="First", platform="codeforces", external_id="100A")
        response = self.client.post("/api/problems/", {
            "title": "Duplicate", "platform": "codeforces", "external_id": "100A",
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_topics_must_be_a_list_of_non_empty_strings(self):
        response = self.client.post("/api/problems/", {"title": "Bad topics", "topics": {"dp": True}}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_create_solved_problem_sets_solved_at(self):
        response = self.client.post(
            "/api/problems/", {"title": "Solved", "status": "solved"}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertIsNotNone(response.data["solved_at"])

    def test_status_change_to_solved_sets_and_clears_solved_at(self):
        problem = Problem.objects.create(user=self.user, title="Practice")
        self.client.patch(f"/api/problems/{problem.id}/", {"status": "solved"}, format="json")
        problem.refresh_from_db()
        self.assertIsNotNone(problem.solved_at)
        self.client.patch(f"/api/problems/{problem.id}/", {"status": "unsolved"}, format="json")
        problem.refresh_from_db()
        self.assertIsNone(problem.solved_at)

    def test_search_and_filter_are_scoped(self):
        Problem.objects.create(user=self.user, title="Dijkstra", platform="codeforces", difficulty="hard")
        Problem.objects.create(user=self.user, title="Binary search", platform="leetcode", difficulty="easy")
        response = self.client.get("/api/problems/?search=dijkstra")
        self.assertEqual(response.data["count"], 1)
        response = self.client.get("/api/problems/?platform=leetcode&difficulty=easy")
        self.assertEqual(response.data["count"], 1)

    def test_bulk_bookmark_and_status(self):
        one = Problem.objects.create(user=self.user, title="One")
        two = Problem.objects.create(user=self.user, title="Two")
        response = self.client.post(
            "/api/problems/bulk/",
            {"ids": [one.id, two.id], "operation": "bookmark", "value": True},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Problem.objects.filter(user=self.user, is_bookmarked=True).count(), 2)
        response = self.client.post(
            "/api/problems/bulk/",
            {"ids": [one.id], "operation": "status", "status": "needs_review"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        one.refresh_from_db()
        self.assertEqual(one.status, Problem.Status.NEEDS_REVIEW)

    def test_bulk_does_not_touch_another_users_problem(self):
        foreign = Problem.objects.create(user=self.other, title="Private")
        response = self.client.post(
            "/api/problems/bulk/", {"ids": [foreign.id], "operation": "delete"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["deleted"], 0)
        self.assertTrue(Problem.objects.filter(pk=foreign.pk).exists())

    def test_attempt_marks_problem_attempted_then_solved(self):
        problem = Problem.objects.create(user=self.user, title="Attempts")
        response = self.client.post(
            f"/api/problems/{problem.id}/attempts/",
            {"outcome": "failed", "duration_minutes": 25},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        problem.refresh_from_db()
        self.assertEqual(problem.status, Problem.Status.ATTEMPTED)
        self.client.post(
            f"/api/problems/{problem.id}/attempts/",
            {"outcome": "solved", "duration_minutes": 15},
            format="json",
        )
        problem.refresh_from_db()
        self.assertEqual(problem.status, Problem.Status.SOLVED)
        self.assertEqual(ProblemAttempt.objects.filter(problem=problem).count(), 2)

    def test_cannot_update_another_users_problem(self):
        foreign = Problem.objects.create(user=self.other, title="Private")
        response = self.client.patch(f"/api/problems/{foreign.id}/", {"title": "Hacked"}, format="json")
        self.assertEqual(response.status_code, 404)
