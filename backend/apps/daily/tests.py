from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.integrations.models import PlatformAccount
from apps.problems.models import Problem

from .models import DailyStage, RecommendationFeedback

User = get_user_model()


@patch("apps.integrations.codeforces.fetch_problem_catalog", return_value={})
class DailyTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="daily", email="daily@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.account = PlatformAccount.objects.create(
            user=self.user, platform="codeforces", handle="daily_user"
        )
        verifier = patch("apps.daily.verification.accepted_at", return_value=timezone.now())
        verifier.start()
        self.addCleanup(verifier.stop)
        for index, rating in enumerate((1200, 1250, 1300, 1500, 1600, 1700), start=1):
            Problem.objects.create(
                user=self.user,
                title=f"Problem {index}",
                platform="codeforces",
                external_id=str(index),
                url=f"https://codeforces.com/contest/1/problem/{chr(64 + index)}",
                rating=rating,
                difficulty="medium",
                topics=["dp", "greedy", "graphs"][index % 3:index % 3 + 1],
                status=Problem.Status.UNSOLVED,
            )
        Problem.objects.create(
            user=self.user, title="Solved", platform="codeforces", external_id="99",
            url="https://codeforces.com/contest/1/problem/Z", rating=1300,
            status=Problem.Status.SOLVED, topics=["dp"],
        )

    def test_three_stages_are_generated_and_stable(self, _catalog):
        response = self.client.get("/api/daily/")
        self.assertEqual(response.status_code, 200)
        stages = {row["stage"] for row in response.data["stages"]}
        self.assertEqual(stages, {"workout", "challenger", "bonus"})
        first_ids = sorted(row["id"] for row in response.data["stages"])
        again = self.client.get("/api/daily/")
        self.assertEqual(sorted(row["id"] for row in again.data["stages"]), first_ids)
        self.assertEqual(DailyStage.objects.filter(user=self.user).count(), 3)

    def test_solved_problems_are_not_recommended(self, _catalog):
        response = self.client.get("/api/daily/")
        titles = {row["title"] for row in response.data["stages"]}
        self.assertNotIn("Solved", titles)
        for row in response.data["stages"]:
            self.assertTrue(row["reason_text"])

    def test_completion_is_idempotent_and_updates_problem(self, _catalog):
        response = self.client.get("/api/daily/")
        stage = response.data["stages"][0]
        first = self.client.post(f"/api/daily/{stage['id']}/complete/")
        self.assertEqual(first.status_code, 200)
        self.assertFalse(first.data["already_completed"])
        self.assertEqual(first.data["points_awarded"], 5)
        second = self.client.post(f"/api/daily/{stage['id']}/complete/")
        self.assertTrue(second.data["already_completed"])
        self.assertEqual(second.data["points_awarded"], 0)
        problem = Problem.objects.get(pk=stage["problem_id"])
        self.assertEqual(problem.status, Problem.Status.SOLVED)
        self.assertEqual(self.client.get("/api/daily/").data["progress"]["required_completed"], 1)

    def test_completion_requires_an_accepted_submission(self, _catalog):
        stage = self.client.get("/api/daily/").data["stages"][0]
        with patch("apps.daily.verification.accepted_at", return_value=None):
            response = self.client.post(f"/api/daily/{stage['id']}/complete/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("No accepted Codeforces submission", response.data["detail"])
        stage_row = DailyStage.objects.get(pk=stage["id"])
        self.assertEqual(stage_row.status, DailyStage.Status.PENDING)

    def test_completion_without_a_codeforces_account_is_rejected(self, _catalog):
        stage = self.client.get("/api/daily/").data["stages"][0]
        PlatformAccount.objects.filter(user=self.user).delete()
        response = self.client.post(f"/api/daily/{stage['id']}/complete/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Connect your Codeforces account", response.data["detail"])

    def test_practice_rating_uses_solved_ratings(self, _catalog):
        # The only solved problem has rating 1300 and the account has no rating.
        response = self.client.get("/api/daily/")
        self.assertEqual(response.data["rating"], 1300)
        self.assertEqual(response.data["rating_source"], "solved")

    def test_practice_rating_blends_account_and_solved_ratings(self, _catalog):
        self.account.metadata = {"rating": 1500}
        self.account.save(update_fields=["metadata"])
        response = self.client.get("/api/daily/")
        self.assertEqual(response.data["rating"], 1420)
        self.assertEqual(response.data["rating_source"], "blend")

    def test_skip_records_feedback_and_excludes_the_problem(self, _catalog):
        response = self.client.get("/api/daily/")
        stage = response.data["stages"][0]
        skip = self.client.post(f"/api/daily/{stage['id']}/skip/", {"note": "too hard"}, format="json")
        self.assertEqual(skip.status_code, 200)
        self.assertEqual(skip.data["stage"]["status"], "skipped")
        feedback = RecommendationFeedback.objects.get(stage_id=stage["id"])
        self.assertEqual(feedback.verdict, "unsuitable")
        self.assertEqual(feedback.note, "too hard")

    def test_external_catalog_problem_creates_a_tracked_problem_on_complete(self, catalog):
        Problem.objects.all().delete()
        catalog.return_value = {
            (10, "A"): {"name": "Catalog A", "rating": 1200, "tags": ["dp"]},
        }
        response = self.client.get("/api/daily/")
        stage = next(row for row in response.data["stages"] if row["problem_id"] is None)
        complete = self.client.post(f"/api/daily/{stage['id']}/complete/")
        self.assertEqual(complete.status_code, 200)
        self.assertTrue(Problem.objects.filter(user=self.user, external_id="10A").exists())


class DailyBoundaryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="empty", email="empty@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    @patch("apps.integrations.codeforces.fetch_problem_catalog", return_value={})
    def test_no_candidates_is_reported_honestly(self, _catalog):
        response = self.client.get("/api/daily/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["stages"]), 3)
        for row in response.data["stages"]:
            self.assertEqual(row["title"], "No suitable problem available")
            self.assertEqual(row["reason"], "insufficient_data")
        complete = self.client.post(f"/api/daily/{response.data['stages'][0]['id']}/complete/")
        self.assertEqual(complete.status_code, 400)

    @patch("apps.integrations.codeforces.fetch_problem_catalog", return_value={})
    def test_only_the_days_stages_exist(self, _catalog):
        self.client.get("/api/daily/")
        self.assertEqual(DailyStage.objects.filter(date=timezone.localdate()).count(), 3)
