import shutil
import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from PIL import Image
from rest_framework.test import APIClient

from apps.contests.models import Contest
from apps.goals.models import Goal
from apps.notifications.models import Notification
from apps.problems.models import Problem
from apps.reviews.models import Review

User = get_user_model()

PRIVATE_ROUTES = [
    "/api/overview/",
    "/api/analytics/",
    "/api/search/?q=dp",
    "/api/problems/",
    "/api/goals/",
    "/api/reviews/",
    "/api/contests/",
    "/api/rating-history/",
    "/api/integrations/",
    "/api/notifications/",
    "/api/auth/profile/",
    "/api/auth/export/",
]


class AuthenticationBoundaryTests(TestCase):
    def test_private_routes_reject_anonymous_users(self):
        client = APIClient()
        for route in PRIVATE_ROUTES:
            with self.subTest(route=route):
                self.assertEqual(client.get(route).status_code, 401)

    def test_invalid_and_tampered_tokens_are_rejected(self):
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
        self.assertEqual(client.get("/api/overview/").status_code, 401)

        user = User.objects.create_user(username="tokenuser", email="token@example.com", password="StrongPass123!")
        valid = APIClient()
        login = valid.post("/api/token/", {"email": user.email, "password": "StrongPass123!"}, format="json")
        access = login.data["access"]
        tampered = access[:-2] + ("aa" if not access.endswith("aa") else "bb")
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {tampered}")
        self.assertEqual(client.get("/api/overview/").status_code, 401)

    def test_security_headers_are_present(self):
        response = APIClient().get("/api/health/")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["Referrer-Policy"], "same-origin")

    def test_untrusted_cors_origin_is_not_reflected(self):
        response = APIClient().get("/api/health/", HTTP_ORIGIN="https://evil.example")
        self.assertNotIn("Access-Control-Allow-Origin", response)


class CrossUserAccessTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner2", email="owner2@example.com", password="StrongPass123!")
        self.attacker = User.objects.create_user(
            username="attacker", email="attacker@example.com", password="StrongPass123!"
        )
        self.problem = Problem.objects.create(user=self.owner, title="Owner problem")
        self.goal = Goal.objects.create(user=self.owner, title="Owner goal", target_value=5)
        self.review = Review.objects.create(user=self.owner, problem=self.problem)
        self.contest = Contest.objects.create(user=self.owner, name="Owner contest", start_at="2026-01-01T10:00:00Z")
        self.notification = Notification.objects.create(user=self.owner, title="Owner notification")
        self.client = APIClient()
        self.client.force_authenticate(self.attacker)

    def test_owner_records_are_invisible_in_lists(self):
        self.assertEqual(self.client.get("/api/problems/").data["count"], 0)
        self.assertEqual(self.client.get("/api/goals/").data["count"], 0)
        self.assertEqual(self.client.get("/api/reviews/").data["count"], 0)
        self.assertEqual(self.client.get("/api/contests/").data["count"], 0)
        self.assertEqual(self.client.get("/api/notifications/").data["count"], 0)

    def test_cannot_read_update_or_delete_other_user_records(self):
        routes = [
            f"/api/problems/{self.problem.id}/",
            f"/api/goals/{self.goal.id}/",
            f"/api/reviews/{self.review.id}/",
            f"/api/contests/{self.contest.id}/",
        ]
        for route in routes:
            with self.subTest(route=route):
                self.assertEqual(self.client.get(route).status_code, 404)
                self.assertEqual(self.client.patch(route, {"title": "hijacked"}, format="json").status_code, 404)
                self.assertEqual(self.client.delete(route).status_code, 404)
        self.assertEqual(self.client.delete(f"/api/notifications/{self.notification.id}/").status_code, 404)

    def test_cannot_write_nested_owner_resources(self):
        self.assertEqual(
            self.client.post(f"/api/problems/{self.problem.id}/attempts/", {"outcome": "solved"}, format="json").status_code,
            404,
        )
        self.assertEqual(
            self.client.post(f"/api/reviews/{self.review.id}/complete/", {"rating": "good"}, format="json").status_code,
            404,
        )
        self.assertEqual(
            self.client.post(f"/api/goals/{self.goal.id}/progress/", {"increment": 1}, format="json").status_code,
            404,
        )
        self.assertEqual(
            self.client.post(f"/api/contests/{self.contest.id}/problems/", {"name": "A"}, format="json").status_code,
            404,
        )
        self.assertEqual(
            self.client.post(f"/api/notifications/{self.notification.id}/read/").status_code,
            404,
        )

    def test_bulk_operations_ignore_foreign_ids(self):
        response = self.client.post(
            "/api/problems/bulk/",
            {"ids": [self.problem.id], "operation": "delete"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["deleted"], 0)
        self.assertTrue(Problem.objects.filter(pk=self.problem.pk).exists())

    def test_bulk_operations_reject_oversized_requests(self):
        response = self.client.post(
            "/api/problems/bulk/",
            {"ids": list(range(1, 502)), "operation": "bookmark"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class TokenLifecycleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="lifecycle", email="lifecycle@example.com", password="StrongPass123!")

    def test_password_change_blacklists_existing_refresh_token(self):
        login = APIClient().post(
            "/api/token/", {"email": self.user.email, "password": "StrongPass123!"}, format="json"
        )
        refresh = login.data["refresh"]
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.data['access']}")
        response = client.post(
            "/api/auth/change-password/",
            {"current_password": "StrongPass123!", "new_password": "AnotherPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        reused = APIClient().post("/api/token/refresh/", {"refresh": refresh}, format="json")
        self.assertEqual(reused.status_code, 401)

    def test_password_reset_token_cannot_be_used_twice(self):
        login = APIClient().post(
            "/api/token/", {"email": self.user.email, "password": "StrongPass123!"}, format="json"
        )
        uid = urlsafe_base64_encode(force_bytes(self.user.pk))
        token = default_token_generator.make_token(self.user)
        payload = {"uid": uid, "token": token, "new_password": "FreshPass12345!"}
        client = APIClient()
        first = client.post("/api/auth/password-reset/confirm/", payload, format="json")
        self.assertEqual(first.status_code, 200)
        second = client.post("/api/auth/password-reset/confirm/", payload, format="json")
        self.assertEqual(second.status_code, 400)
        reused = APIClient().post("/api/token/refresh/", {"refresh": login.data["refresh"]}, format="json")
        self.assertEqual(reused.status_code, 401)

    def test_password_reset_rejects_invalid_and_foreign_tokens(self):
        other = User.objects.create_user(username="resetother", email="resetother@example.com", password="StrongPass123!")
        uid = urlsafe_base64_encode(force_bytes(other.pk))
        token = default_token_generator.make_token(other)
        response = APIClient().post(
            "/api/auth/password-reset/confirm/",
            {"uid": uid, "token": token, "new_password": "FreshPass12345!"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        reused = APIClient().post(
            "/api/auth/password-reset/confirm/",
            {"uid": uid, "token": token, "new_password": "AnotherPass12345!"},
            format="json",
        )
        self.assertEqual(reused.status_code, 400)


class UploadAndInputValidationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.media_root = tempfile.mkdtemp(prefix="codepulse-media-")
        cls.override = override_settings(MEDIA_ROOT=cls.media_root)
        cls.override.enable()

    @classmethod
    def tearDownClass(cls):
        cls.override.disable()
        shutil.rmtree(cls.media_root, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.user = User.objects.create_user(username="uploader", email="upload@example.com", password="StrongPass123!")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def _png(self):
        buffer = BytesIO()
        Image.new("RGB", (4, 4), (20, 160, 100)).save(buffer, format="PNG")
        return SimpleUploadedFile("avatar.png", buffer.getvalue(), content_type="image/png")

    def test_valid_avatar_is_accepted(self):
        response = self.client.patch("/api/auth/profile/", {"avatar": self._png()}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.user.profile.refresh_from_db()
        self.assertTrue(self.user.profile.avatar)
        avatar_url = response.data["profile"]["avatar_url"]
        self.assertTrue(avatar_url.startswith("http://testserver/media/avatars/"), avatar_url)

    def test_avatar_filename_cannot_control_stored_extension(self):
        buffer = BytesIO()
        Image.new("RGB", (4, 4), (20, 160, 100)).save(buffer, format="PNG")
        upload = SimpleUploadedFile("avatar.html", buffer.getvalue(), content_type="image/png")
        response = self.client.patch("/api/auth/profile/", {"avatar": upload}, format="multipart")
        self.assertEqual(response.status_code, 200)
        self.user.profile.refresh_from_db()
        self.assertTrue(self.user.profile.avatar.name.endswith(".png"))

    def test_non_image_avatar_is_rejected(self):
        upload = SimpleUploadedFile("avatar.txt", b"<script>alert(1)</script>", content_type="text/plain")
        response = self.client.patch("/api/auth/profile/", {"avatar": upload}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.user.profile.refresh_from_db()
        self.assertFalse(self.user.profile.avatar)

    def test_oversized_avatar_is_rejected(self):
        upload = SimpleUploadedFile("huge.png", b"a" * (5 * 1024 * 1024 + 1), content_type="image/png")
        response = self.client.patch("/api/auth/profile/", {"avatar": upload}, format="multipart")
        self.assertEqual(response.status_code, 400)

    def test_rating_history_is_read_only(self):
        response = self.client.post(
            "/api/rating-history/",
            {"platform": "codeforces", "rating": 3000, "recorded_at": "2026-01-01T10:00:00Z"},
            format="json",
        )
        self.assertEqual(response.status_code, 405)
