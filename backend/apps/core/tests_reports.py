from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Profile
from apps.contests.models import Contest, RatingHistory
from apps.core.models import StreakFreeze
from apps.core.services.weeks import week_start
from apps.goals.models import Goal
from apps.problems.models import Problem

User = get_user_model()


def make_user(email, name="User", password="StrongPass123!"):
    user = User.objects.create_user(username=name.lower().replace(" ", ""), email=email, password=password)
    Profile.objects.get_or_create(user=user, defaults={"display_name": name})
    return user


class WeakTopicsTests(TestCase):
    def setUp(self):
        self.user = make_user("weak@example.com", "Weak User")
        self.other = make_user("weak-other@example.com", "Other User")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_lists_weak_topics_with_practice_links_and_open_problems(self):
        Problem.objects.create(user=self.user, title="Graph solved", status=Problem.Status.SOLVED, topics=["graphs"])
        Problem.objects.create(user=self.user, title="Graph open", status=Problem.Status.UNSOLVED, topics=["graphs"], rating=1200)
        Problem.objects.create(user=self.user, title="Math one", status=Problem.Status.SOLVED, topics=["math"])
        Problem.objects.create(user=self.user, title="Math two", status=Problem.Status.SOLVED, topics=["math"])
        Problem.objects.create(user=self.other, title="Not mine", status=Problem.Status.UNSOLVED, topics=["graphs"])

        response = self.client.get("/api/analytics/weak-topics/")
        self.assertEqual(response.status_code, 200)
        topics = {row["topic"]: row for row in response.data["weak_topics"]}
        self.assertIn("graphs", topics)
        self.assertNotIn("math", topics)
        graphs = topics["graphs"]
        self.assertEqual(graphs["rate"], 50)
        self.assertEqual(graphs["open"], 1)
        self.assertIn("codeforces.com/problemset?tags=graphs", graphs["practice_url"])
        self.assertEqual([item["title"] for item in graphs["problems"]], ["Graph open"])

    def test_requires_authentication(self):
        self.assertEqual(APIClient().get("/api/analytics/weak-topics/").status_code, 401)


class StreakCalendarTests(TestCase):
    def setUp(self):
        self.user = make_user("streak@example.com", "Streak User")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.today = timezone.localdate()

    def _solved_on(self, day, title):
        problem = Problem.objects.create(user=self.user, title=title, status=Problem.Status.SOLVED)
        moment = timezone.make_aware(datetime.combine(day, time(12, 0)))
        Problem.objects.filter(pk=problem.pk).update(solved_at=moment)
        return problem

    def test_freeze_restores_streak_and_has_a_limit(self):
        self._solved_on(self.today, "Today")
        self._solved_on(self.today - timedelta(days=2), "Two days ago")

        before = self.client.get("/api/analytics/streak/")
        self.assertEqual(before.status_code, 200)
        self.assertEqual(before.data["current_streak"], 1)
        self.assertEqual(before.data["freezes_left"], 2)

        yesterday = (self.today - timedelta(days=1)).isoformat()
        frozen = self.client.post("/api/analytics/streak/freeze/", {"date": yesterday}, format="json")
        self.assertEqual(frozen.status_code, 200)
        self.assertEqual(frozen.data["current_streak"], 3)
        self.assertEqual(frozen.data["longest_streak"], 3)
        self.assertEqual(frozen.data["freezes_left"], 1)
        day_row = next(row for row in frozen.data["days"] if row["date"] == yesterday)
        self.assertTrue(day_row["frozen"])
        self.assertTrue(day_row["active"])

        duplicate = self.client.post("/api/analytics/streak/freeze/", {"date": yesterday}, format="json")
        self.assertEqual(duplicate.status_code, 400)

        second = self.client.post(
            "/api/analytics/streak/freeze/",
            {"date": (self.today - timedelta(days=3)).isoformat()},
            format="json",
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data["freezes_left"], 0)

        third = self.client.post(
            "/api/analytics/streak/freeze/",
            {"date": (self.today - timedelta(days=4)).isoformat()},
            format="json",
        )
        self.assertEqual(third.status_code, 400)

    def test_rejects_solved_days_today_and_old_days(self):
        self._solved_on(self.today - timedelta(days=1), "Yesterday")
        solved = self.client.post(
            "/api/analytics/streak/freeze/",
            {"date": (self.today - timedelta(days=1)).isoformat()},
            format="json",
        )
        self.assertEqual(solved.status_code, 400)
        today = self.client.post(
            "/api/analytics/streak/freeze/", {"date": self.today.isoformat()}, format="json"
        )
        self.assertEqual(today.status_code, 400)
        old = self.client.post(
            "/api/analytics/streak/freeze/",
            {"date": (self.today - timedelta(days=10)).isoformat()},
            format="json",
        )
        self.assertEqual(old.status_code, 400)
        self.assertEqual(StreakFreeze.objects.filter(user=self.user).count(), 0)

    def test_overview_streak_uses_freezes(self):
        self._solved_on(self.today, "Today")
        Problem.objects.filter(user=self.user).update(solved_at=timezone.now())
        before = self.client.get("/api/overview/").data["stats"]["streak"]
        self.assertEqual(before, 1)
        StreakFreeze.objects.create(user=self.user, date=self.today - timedelta(days=1))
        after = self.client.get("/api/overview/").data["stats"]["streak"]
        self.assertEqual(after, 2)

    def test_requires_authentication(self):
        self.assertEqual(APIClient().get("/api/analytics/streak/").status_code, 401)


class WeeklySummaryTests(TestCase):
    def setUp(self):
        self.user = make_user("summary@example.com", "Summary User")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_summary_reports_solved_rating_contests_and_goals(self):
        Problem.objects.create(
            user=self.user, title="Solved this week", status=Problem.Status.SOLVED, topics=["graphs"]
        )
        start_day = week_start(timezone.localdate())
        start = timezone.make_aware(datetime.combine(start_day, time.min))
        RatingHistory.objects.create(
            user=self.user, platform="codeforces", rating=1400, recorded_at=start + timedelta(minutes=1)
        )
        RatingHistory.objects.create(
            user=self.user, platform="codeforces", rating=1450, recorded_at=start + timedelta(minutes=2)
        )
        Contest.objects.create(
            user=self.user,
            name="Week contest",
            platform="codeforces",
            start_at=timezone.now(),
            status=Contest.Status.COMPLETED,
            rank=120,
            rating_before=1400,
            rating_after=1450,
        )
        manual = Goal.objects.create(user=self.user, title="Solve 10 problems", target_value=10, current_value=0)
        from apps.goals.models import GoalProgress

        GoalProgress.objects.create(goal=manual, amount=3, note="Practice")

        response = self.client.get("/api/analytics/weekly-summary/")
        self.assertEqual(response.status_code, 200)
        data = response.data
        self.assertEqual(data["solved"], 1)
        self.assertEqual(data["change"], 1)
        self.assertEqual(data["active_days"], 1)
        self.assertEqual(data["rating"]["change"], 50)
        self.assertGreaterEqual(data["contests"]["count"], 1)
        goals = {item["title"]: item for item in data["goals"]}
        self.assertIn("Solve 10 problems", goals)
        self.assertEqual(goals["Solve 10 problems"]["week_delta"], 3)
        self.assertEqual(goals["Solve 10 problems"]["current_value"], 0)

    def test_rating_change_counts_from_the_last_rating_before_the_week(self):
        start_day = week_start(timezone.localdate())
        start = timezone.make_aware(datetime.combine(start_day, time.min))
        RatingHistory.objects.create(
            user=self.user, platform="codeforces", rating=1300, recorded_at=start - timedelta(hours=1)
        )
        RatingHistory.objects.create(
            user=self.user, platform="codeforces", rating=1450, recorded_at=start + timedelta(hours=1)
        )
        response = self.client.get("/api/analytics/weekly-summary/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["rating"]["start"], 1300)
        self.assertEqual(response.data["rating"]["end"], 1450)
        self.assertEqual(response.data["rating"]["change"], 150)

    def test_requires_authentication(self):
        self.assertEqual(APIClient().get("/api/analytics/weekly-summary/").status_code, 401)
