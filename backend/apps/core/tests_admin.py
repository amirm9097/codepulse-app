from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase

User = get_user_model()

ADMIN_PATH = "/control-panel"


class AdminAccessTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser(
            username="admin", email="admin@example.com", password="AdminPass12345!"
        )

    def tearDown(self):
        cache.clear()

    def test_superuser_can_sign_in_and_open_the_control_center(self):
        client = self.client_class()
        response = client.post(
            f"{ADMIN_PATH}/login/", {"username": self.admin.email, "password": "AdminPass12345!"}
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(client.get(f"{ADMIN_PATH}/").status_code, 200)
        self.assertEqual(client.get(f"{ADMIN_PATH}/accounts/user/").status_code, 200)

    def test_regular_and_staff_users_cannot_open_the_control_center(self):
        staff = User.objects.create_user(
            username="staff", email="staff@example.com", password="StaffPass12345!", is_staff=True
        )
        regular = User.objects.create_user(
            username="regular", email="regular@example.com", password="RegularPass12345!"
        )
        for user in (regular, staff):
            with self.subTest(user=user.email):
                client = self.client_class()
                client.force_login(user)
                response = client.get(f"{ADMIN_PATH}/")
                self.assertEqual(response.status_code, 302)
                self.assertIn("/login/", response["Location"])
        self.assertEqual(self.client_class().get(f"{ADMIN_PATH}/").status_code, 302)

    def test_sign_in_is_locked_after_repeated_failures(self):
        client = self.client_class()
        for _ in range(5):
            response = client.post(
                f"{ADMIN_PATH}/login/", {"username": self.admin.email, "password": "wrong-password"}
            )
            self.assertEqual(response.status_code, 200)
        blocked = client.post(
            f"{ADMIN_PATH}/login/", {"username": self.admin.email, "password": "AdminPass12345!"}
        )
        self.assertEqual(blocked.status_code, 429)

    def test_public_api_still_serves_regular_users(self):
        response = self.client.get("/api/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/admin/").status_code, 404)
