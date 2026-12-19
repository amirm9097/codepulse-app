from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.contests.models import Contest
from apps.core.models import SiteModule
from apps.goals.models import Goal
from apps.problems.models import Problem

User = get_user_model()


class SiteModuleAccessTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="moduleuser",
            email="moduleuser@example.com",
            password="StrongPass12345!",
        )
        self.problem = Problem.objects.create(user=self.user, title="DP basics")
        self.goal = Goal.objects.create(user=self.user, title="Solve DP goal", target_value=5)
        self.contest = Contest.objects.create(
            user=self.user, name="DP round", start_at="2026-01-01T10:00:00Z"
        )
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_modules_endpoint_lists_all_sections_enabled_by_default(self):
        response = self.client.get("/api/modules/")
        self.assertEqual(response.status_code, 200)
        modules = {row["key"]: row for row in response.data["modules"]}
        self.assertEqual(len(modules), len(SiteModule.objects.all()))
        self.assertIn("battles", modules)
        self.assertIn("tournaments", modules)
        self.assertIn("notifications", modules)
        self.assertTrue(all(row["enabled"] for row in modules.values()))

    def test_disabled_section_blocks_its_api_and_returns_message(self):
        module = SiteModule.objects.get(key="battles")
        module.is_enabled = False
        module.disabled_message = "Battles are under maintenance."
        module.save()

        response = self.client.get("/api/battles/")
        self.assertEqual(response.status_code, 403)
        payload = response.json()
        self.assertEqual(payload["code"], "module_disabled")
        self.assertEqual(payload["module"], "battles")
        self.assertEqual(payload["detail"], "Battles are under maintenance.")

        self.assertEqual(self.client.get("/api/problems/").status_code, 200)
        self.assertEqual(self.client.get("/api/auth/profile/").status_code, 200)
        self.assertEqual(self.client.get("/api/health/").status_code, 200)

        modules = {row["key"]: row for row in self.client.get("/api/modules/").data["modules"]}
        self.assertFalse(modules["battles"]["enabled"])

        module.is_enabled = True
        module.save()
        self.assertEqual(self.client.get("/api/battles/").status_code, 200)

    def test_disabled_module_blocks_all_prefix_routes(self):
        cases = {
            "teams": "/api/team-competitions/",
            "tournaments": "/api/trophies/",
            "daily": "/api/plan/",
            "notifications": "/api/notifications/unread_count/",
            "integrations": "/api/integrations/",
            "contests": "/api/rating-history/",
        }
        for key, path in cases.items():
            with self.subTest(key=key, path=path):
                SiteModule.objects.filter(key=key).update(is_enabled=False)
                response = self.client.get(path)
                self.assertEqual(response.status_code, 403)
                self.assertEqual(response.json()["module"], key)
                SiteModule.objects.filter(key=key).update(is_enabled=True)

    def test_search_skips_disabled_modules(self):
        SiteModule.objects.filter(key="goals").update(is_enabled=False)
        response = self.client.get("/api/search/", {"q": "DP"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["problems"]), 1)
        self.assertEqual(response.data["goals"], [])
        self.assertEqual(len(response.data["contests"]), 1)

        SiteModule.objects.filter(key="problems").update(is_enabled=False)
        SiteModule.objects.filter(key="contests").update(is_enabled=False)
        response = self.client.get("/api/search/", {"q": "DP"})
        self.assertEqual(response.data["problems"], [])
        self.assertEqual(response.data["contests"], [])

    def test_admin_can_disable_and_enable_sections(self):
        admin = User.objects.create_superuser(
            username="moduleadmin",
            email="moduleadmin@example.com",
            password="StrongPass12345!",
        )
        client = APIClient()
        client.force_login(admin)
        changelist = reverse("admin:core_sitemodule_changelist")
        self.assertEqual(client.get(changelist).status_code, 200)
        module = SiteModule.objects.get(key="battles")

        disable = client.post(
            changelist,
            {
                "action": "disable_modules",
                "_selected_action": [module.pk],
                "select_across": "0",
                "index": "0",
            },
        )
        self.assertEqual(disable.status_code, 302)
        module.refresh_from_db()
        self.assertFalse(module.is_enabled)
        self.assertEqual(self.client.get("/api/battles/").status_code, 403)

        enable = client.post(
            changelist,
            {
                "action": "enable_modules",
                "_selected_action": [module.pk],
                "select_across": "0",
                "index": "0",
            },
        )
        self.assertEqual(enable.status_code, 302)
        module.refresh_from_db()
        self.assertTrue(module.is_enabled)
        self.assertEqual(self.client.get("/api/battles/").status_code, 200)

    def test_admin_changelist_shows_toggle_column(self):
        admin = User.objects.create_superuser(
            username="inlineadmin",
            email="inlineadmin@example.com",
            password="StrongPass12345!",
        )
        client = APIClient()
        client.force_login(admin)
        response = client.get(reverse("admin:core_sitemodule_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Website sections")
        self.assertContains(response, "Battles and matchmaking")
        self.assertContains(response, "is_enabled", html=False)
