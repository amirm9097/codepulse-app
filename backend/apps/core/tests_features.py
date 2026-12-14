from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Profile
from apps.contests.models import Contest
from apps.core.services.reminders import run_reminders
from apps.problems.models import Problem
from apps.reviews.models import Review

User = get_user_model()


def make_user(email, name="User", password="StrongPass123!"):
    user = User.objects.create_user(username=name.lower().replace(" ", ""), email=email, password=password)
    Profile.objects.get_or_create(user=user, defaults={"display_name": name})
    return user


class DailyPlanTests(TestCase):
    def setUp(self):
        self.user = make_user("plan@example.com", "Plan User")
        self.other = make_user("other-plan@example.com", "Other User")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_plan_uses_own_problems_and_due_reviews(self):
        solved = Problem.objects.create(
            user=self.user, title="Graph Basics", status=Problem.Status.SOLVED, topics=["graphs"]
        )
        Problem.objects.create(
            user=self.user, title="Graph Paths", status=Problem.Status.SOLVED, topics=["graphs"]
        )
        candidate = Problem.objects.create(
            user=self.user,
            title="Graph Cycles",
            status=Problem.Status.UNSOLVED,
            topics=["graphs"],
            rating=1300,
        )
        Review.objects.create(user=self.user, problem=solved, due_at=timezone.now() - timedelta(hours=2))
        Problem.objects.create(
            user=self.other, title="Not Mine", status=Problem.Status.UNSOLVED, topics=["graphs"]
        )

        response = self.client.get("/api/plan/")
        self.assertEqual(response.status_code, 200)
        titles = [item["title"] for item in response.data["items"]]
        self.assertIn("Graph Basics", titles)
        self.assertIn(candidate.title, titles)
        self.assertNotIn("Not Mine", titles)
        self.assertLessEqual(len(response.data["items"]), 4)
        self.assertEqual(response.data["items"][0]["kind"], "review")
        self.assertEqual(response.data["reviews_due"], 1)
        self.assertEqual(response.data["target_rating"], 1300)

    def test_plan_is_stable_within_one_day(self):
        Problem.objects.create(user=self.user, title="A", status=Problem.Status.UNSOLVED)
        Problem.objects.create(user=self.user, title="B", status=Problem.Status.UNSOLVED)
        first = self.client.get("/api/plan/").data["items"]
        second = self.client.get("/api/plan/").data["items"]
        self.assertEqual([item["title"] for item in first], [item["title"] for item in second])

    def test_plan_is_private(self):
        self.assertEqual(APIClient().get("/api/plan/").status_code, 401)


class PublicProfileTests(TestCase):
    def setUp(self):
        self.user = make_user("public@example.com", "Public User")
        self.profile = self.user.profile
        Problem.objects.create(user=self.user, title="Solved one", status=Problem.Status.SOLVED)
        self.client = APIClient()

    def test_public_page_is_off_by_default(self):
        self.profile.is_public = True
        self.profile.save()
        self.assertEqual(self.client.get("/api/public/profile/not-a-token/").status_code, 404)

    def test_public_page_serves_stats_when_enabled(self):
        self.profile.is_public = True
        self.profile.public_token = "tok123abc"
        self.profile.save()
        response = self.client.get("/api/public/profile/tok123abc/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["display_name"], "Public User")
        self.assertEqual(response.data["stats"]["solved"], 1)

    def test_public_page_respects_privacy_switches(self):
        self.profile.is_public = True
        self.profile.public_token = "tok-privacy"
        self.profile.privacy_show_stats = False
        self.profile.privacy_show_profile = False
        self.profile.save()
        response = self.client.get("/api/public/profile/tok-privacy/")
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["stats"])
        self.assertEqual(response.data["display_name"], "CODEPULSE user")
        self.assertEqual(response.data["bio"], "")

    def test_enabling_the_page_creates_a_token(self):
        client = APIClient()
        client.force_authenticate(self.user)
        response = client.patch("/api/auth/profile/", {"profile": {"is_public": True}}, format="json")
        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.public_token)
        self.assertEqual(response.data["profile"]["public_path"], f"/p/{self.profile.public_token}")


class GroupTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner@example.com", "Owner")
        self.member = make_user("member@example.com", "Member")
        self.outsider = make_user("outsider@example.com", "Outsider")
        self.client = APIClient()
        self.client.force_authenticate(self.owner)

    def test_owner_creates_group_and_sees_code(self):
        response = self.client.post("/api/groups/", {"name": "Sunday Solvers"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["code"])
        self.assertTrue(response.data["is_owner"])
        self.assertEqual(response.data["member_count"], 1)

    def test_join_with_code_and_read_leaderboard(self):
        created = self.client.post("/api/groups/", {"name": "Sunday Solvers"}, format="json").data
        code = created["code"]
        Problem.objects.create(user=self.owner, title="Owned", status=Problem.Status.SOLVED)

        member_client = APIClient()
        member_client.force_authenticate(self.member)
        joined = member_client.post("/api/groups/join/", {"code": code}, format="json")
        self.assertEqual(joined.status_code, 201)

        board = member_client.get(f"/api/groups/{created['id']}/leaderboard/")
        self.assertEqual(board.status_code, 200)
        self.assertEqual(len(board.data["rows"]), 2)
        self.assertEqual(board.data["rows"][0]["display_name"], "Owner")
        self.assertTrue(any(row["is_me"] for row in board.data["rows"]))

    def test_outsider_can_not_read_or_join_without_code(self):
        created = self.client.post("/api/groups/", {"name": "Secret"}, format="json").data
        outsider_client = APIClient()
        outsider_client.force_authenticate(self.outsider)
        self.assertEqual(outsider_client.get(f"/api/groups/{created['id']}/").status_code, 404)
        self.assertEqual(outsider_client.get(f"/api/groups/{created['id']}/leaderboard/").status_code, 404)
        self.assertEqual(outsider_client.post("/api/groups/join/", {"code": "WRONG"}, format="json").status_code, 404)

    def test_only_owner_can_delete_and_member_can_leave(self):
        created = self.client.post("/api/groups/", {"name": "Team"}, format="json").data
        member_client = APIClient()
        member_client.force_authenticate(self.member)
        member_client.post("/api/groups/join/", {"code": created["code"]}, format="json")
        self.assertEqual(member_client.delete(f"/api/groups/{created['id']}/").status_code, 403)
        self.assertEqual(self.client.post(f"/api/groups/{created['id']}/leave/").status_code, 400)
        self.assertEqual(member_client.post(f"/api/groups/{created['id']}/leave/").status_code, 204)


class ContestCalendarTests(TestCase):
    def setUp(self):
        self.user = make_user("calendar@example.com", "Calendar User")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_calendar_file_contains_upcoming_contest(self):
        Contest.objects.create(
            user=self.user,
            name="Round 999, Div. 2",
            start_at=timezone.now() + timedelta(days=2),
        )
        response = self.client.get("/api/contests/calendar/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/calendar", response["Content-Type"])
        body = response.content.decode()
        self.assertIn("BEGIN:VCALENDAR", body)
        self.assertIn("Round 999\\, Div. 2", body)


class ReminderTests(TestCase):
    def setUp(self):
        mail.outbox = []
        self.user = make_user("remind@example.com", "Remind User")
        self.profile = self.user.profile
        self.profile.notify_email = True
        self.profile.notify_reviews = True
        self.profile.notify_contests = True
        self.profile.save()

    def test_due_review_sends_one_email_and_does_not_repeat(self):
        problem = Problem.objects.create(user=self.user, title="Review me", status=Problem.Status.SOLVED)
        Review.objects.create(user=self.user, problem=problem, due_at=timezone.now() - timedelta(days=1))

        first = run_reminders()
        self.assertEqual(first["review_emails"], 1)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("reviews are due", mail.outbox[0].subject.lower())

        second = run_reminders()
        self.assertEqual(second["review_emails"], 0)
        self.assertEqual(len(mail.outbox), 1)

    def test_email_needs_the_email_switch(self):
        problem = Problem.objects.create(user=self.user, title="Review me", status=Problem.Status.SOLVED)
        Review.objects.create(user=self.user, problem=problem, due_at=timezone.now() - timedelta(days=1))
        self.profile.notify_email = False
        self.profile.save()
        self.assertEqual(run_reminders()["review_emails"], 0)
        self.assertEqual(len(mail.outbox), 0)
