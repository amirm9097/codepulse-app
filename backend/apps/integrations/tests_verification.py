from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .codeforces import CodeforcesError
from .models import PlatformAccount, VerificationChallenge

User = get_user_model()


class VerificationFlowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="verify", email="verify@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def start(self, handle="tourist"):
        return self.client.post("/api/integrations/verification/start/", {"handle": handle}, format="json")

    @patch("apps.integrations.verification.fetch_user_info")
    def test_correct_first_name_verifies_and_links(self, info):
        response = self.start()
        self.assertEqual(response.status_code, 201)
        code = response.data["code"]
        self.assertTrue(code.startswith("CP"))
        info.return_value = {"handle": "tourist", "firstName": code, "rating": 3500}
        confirm = self.client.post(
            "/api/integrations/verification/confirm/",
            {"challenge_id": response.data["challenge"]["id"]},
            format="json",
        )
        self.assertEqual(confirm.status_code, 200)
        self.assertEqual(confirm.data["status"], "verified")
        account = PlatformAccount.objects.get(user=self.user)
        self.assertEqual(account.handle, "tourist")
        self.assertTrue(account.is_verified)
        challenge = VerificationChallenge.objects.get(pk=response.data["challenge"]["id"])
        self.assertEqual(challenge.state, VerificationChallenge.State.VERIFIED)
        self.assertNotIn(code, challenge.code_hash)
        # The plaintext code is returned only once.
        self.assertNotIn("code", confirm.data)

    @patch("apps.integrations.verification.fetch_user_info")
    def test_wrong_first_name_does_not_verify(self, info):
        response = self.start()
        info.return_value = {"handle": "tourist", "firstName": "Amir"}
        confirm = self.client.post(
            "/api/integrations/verification/confirm/",
            {"challenge_id": response.data["challenge"]["id"]},
            format="json",
        )
        self.assertEqual(confirm.status_code, 200)
        self.assertEqual(confirm.data["status"], "mismatch")
        self.assertEqual(confirm.data["attempts_left"], 4)
        self.assertFalse(PlatformAccount.objects.filter(user=self.user).exists())

    @patch("apps.integrations.verification.fetch_user_info")
    def test_api_error_never_verifies(self, info):
        response = self.start()
        info.side_effect = CodeforcesError("Codeforces is down.")
        confirm = self.client.post(
            "/api/integrations/verification/confirm/",
            {"challenge_id": response.data["challenge"]["id"]},
            format="json",
        )
        self.assertEqual(confirm.status_code, 502)
        challenge = VerificationChallenge.objects.get(pk=response.data["challenge"]["id"])
        self.assertEqual(challenge.state, VerificationChallenge.State.PENDING)
        self.assertFalse(PlatformAccount.objects.filter(user=self.user).exists())

    @patch("apps.integrations.verification.fetch_user_info")
    def test_expired_challenge_is_rejected(self, info):
        response = self.start()
        challenge = VerificationChallenge.objects.get(pk=response.data["challenge"]["id"])
        challenge.expires_at = timezone.now() - timedelta(seconds=1)
        challenge.save(update_fields=["expires_at"])
        info.return_value = {"firstName": response.data["code"]}
        confirm = self.client.post(
            "/api/integrations/verification/confirm/",
            {"challenge_id": challenge.pk},
            format="json",
        )
        self.assertEqual(confirm.status_code, 400)
        self.assertFalse(PlatformAccount.objects.filter(user=self.user).exists())

    def test_handle_linked_to_another_user_is_rejected(self):
        other = User.objects.create_user(username="other", email="other-v@example.com", password="StrongPass123!")
        PlatformAccount.objects.create(
            user=other,
            platform="codeforces",
            handle="tourist",
            metadata={"verified_at": timezone.now().isoformat()},
        )
        response = self.start("tourist")
        self.assertEqual(response.status_code, 400)
        self.assertIn("already linked", response.data["detail"])

    def test_unverified_claim_does_not_reserve_a_handle(self):
        # An unverified row can be created by anyone, so it must not let a user
        # block the real owner from starting verification. The database still
        # allows only one verified owner for the handle.
        other = User.objects.create_user(username="claim", email="claim-v@example.com", password="StrongPass123!")
        PlatformAccount.objects.create(user=other, platform="codeforces", handle="tourist")
        response = self.start("tourist")
        self.assertEqual(response.status_code, 201)

    def test_new_code_replaces_the_previous_pending_code(self):
        first = self.start("tourist")
        second = self.start("tourist")
        self.assertEqual(second.status_code, 201)
        first_challenge = VerificationChallenge.objects.get(pk=first.data["challenge"]["id"])
        self.assertEqual(first_challenge.state, VerificationChallenge.State.EXPIRED)

    def test_users_cannot_confirm_another_users_challenge(self):
        response = self.start()
        other = User.objects.create_user(username="thief", email="thief@example.com", password="StrongPass123!")
        client = APIClient()
        client.force_authenticate(other)
        confirm = client.post(
            "/api/integrations/verification/confirm/",
            {"challenge_id": response.data["challenge"]["id"]},
            format="json",
        )
        self.assertEqual(confirm.status_code, 400)

    @patch("apps.integrations.verification.fetch_user_info")
    def test_frontend_cannot_send_a_verified_status(self, info):
        response = self.start()
        info.return_value = {"firstName": "Someone else"}
        confirm = self.client.post(
            "/api/integrations/verification/confirm/",
            {"challenge_id": response.data["challenge"]["id"], "status": "verified", "firstName": "CPAAAA"},
            format="json",
        )
        self.assertEqual(confirm.data["status"], "mismatch")
        self.assertFalse(PlatformAccount.objects.filter(user=self.user).exists())

    @patch("apps.integrations.verification.fetch_user_info")
    def test_restoring_first_name_keeps_verification(self, info):
        response = self.start()
        code = response.data["code"]
        info.return_value = {"firstName": code}
        self.client.post(
            "/api/integrations/verification/confirm/",
            {"challenge_id": response.data["challenge"]["id"]},
            format="json",
        )
        restored = self.client.post(
            "/api/integrations/verification/restored/",
            {"challenge_id": response.data["challenge"]["id"]},
            format="json",
        )
        self.assertEqual(restored.status_code, 200)
        self.assertTrue(restored.data["challenge"]["first_name_restored"])
        account = PlatformAccount.objects.get(user=self.user)
        self.assertTrue(account.is_verified)
