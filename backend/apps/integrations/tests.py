from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.contests.models import Contest, RatingHistory
from apps.notifications.models import Notification
from apps.problems.models import Problem

from .codeforces import (
    CodeforcesError,
    difficulty_for_rating,
    map_submissions,
    parse_profile_solved_total,
)
from .models import PlatformAccount, SyncRecord

User = get_user_model()


class CodeforcesMappingTests(TestCase):
    def test_map_keeps_only_accepted_and_deduplicates(self):
        submissions = [
            {"verdict": "OK", "creationTimeSeconds": 100, "problem": {"contestId": 1, "index": "A", "name": "A", "tags": ["math"], "rating": 800}},
            {"verdict": "WRONG_ANSWER", "creationTimeSeconds": 200, "problem": {"contestId": 1, "index": "A", "name": "A", "tags": ["math"]}},
            {"verdict": "OK", "creationTimeSeconds": 300, "problem": {"contestId": 2, "index": "B", "name": "B", "tags": ["dp"], "rating": 1500}},
        ]
        mapped = map_submissions(submissions)
        self.assertEqual(len(mapped), 2)
        self.assertEqual(mapped[0]["external_id"], "1A")
        self.assertEqual(mapped[1]["difficulty"], "medium")

    def test_map_keeps_earliest_acceptance_and_uses_catalog_metadata(self):
        submissions = [
            {"verdict": "OK", "creationTimeSeconds": 300, "problem": {"contestId": 5, "index": "C", "name": "Old name"}},
            {"verdict": "OK", "creationTimeSeconds": 100, "problem": {"contestId": 5, "index": "C", "name": "Old name"}},
        ]
        catalog = {(5, "C"): {"name": "Official name", "rating": 1700, "tags": ["graphs"]}}
        mapped = map_submissions(submissions, catalog)
        self.assertEqual(len(mapped), 1)
        self.assertEqual(mapped[0]["title"], "Official name")
        self.assertEqual(mapped[0]["rating"], 1700)
        self.assertEqual(mapped[0]["difficulty"], "medium")
        self.assertEqual(mapped[0]["topics"], ["graphs"])
        self.assertEqual(mapped[0]["solved_at"].timestamp(), 100)

    def test_parse_profile_solved_total(self):
        html = """
        <div class="_UserActivityFrame_counter">
          <div class="_UserActivityFrame_counterValue">70 problems</div>
          <div class="_UserActivityFrame_counterDescription">
            solved for all time
          </div>
        </div>
        """
        self.assertEqual(parse_profile_solved_total(html), 70)
        self.assertIsNone(parse_profile_solved_total("<html>blocked</html>"))

    def test_map_keeps_problems_without_contest_id(self):
        submissions = [
            {"verdict": "OK", "creationTimeSeconds": 200, "problem": {"problemsetName": "acmsguru", "index": "109", "name": "Magic of David Copperfield II", "tags": ["*special"]}},
            {"verdict": "WRONG_ANSWER", "creationTimeSeconds": 150, "problem": {"problemsetName": "acmsguru", "index": "109", "name": "Magic of David Copperfield II"}},
            {"verdict": "OK", "creationTimeSeconds": 100, "problem": {"contestId": 4, "index": "A", "name": "Watermelon", "rating": 800}},
        ]
        mapped = map_submissions(submissions)
        self.assertEqual([item["external_id"] for item in mapped], ["4A", "acmsguru-109"])
        special = mapped[1]
        self.assertEqual(special["url"], "https://codeforces.com/problemsets/acmsguru/problem/99999/109")
        self.assertEqual(special["difficulty"], "unknown")
        self.assertIsNone(special["rating"])
        self.assertIsNone(special["contest_id"])
        self.assertEqual(special["solved_at"].timestamp(), 200)

    def test_difficulty_thresholds(self):
        self.assertEqual(difficulty_for_rating(800), "easy")
        self.assertEqual(difficulty_for_rating(1500), "medium")
        self.assertEqual(difficulty_for_rating(2100), "hard")
        self.assertEqual(difficulty_for_rating(None), "unknown")


class IntegrationAPITests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="sync", email="sync@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.account = PlatformAccount.objects.create(
            user=self.user, platform="codeforces", handle="tourist"
        )

    def test_catalog_lists_all_platforms_and_capabilities(self):
        response = self.client.get("/api/integrations/catalog/")
        self.assertEqual(response.status_code, 200)
        platforms = {item["platform"]: item for item in response.data}
        self.assertEqual(len(platforms), 5)
        self.assertTrue(platforms["codeforces"]["official_api"])
        self.assertFalse(platforms["leetcode"]["official_api"])
        self.assertTrue(platforms["codeforces"]["connected"])

    def test_duplicate_platform_connection_is_rejected(self):
        response = self.client.post("/api/integrations/", {"platform": "codeforces", "handle": "other"}, format="json")
        self.assertEqual(response.status_code, 400)

    @patch("apps.integrations.services.fetch_profile_solved_total")
    @patch("apps.integrations.services.fetch_contest_catalog")
    @patch("apps.integrations.services.fetch_problem_catalog")
    @patch("apps.integrations.services.fetch_user_ratings")
    @patch("apps.integrations.services.fetch_user_status")
    @patch("apps.integrations.services.fetch_user_info")
    def test_sync_imports_problems_ratings_and_contests(self, info, status, ratings, catalog, contests, profile):
        info.return_value = {"rating": 1500, "maxRating": 1600, "rank": "specialist", "maxRank": "expert"}
        profile.return_value = 99
        status.return_value = [{
            "verdict": "OK", "creationTimeSeconds": 1_700_000_000,
            "problem": {"contestId": 10, "index": "A", "name": "Problem A", "tags": ["math"], "rating": 1200},
        }]
        catalog.return_value = {(10, "A"): {
            "contestId": 10, "index": "A", "name": "Problem A", "tags": ["math", "greedy"], "rating": 1200,
        }}
        ratings.return_value = [{
            "contestId": 10, "contestName": "Round 10", "ratingUpdateTimeSeconds": 1_700_000_000,
            "newRating": 1500, "oldRating": 1450, "rank": 500,
        }]
        contests.return_value = {10: {
            "id": 10, "name": "Round 10", "startTimeSeconds": 1_699_990_000, "durationSeconds": 7200,
        }}
        response = self.client.post(f"/api/integrations/{self.account.id}/sync/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["record"]["problems_created"], 1)
        self.assertEqual(response.data["record"]["contests_synced"], 1)
        problem = Problem.objects.get(user=self.user, platform="codeforces")
        self.assertEqual(problem.rating, 1200)
        self.assertEqual(problem.topics, ["math", "greedy"])
        self.assertEqual(RatingHistory.objects.filter(user=self.user).count(), 1)
        self.assertEqual(Contest.objects.filter(user=self.user, external_id="10").count(), 1)
        self.assertEqual(Contest.objects.get(external_id="10").solved_count, 1)
        self.assertEqual(Contest.objects.get(external_id="10").problems.filter(solved=True).count(), 1)
        self.account.refresh_from_db()
        self.assertEqual(self.account.status, PlatformAccount.Status.CONNECTED)
        self.assertEqual(self.account.metadata["rating"], 1500)
        self.assertEqual(self.account.metadata["profile_solved_total"], 99)
        self.assertFalse(Notification.objects.filter(user=self.user, kind=Notification.Kind.SYNC).exists())

        response = self.client.post(f"/api/integrations/{self.account.id}/sync/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["record"]["problems_created"], 0)
        self.assertEqual(response.data["record"]["problems_updated"], 1)
        self.assertEqual(Problem.objects.filter(user=self.user).count(), 1)

    @patch("apps.integrations.services.fetch_profile_solved_total", return_value=2)
    @patch("apps.integrations.services.fetch_contest_catalog", return_value={})
    @patch("apps.integrations.services.fetch_problem_catalog", return_value={})
    @patch("apps.integrations.services.fetch_user_ratings", return_value=[])
    @patch("apps.integrations.services.fetch_user_status")
    @patch("apps.integrations.services.fetch_user_info", return_value={})
    def test_sync_counts_problems_without_contest_id(self, info, status, ratings, catalog, contests, profile):
        status.return_value = [
            {"verdict": "OK", "creationTimeSeconds": 1_700_000_000, "problem": {"contestId": 10, "index": "A", "name": "Problem A", "tags": ["math"], "rating": 1200}},
            {"verdict": "OK", "creationTimeSeconds": 1_700_000_100, "problem": {"problemsetName": "acmsguru", "index": "109", "name": "Magic of David Copperfield II", "tags": ["*special"]}},
        ]
        response = self.client.post(f"/api/integrations/{self.account.id}/sync/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["record"]["problems_created"], 2)
        self.assertEqual(response.data["record"]["contests_synced"], 0)
        special = Problem.objects.get(user=self.user, external_id="acmsguru-109")
        self.assertEqual(special.url, "https://codeforces.com/problemsets/acmsguru/problem/99999/109")
        self.assertEqual(special.status, Problem.Status.SOLVED)
        self.assertIsNone(special.rating)
        self.account.refresh_from_db()
        self.assertEqual(self.account.metadata["solved_total"], 2)
        self.assertEqual(self.account.metadata["profile_solved_total"], 2)

    @patch("apps.integrations.services.fetch_profile_solved_total", return_value=None)
    @patch("apps.integrations.services.fetch_problem_catalog", return_value={})
    @patch("apps.integrations.services.fetch_user_ratings", return_value=[])
    @patch("apps.integrations.services.fetch_user_status", return_value=[])
    @patch("apps.integrations.services.fetch_user_info", return_value={})
    def test_auto_sync_runs_on_every_load_by_default(self, info, status, ratings, catalog, profile):
        self.assertEqual(self.client.post("/api/integrations/auto-sync/").data["synced"], 1)
        self.assertEqual(self.client.post("/api/integrations/auto-sync/").data["synced"], 1)
        self.assertEqual(SyncRecord.objects.filter(account=self.account).count(), 2)

    @patch("apps.integrations.services.fetch_profile_solved_total", return_value=None)
    @patch("apps.integrations.services.fetch_problem_catalog", return_value={})
    @patch("apps.integrations.services.fetch_user_ratings", return_value=[])
    @patch("apps.integrations.services.fetch_user_status", return_value=[])
    @patch("apps.integrations.services.fetch_user_info", return_value={})
    @override_settings(AUTO_SYNC_MIN_INTERVAL_MINUTES=30)
    def test_auto_sync_skips_recently_synced_accounts_when_wait_is_set(self, info, status, ratings, catalog, profile):
        response = self.client.post("/api/integrations/auto-sync/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["synced"], 1)
        self.account.refresh_from_db()
        self.assertIsNotNone(self.account.last_synced_at)

        again = self.client.post("/api/integrations/auto-sync/")
        self.assertEqual(again.data["synced"], 0)
        self.assertEqual(SyncRecord.objects.filter(account=self.account).count(), 1)

    def test_auto_sync_skips_accounts_with_auto_sync_disabled(self):
        self.account.auto_sync = False
        self.account.save()
        response = self.client.post("/api/integrations/auto-sync/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["synced"], 0)
        self.assertEqual(SyncRecord.objects.count(), 0)

    @patch("apps.integrations.services.fetch_profile_solved_total", return_value=None)
    @patch("apps.integrations.services.fetch_user_ratings", return_value=[])
    @patch("apps.integrations.services.fetch_user_status", return_value=[])
    @patch("apps.integrations.services.fetch_user_info")
    def test_sync_failure_is_recorded_and_not_faked(self, info, status, ratings, profile):
        info.side_effect = CodeforcesError("Codeforces handle was not found.")
        response = self.client.post(f"/api/integrations/{self.account.id}/sync/")
        self.assertEqual(response.status_code, 502)
        self.account.refresh_from_db()
        self.assertEqual(self.account.status, PlatformAccount.Status.ERROR)
        self.assertIn("not found", self.account.last_error)
        record = SyncRecord.objects.get(account=self.account)
        self.assertEqual(record.status, SyncRecord.Status.FAILED)
        self.assertEqual(Problem.objects.count(), 0)

    def test_manual_import_creates_and_updates_problems(self):
        payload = {"items": [
            {"external_id": "1", "title": "Chef Problem", "difficulty": "medium", "topics": ["strings"]},
            {"external_id": "2", "title": "Second", "difficulty": "easy"},
        ]}
        response = self.client.post(f"/api/integrations/{self.account.id}/import_data/", payload, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["result"]["created"], 2)
        response = self.client.post(f"/api/integrations/{self.account.id}/import_data/", payload, format="json")
        self.assertEqual(response.data["result"]["created"], 0)
        self.assertEqual(response.data["result"]["updated"], 2)

    def test_manual_import_requires_a_handle(self):
        self.account.handle = ""
        self.account.save()
        response = self.client.post(
            f"/api/integrations/{self.account.id}/import_data/",
            {"items": [{"external_id": "3", "title": "X"}]},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_unsupported_platform_sync_is_refused(self):
        account = PlatformAccount.objects.create(user=self.user, platform="leetcode", handle="someone")
        response = self.client.post(f"/api/integrations/{account.id}/sync/")
        self.assertEqual(response.status_code, 502)
        self.assertIn("manual import", response.data["detail"])

    def test_users_cannot_see_each_others_accounts(self):
        other = User.objects.create_user(username="other-sync", email="other-sync@example.com", password="StrongPass123!")
        PlatformAccount.objects.create(user=other, platform="atcoder", handle="other")
        response = self.client.get("/api/integrations/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
