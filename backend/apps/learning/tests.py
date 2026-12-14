from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.problems.models import Problem

from .models import LearningPath, LearningProgress, LearningTopic
from .services import sync_content

User = get_user_model()


class LearningPathTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="learner", email="learner@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        sync_content()
        self.bs_topic = LearningTopic.objects.get(slug="bs-lower-upper")
        self.bs_lower = LearningTopic.objects.get(slug="search-linear-binary")

    def test_content_is_seeded_with_prerequisites(self):
        self.assertEqual(LearningPath.objects.count(), 14)
        self.assertGreaterEqual(LearningTopic.objects.count(), 45)
        self.assertIn(self.bs_lower, self.bs_topic.prerequisites.all())
        self.assertTrue(self.bs_topic.practice_links)
        self.assertTrue(self.bs_topic.practice_links[0].startswith("https://codeforces.com/problemset"))

    def test_path_list_and_detail(self):
        response = self.client.get("/api/learning/paths/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["paths"]), 14)
        detail = self.client.get("/api/learning/paths/binary-search/")
        self.assertEqual(detail.status_code, 200)
        slugs = [row["slug"] for row in detail.data["topics"]]
        self.assertIn("bs-lower-upper", slugs)

    def test_checkpoint_requires_real_solved_problem(self):
        response = self.client.post("/api/learning/topics/bs-lower-upper/checkpoint/")
        self.assertEqual(response.status_code, 400)
        self.assertIn("Solve at least one problem", response.data["detail"])

    def test_checkpoint_passes_with_evidence_and_raises_mastery(self):
        for index in range(3):
            Problem.objects.create(
                user=self.user,
                title=f"BS {index}",
                platform="codeforces",
                external_id=f"bs-{index}",
                url=f"https://codeforces.com/contest/1/problem/{index}",
                topics=["binary search"],
                rating=1200,
                status=Problem.Status.SOLVED,
            )
        passed = self.client.post("/api/learning/topics/bs-lower-upper/checkpoint/")
        self.assertEqual(passed.status_code, 200)
        self.assertTrue(passed.data["checkpoint_passed"])
        self.assertEqual(passed.data["state"], "proficient")
        progress = LearningProgress.objects.get(user=self.user, topic=self.bs_topic)
        self.assertEqual(progress.practice_solved, 3)

    def test_enrollment_keeps_one_active_path(self):
        first = self.client.post("/api/learning/paths/binary-search/enroll/", {"status": "active"}, format="json")
        self.assertEqual(first.status_code, 200)
        second = self.client.post("/api/learning/paths/graphs/enroll/", {"status": "active"}, format="json")
        self.assertEqual(second.status_code, 200)
        statuses = list(
            self.user.path_enrollments.order_by("path__slug").values_list("path__slug", "status")
        )
        active = [row for row in statuses if row[1] == "active"]
        self.assertEqual(active, [("graphs", "active")])
