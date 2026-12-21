from datetime import timedelta

from django.contrib import admin as django_admin
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Profile
from apps.competition.models import Battle, Tournament, TournamentRegistration, Trophy
from apps.contests.models import Contest, RatingHistory
from apps.core.admin_sections import ALL_SECTION_KEYS, MODEL_SECTIONS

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
                "sections": ["email", "website"],
            },
        )
        self.assertEqual(response.status_code, 302)
        created = User.objects.get(email="newadmin@example.com")
        self.assertEqual(created.role, User.Role.ADMIN)
        self.assertTrue(created.is_staff)
        self.assertTrue(created.is_superuser)
        self.assertTrue(created.is_active)
        self.assertEqual(created.admin_sections, ["email", "website"])
        admin_client = self.client_class()
        admin_client.force_login(created)
        self.assertEqual(admin_client.get(f"{ADMIN_PATH}/").status_code, 200)
        self.assertEqual(admin_client.get(f"{ADMIN_PATH}/codepulse/email/").status_code, 200)
        self.assertEqual(
            admin_client.get(f"{ADMIN_PATH}/codepulse/random-competition/").status_code, 403
        )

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
        admin.admin_sections = ["people"]
        admin.save(update_fields=["admin_sections"])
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


class AdminSectionAccessTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_superuser(
            username="owner", email="owner@example.com", password="OwnerPass12345!"
        )
        self.assertEqual(self.owner.role, User.Role.OWNER)
        self.admin = User.objects.create_superuser(
            username="limitedadmin", email="limitedadmin@example.com", password="AdminPass12345!"
        )
        self.admin.admin_sections = ["people", "competition_history"]
        self.admin.save(update_fields=["admin_sections"])
        self.owner_client = self.client_class()
        self.owner_client.force_login(self.owner)
        self.admin_client = self.client_class()
        self.admin_client.force_login(self.admin)

    def test_section_map_covers_all_registered_admin_models(self):
        registered = {f"{model._meta.app_label}.{model._meta.model_name}" for model in django_admin.site._registry}
        self.assertEqual(registered - set(MODEL_SECTIONS), set())
        self.assertEqual(set(MODEL_SECTIONS) - registered, set())
        for section in MODEL_SECTIONS.values():
            self.assertIn(section, ALL_SECTION_KEYS)

    def test_owner_can_set_admin_sections_and_invalid_keys_are_ignored(self):
        response = self.owner_client.post(
            f"{ADMIN_PATH}/codepulse/admin-access/",
            {
                "user_id": self.admin.pk,
                "sections": ["competition", "player_history", "not-a-section"],
            },
        )
        self.assertEqual(response.status_code, 302)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.admin_sections, ["competition", "player_history"])
        page = self.owner_client.get(f"{ADMIN_PATH}/codepulse/admin-access/")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, self.admin.email)

    def test_admin_access_page_rejects_invalid_targets(self):
        bad_text = self.owner_client.post(
            f"{ADMIN_PATH}/codepulse/admin-access/",
            {"user_id": "not-a-number", "sections": ["people"]},
        )
        self.assertEqual(bad_text.status_code, 404)
        owner_target = self.owner_client.post(
            f"{ADMIN_PATH}/codepulse/admin-access/",
            {"user_id": self.owner.pk, "sections": ["people"]},
        )
        self.assertEqual(owner_target.status_code, 404)

    def test_restricted_admin_sees_only_granted_pages_and_direct_urls_are_blocked(self):
        dashboard = self.admin_client.get(f"{ADMIN_PATH}/")
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, "Competition history")
        self.assertNotContains(dashboard, "Random competition")
        self.assertNotContains(dashboard, "Send email / notice")

        allowed = [
            f"{ADMIN_PATH}/accounts/user/",
            f"{ADMIN_PATH}/codepulse/competition-history/",
        ]
        blocked = [
            f"{ADMIN_PATH}/competition/competitionsetting/",
            f"{ADMIN_PATH}/competition/battle/",
            f"{ADMIN_PATH}/contests/contest/",
            f"{ADMIN_PATH}/codepulse/random-competition/",
            f"{ADMIN_PATH}/codepulse/player-history/",
            f"{ADMIN_PATH}/codepulse/email/",
            f"{ADMIN_PATH}/codepulse/admin-access/",
            f"{ADMIN_PATH}/codepulse/create-admin/",
            f"{ADMIN_PATH}/notifications/notification/",
        ]
        for url in allowed:
            with self.subTest(allowed=url):
                self.assertEqual(self.admin_client.get(url).status_code, 200)
        for url in blocked:
            with self.subTest(blocked=url):
                self.assertEqual(self.admin_client.get(url).status_code, 403)

    def test_admin_cannot_grant_itself_access(self):
        response = self.admin_client.post(
            f"{ADMIN_PATH}/codepulse/admin-access/",
            {"user_id": self.admin.pk, "sections": ALL_SECTION_KEYS},
        )
        self.assertEqual(response.status_code, 403)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.admin_sections, ["people", "competition_history"])

    def test_owner_cannot_open_admin_only_pages_as_admin_and_owner_can(self):
        self.assertEqual(self.admin_client.get(f"{ADMIN_PATH}/codepulse/admin-access/").status_code, 403)
        self.assertEqual(self.admin_client.get(f"{ADMIN_PATH}/codepulse/create-admin/").status_code, 403)
        self.assertEqual(self.owner_client.get(f"{ADMIN_PATH}/codepulse/admin-access/").status_code, 200)
        self.assertEqual(self.owner_client.get(f"{ADMIN_PATH}/codepulse/create-admin/").status_code, 200)

    def test_admin_cannot_edit_delete_or_ban_another_admin_or_owner_profile(self):
        other = User.objects.create_superuser(
            username="otheradmin", email="otheradmin@example.com", password="OtherPass12345!"
        )
        self.assertEqual(other.role, User.Role.ADMIN)
        change_url = f"{ADMIN_PATH}/accounts/user/{other.pk}/change/"
        self.assertEqual(self.admin_client.get(change_url).status_code, 403)
        self.assertEqual(self.admin_client.get(f"{ADMIN_PATH}/accounts/user/{other.pk}/delete/").status_code, 403)
        self.assertEqual(
            self.admin_client.get(f"{ADMIN_PATH}/accounts/user/{self.owner.pk}/change/").status_code, 403
        )
        ban = self.admin_client.post(
            f"{ADMIN_PATH}/accounts/user/",
            {
                "action": "ban_users",
                "_selected_action": [other.pk, self.owner.pk],
                "select_across": "0",
                "index": "0",
            },
        )
        self.assertEqual(ban.status_code, 302)
        other.refresh_from_db()
        self.owner.refresh_from_db()
        self.assertTrue(other.is_active)
        self.assertTrue(self.owner.is_active)

        owner_profile, _ = Profile.objects.get_or_create(user=self.owner)
        other_profile, _ = Profile.objects.get_or_create(user=other)
        for profile in (owner_profile, other_profile):
            with self.subTest(profile=profile.pk):
                self.assertEqual(
                    self.admin_client.get(f"{ADMIN_PATH}/accounts/profile/{profile.pk}/change/").status_code,
                    403,
                )
                self.assertEqual(
                    self.admin_client.get(f"{ADMIN_PATH}/accounts/profile/{profile.pk}/delete/").status_code,
                    403,
                )
        delete_profiles = self.admin_client.post(
            f"{ADMIN_PATH}/accounts/profile/",
            {
                "action": "delete_selected",
                "_selected_action": [owner_profile.pk, other_profile.pk],
                "select_across": "0",
                "index": "0",
                "post": "yes",
            },
        )
        self.assertEqual(delete_profiles.status_code, 403)
        self.assertTrue(Profile.objects.filter(pk=owner_profile.pk).exists())
        self.assertTrue(Profile.objects.filter(pk=other_profile.pk).exists())

    def test_competition_history_edit_validation_and_delete(self):
        now = timezone.now()
        tournament = Tournament.objects.create(
            name="History Cup",
            slug="history-cup",
            status=Tournament.Status.REGISTRATION,
            registration_deadline=now + timedelta(days=1),
            starts_at=now + timedelta(days=2),
            created_by=self.owner,
        )
        listing = self.admin_client.get(f"{ADMIN_PATH}/codepulse/competition-history/")
        self.assertEqual(listing.status_code, 200)
        self.assertContains(listing, "History Cup")

        edit_url = f"{ADMIN_PATH}/codepulse/competition-history/{tournament.pk}/edit/"
        payload = {
            "action": "save",
            "name": "History Cup Renamed",
            "description": "Updated description",
            "format": Tournament.Format.STANDARD,
            "status": Tournament.Status.DRAFT,
            "max_players": 16,
            "qualification_rounds": 2,
            "qualifiers": 4,
            "round_minutes": 30,
            "current_round": 1,
            "starts_at": (now + timedelta(days=3)).strftime("%Y-%m-%dT%H:%M"),
            "registration_deadline": (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
        }
        response = self.admin_client.post(edit_url, payload)
        self.assertEqual(response.status_code, 302)
        tournament.refresh_from_db()
        self.assertEqual(tournament.name, "History Cup Renamed")
        self.assertEqual(tournament.status, Tournament.Status.DRAFT)
        self.assertEqual(tournament.max_players, 16)

        invalid = dict(payload, qualifiers=3, name="Must Not Save")
        response = self.admin_client.post(edit_url, invalid)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Standard tournaments need 2, 4, or 8 qualifiers.")
        tournament.refresh_from_db()
        self.assertEqual(tournament.name, "History Cup Renamed")

        response = self.admin_client.post(edit_url, {"action": "delete"})
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Tournament.objects.filter(pk=tournament.pk).exists())

    def test_player_history_deletion_counts_and_active_tournament_block(self):
        self.admin.admin_sections = ["player_history"]
        self.admin.save(update_fields=["admin_sections"])
        player = User.objects.create_user(
            username="historyplayer", email="historyplayer@example.com", password="PlayerPass12345!"
        )
        opponent = User.objects.create_user(
            username="historyopponent", email="historyopponent@example.com", password="OppPass12345!"
        )
        Battle.objects.create(player1=player, player2=opponent, status=Battle.Status.FINISHED)
        finished = Tournament.objects.create(
            name="Finished Cup",
            slug="finished-cup",
            status=Tournament.Status.FINISHED,
            registration_deadline=timezone.now() - timedelta(days=2),
            starts_at=timezone.now() - timedelta(days=1),
        )
        TournamentRegistration.objects.create(tournament=finished, user=player)
        Trophy.objects.create(tournament=finished, user=player, kind=Trophy.Kind.DIAMOND, placement=1)
        Contest.objects.create(
            user=player,
            name="Contest One",
            start_at=timezone.now() - timedelta(days=3),
            status=Contest.Status.COMPLETED,
        )
        RatingHistory.objects.create(
            user=player,
            platform="codeforces",
            rating=1400,
            recorded_at=timezone.now() - timedelta(days=3),
        )

        page = self.admin_client.get(f"{ADMIN_PATH}/codepulse/player-history/?user={player.pk}")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, player.email)
        self.assertEqual(
            self.admin_client.get(f"{ADMIN_PATH}/codepulse/player-history/?user=bad").status_code, 404
        )
        self.assertEqual(
            self.admin_client.post(
                f"{ADMIN_PATH}/codepulse/player-history/", {"user_id": "bad", "action": "all"}
            ).status_code,
            404,
        )

        active = Tournament.objects.create(
            name="Active Cup",
            slug="active-cup",
            status=Tournament.Status.REGISTRATION,
            registration_deadline=timezone.now() + timedelta(days=1),
            starts_at=timezone.now() + timedelta(days=2),
        )
        TournamentRegistration.objects.create(tournament=active, user=player)
        response = self.admin_client.post(
            f"{ADMIN_PATH}/codepulse/player-history/",
            {"user_id": player.pk, "action": "tournaments"},
            follow=True,
        )
        self.assertContains(response, "active tournament")
        self.assertTrue(TournamentRegistration.objects.filter(tournament=active, user=player).exists())

        active.status = Tournament.Status.FINISHED
        active.save(update_fields=["status"])
        response = self.admin_client.post(
            f"{ADMIN_PATH}/codepulse/player-history/",
            {"user_id": player.pk, "action": "all"},
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Battle.objects.filter(player1=player).exists())
        self.assertFalse(TournamentRegistration.objects.filter(user=player).exists())
        self.assertFalse(Trophy.objects.filter(user=player).exists())
        self.assertFalse(Contest.objects.filter(user=player).exists())
        self.assertFalse(RatingHistory.objects.filter(user=player).exists())

    def test_non_owner_cannot_delete_owner_history(self):
        self.admin.admin_sections = ["player_history"]
        self.admin.save(update_fields=["admin_sections"])
        opponent = User.objects.create_user(
            username="owneropponent", email="owneropponent@example.com", password="OppPass12345!"
        )
        Battle.objects.create(player1=self.owner, player2=opponent, status=Battle.Status.FINISHED)
        response = self.admin_client.post(
            f"{ADMIN_PATH}/codepulse/player-history/",
            {"user_id": self.owner.pk, "action": "all"},
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Battle.objects.filter(player1=self.owner).exists())
        page = self.admin_client.get(f"{ADMIN_PATH}/codepulse/player-history/?user={self.owner.pk}")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Only the Owner can delete the Owner's history.")

    def test_sidebar_has_no_owner_only_links_for_admin(self):
        dashboard = self.admin_client.get(f"{ADMIN_PATH}/")
        self.assertNotContains(dashboard, f"{ADMIN_PATH}/codepulse/admin-access/")
        self.assertNotContains(dashboard, f"{ADMIN_PATH}/codepulse/create-admin/")
        self.assertNotContains(dashboard, f"{ADMIN_PATH}/competition/battle/")

    def test_blocked_edit_url_and_missing_csrf_token_are_rejected(self):
        now = timezone.now()
        tournament = Tournament.objects.create(
            name="Guarded Cup",
            slug="guarded-cup",
            registration_deadline=now + timedelta(days=1),
            starts_at=now + timedelta(days=2),
        )
        self.admin.admin_sections = ["people"]
        self.admin.save(update_fields=["admin_sections"])
        edit_url = f"{ADMIN_PATH}/codepulse/competition-history/{tournament.pk}/edit/"
        self.assertEqual(self.admin_client.get(edit_url).status_code, 403)
        self.assertEqual(
            self.admin_client.post(edit_url, {"action": "delete"}).status_code, 403
        )
        self.assertTrue(Tournament.objects.filter(pk=tournament.pk).exists())

        csrf_client = self.client_class(enforce_csrf_checks=True)
        csrf_client.force_login(self.owner)
        response = csrf_client.post(
            f"{ADMIN_PATH}/codepulse/admin-access/",
            {"user_id": self.admin.pk, "sections": ["people"]},
        )
        self.assertEqual(response.status_code, 403)


class AdminUiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_superuser(
            username="uiowner", email="uiowner@example.com", password="OwnerPass12345!"
        )
        self.client.force_login(self.owner)

    def tearDown(self):
        cache.clear()

    def test_dashboard_charts_use_real_database_counts(self):
        now = timezone.now()
        Tournament.objects.create(
            name="Chart Draft",
            slug="chart-draft",
            status=Tournament.Status.DRAFT,
            registration_deadline=now + timedelta(days=1),
            starts_at=now + timedelta(days=2),
        )
        Tournament.objects.create(
            name="Chart Finished",
            slug="chart-finished",
            status=Tournament.Status.FINISHED,
            registration_deadline=now - timedelta(days=2),
            starts_at=now - timedelta(days=1),
        )
        response = self.client.get(f"{ADMIN_PATH}/")
        self.assertEqual(response.status_code, 200)
        charts = response.context["cp_charts"]
        self.assertEqual(charts["tournaments"]["total"], Tournament.objects.count())
        self.assertEqual(charts["tournaments"]["total"], 2)
        rows = {row["key"]: row["count"] for row in charts["tournaments"]["rows"]}
        self.assertEqual(rows[Tournament.Status.DRAFT], 1)
        self.assertEqual(rows[Tournament.Status.FINISHED], 1)
        self.assertEqual(sum(rows.values()), 2)
        self.assertEqual(charts["users"]["total"], User.objects.count())
        self.assertEqual(
            sum(row["count"] for row in charts["users"]["rows"]),
            User.objects.count(),
        )
        self.assertContains(response, "cp-charts-grid")
        self.assertContains(response, "cp-segment-bar")
        self.assertContains(response, "cp-bars")
        self.assertContains(response, 'data-cp-sidebar-collapse')

    def test_default_color_theme_is_dark_for_a_new_browser_session(self):
        client = self.client_class()
        client.force_login(self.owner)
        response = client.get(f"{ADMIN_PATH}/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'localStorage.setItem("theme", "dark")')
        self.assertContains(response, "data-theme")

    def test_persian_language_switch_sets_rtl_and_translates_custom_ui(self):
        response = self.client.post(
            "/i18n/setlang/", {"language": "fa", "next": f"{ADMIN_PATH}/"}
        )
        self.assertEqual(response.status_code, 302)
        dashboard = self.client.get(f"{ADMIN_PATH}/")
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, '<html lang="fa" dir="rtl">', html=False)
        self.assertContains(dashboard, "نمای کلی")
        self.assertContains(dashboard, "دسترسی ادمین‌ها")
        self.assertContains(dashboard, "جستجوی کاربران")
        self.assertContains(dashboard, 'dir="rtl"')

        changelist = self.client.get(f"{ADMIN_PATH}/accounts/user/")
        self.assertEqual(changelist.status_code, 200)
        self.assertContains(changelist, '<html lang="fa" dir="rtl">', html=False)

        self.client.post("/i18n/setlang/", {"language": "en", "next": f"{ADMIN_PATH}/"})
        english = self.client.get(f"{ADMIN_PATH}/")
        self.assertContains(english, '<html lang="en" dir="ltr">', html=False)
        self.assertContains(english, "Overview")

    def test_competition_history_pagination_preserves_filters(self):
        now = timezone.now()
        Tournament.objects.bulk_create([
            Tournament(
                name=f"Paged Cup {index:02d}",
                slug=f"paged-cup-{index:02d}",
                status=Tournament.Status.DRAFT,
                registration_deadline=now + timedelta(days=1),
                starts_at=now + timedelta(days=2 + index),
            )
            for index in range(1, 28)
        ])
        url = f"{ADMIN_PATH}/codepulse/competition-history/"
        first = self.client.get(url)
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.context["page_obj"].number, 1)
        self.assertEqual(first.context["total_count"], 27)
        self.assertEqual(len(first.context["tournaments"]), 25)
        self.assertContains(first, "?page=2")
        self.assertContains(first, "Page 1 of 2")

        second = self.client.get(url, {"page": 2})
        self.assertEqual(second.context["page_obj"].number, 2)
        self.assertEqual(len(second.context["tournaments"]), 2)
        self.assertContains(second, "Page 2 of 2")

        filtered = self.client.get(url, {"q": "Paged Cup 27", "status": "draft"})
        self.assertEqual(filtered.context["total_count"], 1)
        self.assertEqual(filtered.context["page_obj"].paginator.num_pages, 1)
        self.assertNotContains(filtered, "cp-pagination")
        self.assertContains(filtered, "Paged Cup 27")

    def test_player_history_pages_pick_list_and_assets_exist(self):
        User.objects.bulk_create([
            User(username=f"pagedplayer{index}", email=f"pagedplayer{index:02d}@example.com")
            for index in range(1, 30)
        ])
        url = f"{ADMIN_PATH}/codepulse/player-history/"
        first = self.client.get(url)
        self.assertEqual(first.status_code, 200)
        page = first.context["players_page"]
        self.assertEqual(page.number, 1)
        self.assertEqual(page.paginator.count, User.objects.count())
        self.assertEqual(len(first.context["players"]), 25)
        self.assertContains(first, "?page=2")

        second = self.client.get(url, {"page": 2})
        self.assertEqual(second.context["players_page"].number, 2)
        self.assertGreaterEqual(len(second.context["players"]), 1)

    def test_design_system_assets_and_shared_layout_markup(self):
        from django.contrib.staticfiles import finders

        for asset in (
            "admin/css/codepulse-admin.css",
            "admin/js/codepulse-admin.js",
            "admin/img/codepulse-logo.svg",
            "admin/fonts/inter-latin-wght-normal.woff2",
            "admin/fonts/vazirmatn-arabic-wght-normal.woff2",
        ):
            self.assertIsNotNone(finders.find(asset), asset)

        css_path = finders.find("admin/css/codepulse-admin.css")
        with open(css_path, encoding="utf-8") as css_file:
            css = css_file.read()
        for token in ("--cp-primary", "--cp-danger", "--cp-info", "--cp-warning", "html[data-theme=\"light\"]"):
            self.assertIn(token, css)
        self.assertIn("@font-face", css)
        self.assertIn("@media (max-width: 760px)", css)

        response = self.client.get(f"{ADMIN_PATH}/")
        self.assertContains(response, 'class="cp-sidebar"')
        self.assertContains(response, 'data-cp-menu-toggle')
        self.assertContains(response, 'name="language"')
        self.assertContains(response, "codepulse-admin")
        self.assertContains(response, "?v=4")
        self.assertContains(response, "?v=19")

        login = self.client_class().get(f"{ADMIN_PATH}/login/")
        self.assertEqual(login.status_code, 200)
        self.assertContains(login, "cp-login-card")
        self.assertContains(login, 'name="username"')
        self.assertContains(login, 'name="password"')
