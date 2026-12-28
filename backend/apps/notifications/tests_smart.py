from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Profile
from apps.notifications.models import Notification
from apps.notifications.smart import generate_smart_reminders
from apps.problems.models import Problem
from apps.reviews.models import Review

User = get_user_model()


def make_user(email, name="Smart User"):
    user = User.objects.create_user(
        username=name.lower().replace(" ", ""), email=email, password="StrongPass123!"
    )
    Profile.objects.get_or_create(user=user, defaults={"display_name": name})
    return user


class SmartReminderTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user("smart@example.com")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        now = timezone.localtime()
        self.evening = now.replace(hour=19, minute=0, second=0, microsecond=0)
        self.morning = now.replace(hour=9, minute=0, second=0, microsecond=0)
        self.today = now.date()

    def add_solved(self, days_ago, title, topics):
        solved_at = timezone.now() - timedelta(days=days_ago)
        problem = Problem.objects.create(
            user=self.user, title=title, status=Problem.Status.SOLVED, topics=topics
        )
        Problem.objects.filter(pk=problem.pk).update(solved_at=solved_at)
        return problem

    def test_creates_streak_review_and_weak_topic_reminders_once_per_day(self):
        self.add_solved(1, "Yesterday", ["math"])
        self.add_solved(8, "Old graph", ["graphs"])
        Problem.objects.create(
            user=self.user, title="Open graph", status=Problem.Status.UNSOLVED, topics=["graphs"]
        )
        due_problem = Problem.objects.create(user=self.user, title="Review me", status=Problem.Status.SOLVED)
        Problem.objects.filter(pk=due_problem.pk).update(solved_at=timezone.now() - timedelta(days=8))
        Review.objects.create(user=self.user, problem=due_problem, due_at=timezone.now() - timedelta(days=1))

        created = generate_smart_reminders(self.user, now=self.evening)
        titles = {item.title for item in created}
        self.assertIn("Keep your streak alive", titles)
        self.assertIn("Reviews are due", titles)
        self.assertIn("Practice a weak topic", titles)
        self.assertEqual(len(created), 3)
        self.assertFalse(generate_smart_reminders(self.user, now=self.evening))

    def test_no_streak_reminder_after_solving_today_or_before_evening(self):
        self.add_solved(1, "Yesterday", ["math"])
        self.assertFalse(
            [item for item in generate_smart_reminders(self.user, now=self.morning) if item.kind == "daily"]
        )

        self.add_solved(0, "Today", ["math"])
        notices = generate_smart_reminders(self.user, now=self.evening)
        self.assertFalse([item for item in notices if item.kind == "daily"])

    def test_closed_weak_topic_skips_the_reminder(self):
        self.add_solved(1, "Recent graph", ["graphs"])
        Problem.objects.create(
            user=self.user, title="Open graph", status=Problem.Status.UNSOLVED, topics=["graphs"]
        )
        created = generate_smart_reminders(self.user, now=self.morning)
        self.assertFalse([item for item in created if item.url == "/weak-topics"])

    def test_user_preferences_stop_review_reminders(self):
        self.user.profile.notify_reviews = False
        self.user.profile.save(update_fields=["notify_reviews"])
        problem = Problem.objects.create(user=self.user, title="Review", status=Problem.Status.SOLVED)
        Review.objects.create(user=self.user, problem=problem, due_at=timezone.now() - timedelta(days=1))
        created = generate_smart_reminders(self.user, now=self.morning)
        self.assertFalse([item for item in created if item.kind == "review"])

    def test_notifications_list_creates_smart_reminders(self):
        problem = Problem.objects.create(user=self.user, title="Review", status=Problem.Status.SOLVED)
        Review.objects.create(user=self.user, problem=problem, due_at=timezone.now() - timedelta(days=1))
        response = self.client.get("/api/notifications/?page_size=20&ordering=-created_at")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            Notification.objects.filter(user=self.user, kind=Notification.Kind.REVIEW, url="/reviews").exists()
        )

    def test_notifications_list_does_not_duplicate_reminders(self):
        problem = Problem.objects.create(user=self.user, title="Review", status=Problem.Status.SOLVED)
        Review.objects.create(user=self.user, problem=problem, due_at=timezone.now() - timedelta(days=1))
        self.client.get("/api/notifications/")
        cache.clear()
        self.client.get("/api/notifications/")
        self.assertEqual(
            Notification.objects.filter(user=self.user, kind=Notification.Kind.REVIEW).count(), 1
        )
