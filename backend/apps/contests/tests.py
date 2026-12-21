from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.integrations.codeforces import CodeforcesError

from .models import Contest, RatingHistory

User = get_user_model()


class ContestAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="contest", email="contest@example.com", password="StrongPass123!")
        self.other = User.objects.create_user(username="other", email="other-contest@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_create_contest_computes_rating_change_and_rating_point(self):
        start = timezone.now() - timedelta(days=3)
        response = self.client.post("/api/contests/", {
            "name": "Round 1",
            "platform": "codeforces",
            "start_at": start.isoformat(),
            "end_at": (start + timedelta(hours=2)).isoformat(),
            "rating_before": 1200,
            "rating_after": 1263,
            "rank": 900,
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["rating_change"], 63)
        self.assertEqual(RatingHistory.objects.filter(user=self.user).count(), 1)
        point = RatingHistory.objects.get(user=self.user)
        self.assertEqual(point.rating, 1263)

    def test_end_before_start_is_rejected(self):
        start = timezone.now()
        response = self.client.post("/api/contests/", {
            "name": "Bad",
            "start_at": start.isoformat(),
            "end_at": (start - timedelta(hours=1)).isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_duplicate_external_contest_is_rejected(self):
        start = timezone.now()
        self.client.post("/api/contests/", {
            "name": "Round 2", "platform": "codeforces", "external_id": "20",
            "start_at": start.isoformat(),
        }, format="json")
        response = self.client.post("/api/contests/", {
            "name": "Round 2 copy", "platform": "codeforces", "external_id": "20",
            "start_at": start.isoformat(),
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_upcoming_and_stats_are_scoped(self):
        now = timezone.now()
        Contest.objects.create(user=self.user, name="Past", start_at=now - timedelta(days=2),
                               status=Contest.Status.COMPLETED, rank=100, rating_after=1400)
        Contest.objects.create(user=self.user, name="Future", start_at=now + timedelta(days=2),
                               status=Contest.Status.UPCOMING)
        Contest.objects.create(user=self.other, name="Private", start_at=now + timedelta(days=1),
                               status=Contest.Status.UPCOMING)
        upcoming = self.client.get("/api/contests/upcoming/").data
        self.assertEqual(len(upcoming), 1)
        self.assertEqual(upcoming[0]["name"], "Future")
        stats = self.client.get("/api/contests/stats/").data
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["upcoming"], 1)
        self.assertEqual(stats["best_rank"], 100)

    def test_discover_marks_unsupported_platforms(self):
        response = self.client.get("/api/contests/discover/?platform=leetcode")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["supported"])
        self.assertEqual(response.data["contests"], [])

    @patch("apps.contests.upcoming.fetch_upcoming_contests")
    def test_discover_returns_real_codeforces_contests(self, fetch):
        fetch.return_value = [{
            "name": "Codeforces Round X", "platform": "codeforces", "external_id": "999",
            "url": "https://codeforces.com/contest/999",
            "start_at": (timezone.now() + timedelta(days=1)).replace(microsecond=0).isoformat(),
            "duration_minutes": 120, "kind": "CF",
        }]
        response = self.client.get("/api/contests/discover/?platform=codeforces")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["supported"])
        self.assertEqual(response.data["contests"][0]["external_id"], "999")

    def test_contest_problem_breakdown_tracks_solved_and_unsolved(self):
        contest = Contest.objects.create(
            user=self.user, name="Round 3", start_at=timezone.now(), total_problems=3,
            status=Contest.Status.COMPLETED,
        )
        response = self.client.post(f"/api/contests/{contest.id}/problems/", {"name": "A"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertFalse(response.data[0]["solved"])
        self.client.post(
            f"/api/contests/{contest.id}/problems/",
            {"problem_id": response.data[0]["id"], "solved": True},
            format="json",
        )
        contest.refresh_from_db()
        self.assertEqual(contest.solved_count, 1)
        listed = self.client.get(f"/api/contests/{contest.id}/problems/").data
        self.assertTrue(listed[0]["solved"])
        deleted = self.client.delete(f"/api/contests/{contest.id}/problems/?problem_id={listed[0]['id']}")
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(contest.problems.count(), 0)

    @patch("apps.contests.upcoming.fetch_upcoming_contests")
    def test_discover_reports_upstream_failure_honestly(self, fetch):
        fetch.side_effect = CodeforcesError("Could not reach the Codeforces API.")
        response = self.client.get("/api/contests/discover/")
        self.assertEqual(response.status_code, 502)
        self.assertIn("Could not reach", response.data["detail"])
