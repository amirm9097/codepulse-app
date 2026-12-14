from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from .models import Profile

User = get_user_model()


class AuthTests(TestCase):
    def test_public_registration_creates_user_and_profile(self):
        response = APIClient().post(
            "/api/auth/register/",
            {"username": "tester", "email": "tester@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(User.objects.filter(email="tester@example.com").exists())
        self.assertTrue(User.objects.get(email="tester@example.com").profile)

    def test_registration_rejects_duplicate_email_case_insensitively(self):
        User.objects.create_user(username="first", email="dup@example.com", password="StrongPass123!")
        response = APIClient().post(
            "/api/auth/register/",
            {"username": "second", "email": "DUP@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("errors", response.data)

    def test_registration_rejects_weak_password(self):
        response = APIClient().post(
            "/api/auth/register/",
            {"username": "weak", "email": "weak@example.com", "password": "short"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_jwt_login_uses_email_as_username_field_and_returns_user(self):
        User.objects.create_user(username="loginuser", email="login@example.com", password="StrongPass123!")
        response = APIClient().post(
            "/api/token/",
            {"email": "login@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], "login@example.com")
        self.assertIn("profile", response.data["user"])

    def test_login_email_is_case_insensitive_after_registration(self):
        client = APIClient()
        response = client.post(
            "/api/auth/register/",
            {
                "username": "caseuser",
                "email": "Case.User@Example.COM",
                "password": "StrongPass123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(User.objects.get(username="caseuser").email, "case.user@example.com")
        login = client.post(
            "/api/token/",
            {"email": "Case.User@Example.COM", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertIn("access", login.data)

    def test_duplicate_email_registration_has_a_clear_field_error(self):
        User.objects.create_user(username="existing", email="taken@example.com", password="StrongPass123!")
        response = APIClient().post(
            "/api/auth/register/",
            {"username": "newuser", "email": "TAKEN@example.com", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.data["errors"]["email"],
            ["An account with this email already exists."],
        )

    def test_login_rejects_bad_password(self):
        User.objects.create_user(username="loginuser2", email="login2@example.com", password="StrongPass123!")
        response = APIClient().post(
            "/api/token/", {"email": "login2@example.com", "password": "wrong"}, format="json"
        )
        self.assertEqual(response.status_code, 401)

    def test_logout_blacklists_refresh_token(self):
        user = User.objects.create_user(username="logoutuser", email="logout@example.com", password="StrongPass123!")
        refresh = RefreshToken.for_user(user)
        client = APIClient()
        client.force_authenticate(user)
        response = client.post("/api/auth/logout/", {"refresh": str(refresh)}, format="json")
        self.assertEqual(response.status_code, 205)

    def test_user_cannot_blacklist_another_users_refresh_token(self):
        owner = User.objects.create_user(username="owner", email="owner@example.com", password="StrongPass123!")
        victim = User.objects.create_user(username="victim", email="victim@example.com", password="StrongPass123!")
        victim_refresh = RefreshToken.for_user(victim)
        client = APIClient()
        client.force_authenticate(owner)
        response = client.post("/api/auth/logout/", {"refresh": str(victim_refresh)}, format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(str(RefreshToken(str(victim_refresh))["user_id"]), str(victim.pk))


class ProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="profile", email="profile@example.com", password="StrongPass123!")
        Profile.objects.create(user=self.user, display_name="Profile User")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_profile_requires_authentication(self):
        self.assertEqual(APIClient().get("/api/auth/profile/").status_code, 401)

    def test_profile_update_persists_theme_and_language(self):
        response = self.client.patch(
            "/api/auth/profile/",
            {"profile": {"theme": "light", "preferred_language": "fa", "display_name": "Ali"}},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.theme, "light")
        self.assertEqual(self.user.profile.preferred_language, "fa")
        self.assertEqual(self.user.profile.display_name, "Ali")
        self.assertIn("stats", response.data)

    def test_profile_rejects_invalid_language(self):
        response = self.client.patch(
            "/api/auth/profile/", {"profile": {"preferred_language": "de"}}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_password_change_requires_current_password(self):
        response = self.client.post(
            "/api/auth/change-password/",
            {"current_password": "wrong", "new_password": "AnotherPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        response = self.client.post(
            "/api/auth/change-password/",
            {"current_password": "StrongPass123!", "new_password": "AnotherPass123!"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("AnotherPass123!"))

    def test_password_reset_request_sends_email_without_leaking_accounts(self):
        response = self.client.post(
            "/api/auth/password-reset/", {"email": "profile@example.com"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        outbox_before = len(mail.outbox)
        unknown = self.client.post(
            "/api/auth/password-reset/", {"email": "missing@example.com"}, format="json"
        )
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(len(mail.outbox), outbox_before)

    def test_data_export_contains_user_records(self):
        from apps.problems.models import Problem

        Problem.objects.create(user=self.user, title="Exported problem")
        response = self.client.get("/api/auth/export/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["account"]["email"], "profile@example.com")
        self.assertEqual(response.data["problems"][0]["title"], "Exported problem")

    def test_account_delete_requires_password(self):
        response = self.client.delete("/api/auth/profile/", {"password": "wrong"}, format="json")
        self.assertEqual(response.status_code, 400)
        response = self.client.delete("/api/auth/profile/", {"password": "StrongPass123!"}, format="json")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
