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

    def test_first_superuser_is_owner_and_next_superuser_is_admin(self):
        self.assertEqual(self.admin.role, User.Role.OWNER)
        self.assertTrue(self.admin.is_owner)
        second = User.objects.create_superuser(
            username="admin2", email="admin2@example.com", password="Admin2Pass12345!"
        )
        self.assertEqual(second.role, User.Role.ADMIN)
        self.assertFalse(second.is_owner)
        client = self.client_class()
        client.force_login(second)
        self.assertEqual(client.get(f"{ADMIN_PATH}/").status_code, 200)
        self.assertNotContains(client.get(f"{ADMIN_PATH}/"), "Create admin")
        self.assertEqual(client.get(f"{ADMIN_PATH}/codepulse/create-admin/").status_code, 403)

    def test_owner_can_create_admin_from_control_center(self):
        client = self.client_class()
        client.force_login(self.admin)
        response = client.post(
            f"{ADMIN_PATH}/codepulse/create-admin/",
            {
                "email": "newadmin@example.com",
                "username": "newadmin",
                "password1": "NewAdminPass12345!",
                "password2": "NewAdminPass12345!",
            },
        )
        self.assertEqual(response.status_code, 302)
        created = User.objects.get(email="newadmin@example.com")
        self.assertEqual(created.role, User.Role.ADMIN)
        self.assertTrue(created.is_staff)
        self.assertTrue(created.is_superuser)
        self.assertTrue(created.is_active)
        admin_client = self.client_class()
        admin_client.force_login(created)
        self.assertEqual(admin_client.get(f"{ADMIN_PATH}/").status_code, 200)

    def test_owner_create_admin_form_rejects_duplicate_email_and_weak_password(self):
        client = self.client_class()
        client.force_login(self.admin)
        response = client.post(
            f"{ADMIN_PATH}/codepulse/create-admin/",
            {
                "email": self.admin.email,
                "username": "another",
                "password1": "12345678",
                "password2": "12345678",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "An account with this email already exists.")

    def test_admin_cannot_change_ban_or_delete_owner(self):
        admin = User.objects.create_superuser(
            username="admin2", email="admin2@example.com", password="Admin2Pass12345!"
        )
        self.assertEqual(admin.role, User.Role.ADMIN)
        client = self.client_class()
        client.force_login(admin)

        change_url = f"{ADMIN_PATH}/accounts/user/{self.admin.pk}/change/"
        response = client.post(
            change_url,
            {
                "email": self.admin.email,
                "username": self.admin.username,
                "role": "member",
                "is_active": "on",
                "is_staff": "on",
                "is_superuser": "on",
            },
        )
        self.assertEqual(response.status_code, 403)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, User.Role.OWNER)
        self.assertTrue(self.admin.is_active)
        self.assertTrue(self.admin.is_superuser)

        delete_url = f"{ADMIN_PATH}/accounts/user/{self.admin.pk}/delete/"
        self.assertEqual(client.get(delete_url).status_code, 403)

        ban = client.post(
            f"{ADMIN_PATH}/accounts/user/",
            {
                "action": "ban_users",
                "_selected_action": [self.admin.pk],
                "select_across": "0",
                "index": "0",
            },
        )
        self.assertEqual(ban.status_code, 302)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

        delete = client.post(
            f"{ADMIN_PATH}/accounts/user/",
            {
                "action": "delete_selected",
                "_selected_action": [self.admin.pk],
                "select_across": "0",
                "index": "0",
                "post": "yes",
            },
        )
        self.assertEqual(delete.status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.admin.pk, role=User.Role.OWNER).exists())
