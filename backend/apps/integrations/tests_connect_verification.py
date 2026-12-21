from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import PlatformAccount, VerificationChallenge
from .verification import purge_unverified_accounts

User = get_user_model()


class ConnectStartsVerificationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="connector", email="connect@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_connect_returns_a_verification_code(self):
        response = self.client.post(
            "/api/integrations/", {"platform": "codeforces", "handle": "new_handle"}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertIn("verification", response.data)
        self.assertTrue(response.data["verification"]["code"].startswith("CP"))
        challenge = VerificationChallenge.objects.get(user=self.user, state="pending")
        self.assertEqual(response.data["verification"]["challenge_id"], challenge.id)

    def test_purge_removes_only_old_unverified_accounts(self):
        stale_user = User.objects.create_user(username="stale", email="stale@example.com", password="StrongPass123!")
        recent_user = User.objects.create_user(username="recent", email="recent@example.com", password="StrongPass123!")
        verified_user = User.objects.create_user(username="verified", email="verified@example.com", password="StrongPass123!")
        stale = PlatformAccount.objects.create(user=stale_user, platform="codeforces", handle="stale")
        recent = PlatformAccount.objects.create(user=recent_user, platform="codeforces", handle="recent")
        verified = PlatformAccount.objects.create(
            user=verified_user, platform="codeforces", handle="verified",
            metadata={"verified_at": timezone.now().isoformat()},
        )
        old = timezone.now() - timedelta(hours=100)
        PlatformAccount.objects.filter(pk__in=[stale.pk, verified.pk]).update(created_at=old)

        removed = purge_unverified_accounts(grace_hours=72)
        self.assertEqual(removed, 1)
        self.assertFalse(PlatformAccount.objects.filter(pk=stale.pk).exists())
        self.assertTrue(PlatformAccount.objects.filter(pk=recent.pk).exists())
        self.assertTrue(PlatformAccount.objects.filter(pk=verified.pk).exists())
