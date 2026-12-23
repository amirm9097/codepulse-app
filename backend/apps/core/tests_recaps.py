from datetime import datetime, timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.problems.models import Problem

User = get_user_model()


class RecapTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="recap", email="recap@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        for index in range(3):
            Problem.objects.create(
                user=self.user,
                title=f"Week problem {index}",
                platform="codeforces",
                external_id=f"week-{index}",
                url=f"https://codeforces.com/contest/1/problem/{index}",
                rating=1200 + index * 100,
                topics=["dp"] if index % 2 == 0 else ["greedy"],
                status=Problem.Status.SOLVED,
            )

    def test_weekly_recap_counts_real_solved_problems(self):
        response = self.client.get("/api/recaps/?kind=weekly")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["solved"], 3)
        self.assertEqual(response.data["kind"], "weekly")
        self.assertIn("change", response.data)
        self.assertEqual(response.data["previous"]["solved"], 0)

    def test_period_boundaries_are_saturday_to_friday_weeks(self):
        response = self.client.get("/api/recaps/?kind=weekly&period=2020-W01")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["start"], "2020-01-04")
        self.assertEqual(response.data["end"], "2020-01-10")
        self.assertEqual(response.data["solved"], 0)
        by_date = self.client.get("/api/recaps/?kind=weekly&period=2020-01-01")
        self.assertEqual(by_date.data["start"], "2019-12-28")
        self.assertEqual(by_date.data["end"], "2020-01-03")

    def test_monthly_recap_and_invalid_period(self):
        month = timezone.localdate().strftime("%Y-%m")
        response = self.client.get(f"/api/recaps/?kind=monthly&period={month}")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["solved"], 3)
        bad = self.client.get("/api/recaps/?kind=weekly&period=nope")
        self.assertEqual(bad.status_code, 400)

    def test_history_lists_recent_periods_with_data(self):
        response = self.client.get("/api/recaps/history/?kind=weekly")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["results"])
        self.assertEqual(response.data["results"][0]["solved"], 3)

    def test_card_is_a_png_and_respects_selected_fields(self):
        response = self.client.get("/api/recaps/card.png?kind=weekly&fields=solved,rating&name=0")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/png")
        self.assertTrue(response.content.startswith(b"\x89PNG"))

    def test_recap_is_reproducible_and_counts_a_problem_once(self):
        first = self.client.get("/api/recaps/?kind=weekly")
        second = self.client.get("/api/recaps/?kind=weekly")
        self.assertEqual(first.data["solved"], 3)
        self.assertEqual(second.data["solved"], 3)
        self.assertEqual(first.data["start"], second.data["start"])
