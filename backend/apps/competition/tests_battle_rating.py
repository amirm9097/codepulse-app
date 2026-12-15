from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from apps.integrations.models import PlatformAccount

from . import battles as battle_service
from .judging import JudgingError, choose_problem
from .models import Battle, CompetitionSetting, CompetitiveProfile

User = get_user_model()

CATALOG = {
    (1, "A"): {"name": "Easy", "rating": 800},
    (2, "A"): {"name": "Medium", "rating": 1400},
    (3, "A"): {"name": "Target", "rating": 1800},
    (4, "A"): {"name": "Hard", "rating": 2400},
    (5, "A"): {"name": "Extreme", "rating": 3200},
}


class ChooseProblemRatingTests(TestCase):
    @patch("apps.competition.judging.fetch_problem_catalog", return_value=CATALOG)
    def test_bounds_are_respected(self, _catalog):
        picked = choose_problem(2500, min_rating=800, max_rating=2000, spread=1000)
        self.assertEqual(picked[0]["rating"], 1800)

    @patch("apps.competition.judging.fetch_problem_catalog", return_value=CATALOG)
    def test_spread_limits_the_gap(self, _catalog):
        with self.assertRaises(JudgingError):
            choose_problem(1600, spread=50)

    @patch("apps.competition.judging.fetch_problem_catalog", return_value=CATALOG)
    def test_selection_is_deterministic(self, _catalog):
        first = choose_problem(1500, min_rating=800, max_rating=2000, spread=700)
        second = choose_problem(1500, min_rating=800, max_rating=2000, spread=700)
        self.assertEqual(first[0]["external_id"], second[0]["external_id"])
        self.assertEqual(first[0]["rating"], 1400)


class CompetitionSettingValidationTests(TestCase):
    def test_min_must_not_exceed_max(self):
        setting = CompetitionSetting(battle_rating_min=2000, battle_rating_max=1800)
        with self.assertRaises(ValidationError):
            setting.full_clean()

    def test_fixed_rating_must_be_inside_range(self):
        setting = CompetitionSetting(
            battle_rating_mode=CompetitionSetting.BattleRatingMode.FIXED,
            battle_rating=2500,
            battle_rating_min=800,
            battle_rating_max=2000,
        )
        with self.assertRaises(ValidationError):
            setting.full_clean()

    def test_default_settings_are_valid(self):
        CompetitionSetting().full_clean()


class BattleRatingSettingTests(TestCase):
    def setUp(self):
        self.one = User.objects.create_user(username="brone", email="brone@example.com", password="StrongPass123!")
        self.two = User.objects.create_user(username="brtwo", email="brtwo@example.com", password="StrongPass123!")
        for user, handle in ((self.one, "br_one"), (self.two, "br_two")):
            PlatformAccount.objects.create(
                user=user, platform="codeforces", handle=handle, status="connected",
                metadata={"verified_at": timezone.now().isoformat()},
            )
            CompetitiveProfile.objects.create(user=user, rating=1200)

    @patch(
        "apps.competition.battles.choose_problem",
        return_value=[{
            "external_id": "3A", "title": "Target", "url": "https://codeforces.com/contest/3/problem/A",
            "rating": 1800, "topics": ["dp"],
        }],
    )
    def test_fixed_rating_mode_uses_admin_values(self, choose):
        setting = CompetitionSetting.load()
        setting.battle_rating_mode = CompetitionSetting.BattleRatingMode.FIXED
        setting.battle_rating = 1800
        setting.battle_rating_min = 1000
        setting.battle_rating_max = 2000
        setting.battle_rating_spread = 150
        setting.save()

        battle = Battle.objects.create(player1=self.one, player2=self.two, status=Battle.Status.READY)
        battle_service._start(battle)

        choose.assert_called_once()
        args, kwargs = choose.call_args
        self.assertEqual(args[0], 1800)
        self.assertEqual(kwargs["min_rating"], 1000)
        self.assertEqual(kwargs["max_rating"], 2000)
        self.assertEqual(kwargs["spread"], 150)
        battle.refresh_from_db()
        self.assertEqual(battle.problem_external_id, "3A")

    @patch(
        "apps.competition.battles.choose_problem",
        return_value=[{
            "external_id": "2A", "title": "Medium", "url": "https://codeforces.com/contest/2/problem/A",
            "rating": 1400, "topics": ["math"],
        }],
    )
    def test_auto_mode_uses_average_rating_and_range(self, choose):
        CompetitiveProfile.objects.filter(user=self.one).update(rating=1600)
        CompetitiveProfile.objects.filter(user=self.two).update(rating=1200)
        setting = CompetitionSetting.load()
        setting.battle_rating_mode = CompetitionSetting.BattleRatingMode.AUTO
        setting.battle_rating_min = 800
        setting.battle_rating_max = 1500
        setting.battle_rating_spread = 300
        setting.save()

        battle = Battle.objects.create(player1=self.one, player2=self.two, status=Battle.Status.READY)
        battle_service._start(battle)

        args, kwargs = choose.call_args
        # Average 1400 stays inside 800-1500.
        self.assertEqual(args[0], 1400)
        self.assertEqual(kwargs["max_rating"], 1500)

    @patch(
        "apps.competition.battles.choose_problem",
        return_value=[{
            "external_id": "1A", "title": "Easy", "url": "https://codeforces.com/contest/1/problem/A",
            "rating": 800, "topics": ["implementation"],
        }],
    )
    def test_auto_mode_clamps_to_admin_range(self, choose):
        CompetitiveProfile.objects.filter(user=self.one).update(rating=1500)
        CompetitiveProfile.objects.filter(user=self.two).update(rating=1500)
        setting = CompetitionSetting.load()
        setting.battle_rating_mode = CompetitionSetting.BattleRatingMode.AUTO
        setting.battle_rating_min = 800
        setting.battle_rating_max = 1200
        setting.save()

        battle = Battle.objects.create(player1=self.one, player2=self.two, status=Battle.Status.READY)
        battle_service._start(battle)

        args, _kwargs = choose.call_args
        self.assertEqual(args[0], 1200)
