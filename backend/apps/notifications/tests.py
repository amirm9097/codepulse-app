from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import Profile

from .models import Notification
from .services import notify

User = get_user_model()


class NotificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="notify", email="notify@example.com", password="StrongPass123!")
        self.other = User.objects.create_user(username="other-notify", email="other-notify@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_unread_count_and_read_all_are_scoped(self):
        notify(self.user, "One", "Message", kind=Notification.Kind.SYSTEM)
        notify(self.user, "Two", "Message", kind=Notification.Kind.SYSTEM)
        notify(self.other, "Private", "Message", kind=Notification.Kind.SYSTEM)
        response = self.client.get("/api/notifications/unread_count/")
        self.assertEqual(response.data["count"], 2)
        response = self.client.post("/api/notifications/read_all/")
        self.assertEqual(response.data["updated"], 2)
        self.assertEqual(Notification.objects.filter(user=self.user, is_read=True).count(), 2)
        self.assertEqual(Notification.objects.filter(user=self.other, is_read=False).count(), 1)

    def test_respects_user_preferences(self):
        Profile.objects.get_or_create(user=self.user)
        self.user.profile.notify_reviews = False
        self.user.profile.save()
        result = notify(self.user, "Review", "Due", kind=Notification.Kind.REVIEW)
        self.assertIsNone(result)
        self.assertFalse(Notification.objects.filter(user=self.user).exists())

    def test_mark_single_notification_read(self):
        item = notify(self.user, "Single", "Message")
        response = self.client.post(f"/api/notifications/{item.id}/read/")
        self.assertEqual(response.status_code, 200)
        item.refresh_from_db()
        self.assertTrue(item.is_read)
