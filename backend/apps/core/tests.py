from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.contests.models import Contest, RatingHistory
from apps.goals.models import Goal
from apps.integrations.models import PlatformAccount
from apps.problems.models import Problem
from apps.reviews.models import Review

from .services.analytics import current_streak

User = get_user_model()


class OverviewAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="overview", email="overview@example.com", password="StrongPass123!")
        self.other = User.objects.create_user(username="otheroverview", email="otheroverview@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_overview_counts_only_current_users_records(self):
        solved = Problem.objects.create(user=self.user, title="Solved", status=Problem.Status.SOLVED)
        Problem.objects.create(user=self.user, title="Attempted", status=Problem.Status.ATTEMPTED)
        Problem.objects.create(user=self.other, title="Private")
        Goal.objects.create(user=self.user, title="Active goal", target_value=5)
        Goal.objects.create(user=self.other, title="Private goal", target_value=1)
        Review.objects.create(user=self.user, problem=solved)
        Review.objects.create(user=self.other, problem=Problem.objects.get(user=self.other))

        response = self.client.get("/api/overview/")
        self.assertEqual(response.status_code, 200)
        stats = response.data["stats"]
        self.assertEqual(stats["tracked"], 2)
        self.assertEqual(stats["solved"], 1)
        self.assertEqual(stats["active_goals"], 1)
        self.assertEqual(stats["reviews_due"], 1)
        self.assertEqual(len(response.data["heatmap"]), 371)
        self.assertTrue(response.data["has_data"])

    def test_overview_uses_synced_solved_problems_not_profile_counter(self):
        PlatformAccount.objects.create(
            user=self.user,
            platform="codeforces",
            handle="A_MSR",
            status=PlatformAccount.Status.CONNECTED,
            metadata={"profile_solved_total": 70},
        )
        Problem.objects.create(user=self.user, title="Synced A", status=Problem.Status.SOLVED)
        Problem.objects.create(user=self.user, title="Synced B", status=Problem.Status.SOLVED)
        Problem.objects.create(user=self.user, title="Open", status=Problem.Status.UNSOLVED)

        response = self.client.get("/api/overview/")
        self.assertEqual(response.status_code, 200)
        stats = response.data["stats"]
        self.assertEqual(stats["solved"], 2)
        self.assertIsNone(stats["profile_solved"])
        self.assertEqual(stats["solved_this_week"], 2)
        self.assertEqual(sum(day["count"] for day in response.data["heatmap"]), 2)

        profile = self.client.get("/api/auth/profile/")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.data["stats"]["solved"], 2)
        self.assertIsNone(profile.data["stats"]["profile_solved"])

    def test_manual_profile_total_replaces_headline_only(self):
        PlatformAccount.objects.create(
            user=self.user,
            platform="codeforces",
            handle="A_MSR",
            status=PlatformAccount.Status.CONNECTED,
            metadata={"manual_solved_total": 535},
        )
        Problem.objects.create(user=self.user, title="Synced A", status=Problem.Status.SOLVED)

        response = self.client.get("/api/overview/")
        self.assertEqual(response.status_code, 200)
        stats = response.data["stats"]
        self.assertEqual(stats["solved"], 1)
        self.assertEqual(stats["profile_solved"], 535)
        self.assertEqual(sum(day["count"] for day in response.data["heatmap"]), 1)

        profile = self.client.get("/api/auth/profile/")
        self.assertEqual(profile.data["stats"]["profile_solved"], 535)
        self.assertEqual(profile.data["stats"]["solved"], 1)

    def test_overview_requires_authentication(self):
        response = APIClient().get("/api/overview/")
        self.assertEqual(response.status_code, 401)

    def test_overview_reports_empty_state_for_new_user(self):
        response = self.client.get("/api/overview/")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["has_data"])
        self.assertIsNone(response.data["stats"]["current_rating"])
        self.assertEqual(response.data["recommendations"], [])

    def test_streak_counts_consecutive_days(self):
        today = timezone.localdate()
        self.assertEqual(current_streak([today, today - timedelta(days=1), today - timedelta(days=2)]), 3)
        self.assertEqual(current_streak([today - timedelta(days=5)]), 0)
        self.assertEqual(current_streak([]), 0)


class AnalyticsAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="analytics", email="analytics@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        now = timezone.now()
        Problem.objects.create(
            user=self.user, title="Easy DP", difficulty="easy", status=Problem.Status.SOLVED,
            topics=["dynamic programming"], solving_time_minutes=20, solved_at=now - timedelta(days=1),
        )
        Problem.objects.create(
            user=self.user, title="Hard DP", difficulty="hard", status=Problem.Status.ATTEMPTED,
            topics=["dynamic programming"], solving_time_minutes=90,
        )
        Problem.objects.create(
            user=self.user, title="Graph", difficulty="medium", status=Problem.Status.SOLVED,
            topics=["graphs"], solving_time_minutes=40, solved_at=now - timedelta(days=3),
        )
        RatingHistory.objects.create(
            user=self.user, platform="codeforces", rating=1300, recorded_at=now - timedelta(days=10)
        )
        RatingHistory.objects.create(
            user=self.user, platform="codeforces", rating=1385, recorded_at=now - timedelta(days=2)
        )
        Contest.objects.create(
            user=self.user, name="Round A", start_at=now - timedelta(days=2),
            status=Contest.Status.COMPLETED, rank=800, rating_before=1300, rating_after=1385,
        )

    def test_analytics_computes_real_aggregates(self):
        response = self.client.get("/api/analytics/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["totals"]["tracked"], 3)
        self.assertEqual(response.data["totals"]["solved"], 2)
        self.assertEqual(response.data["acceptance_rate"], 67)
        self.assertEqual(response.data["solving_time"]["average"], 50)
        self.assertEqual(response.data["solving_time"]["median"], 40)
        self.assertEqual(response.data["rating"]["current"], 1385)
        self.assertEqual(response.data["rating"]["best"], 1385)
        difficulty = {row["difficulty"]: row for row in response.data["difficulty"]}
        self.assertEqual(difficulty["hard"]["rate"], 0)
        self.assertEqual(difficulty["easy"]["rate"], 100)
        topics = {row["topic"]: row for row in response.data["topics"]}
        self.assertEqual(topics["dynamic programming"]["total"], 2)
        self.assertEqual(topics["dynamic programming"]["solved"], 1)
        kinds = [insight["kind"] for insight in response.data["insights"]]
        self.assertIn("average_time", kinds)

    def test_analytics_requires_auth(self):
        self.assertEqual(APIClient().get("/api/analytics/").status_code, 401)

    def test_solved_problems_are_grouped_by_official_rating(self):
        Problem.objects.filter(title="Easy DP").update(rating=1200)
        Problem.objects.filter(title="Graph").update(rating=1200)
        Problem.objects.filter(title="Hard DP").update(rating=1400, status=Problem.Status.ATTEMPTED)
        response = self.client.get("/api/analytics/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["solved_by_rating"], [{"rating": 1200, "count": 2}])
        self.assertEqual(response.data["unrated_solved"], 0)

        overview = self.client.get("/api/overview/")
        self.assertEqual(overview.data["solved_by_rating"], [{"rating": 1200, "count": 2}])
        self.assertEqual(overview.data["unrated_solved"], 0)

    def test_search_groups_results_and_ignores_short_queries(self):
        response = self.client.get("/api/search/?q=d")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["problems"], [])
        response = self.client.get("/api/search/?q=DP")
        self.assertEqual(len(response.data["problems"]), 2)
        Goal.objects.create(user=self.user, title="DP mastery", target_value=5)
        response = self.client.get("/api/search/?q=DP")
        self.assertEqual(len(response.data["goals"]), 1)

    def test_health_endpoint_is_public(self):
        response = APIClient().get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["database"], "ok")

    def test_ping_endpoint_is_public(self):
        response = APIClient().get("/api/ping/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "ok")
