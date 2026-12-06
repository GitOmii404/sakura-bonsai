import unittest
from datetime import datetime
from sakura_bonsai.models import BonsaiState, resolve_season, is_festive_season

class TestBonsaiModels(unittest.TestCase):

    def test_default_state(self):
        st = BonsaiState()
        self.assertEqual(st.username, "bonsai-user")
        self.assertGreaterEqual(st.contrib, 0)
        self.assertLessEqual(st.streak, st.contrib)
        self.assertIn(st.season, ["spring", "summer", "autumn", "winter"])

    def test_streak_cannot_exceed_contributions(self):
        st = BonsaiState(contrib=20, streak=100)
        self.assertEqual(st.streak, 20)

    def test_stage_names(self):
        self.assertEqual(BonsaiState(contrib=15).stage_name, "Seedling")
        self.assertEqual(BonsaiState(contrib=150).stage_name, "Sapling")
        self.assertEqual(BonsaiState(contrib=600).stage_name, "Bonsai")

    def test_season_resolution(self):
        self.assertEqual(resolve_season(datetime(2026, 4, 15)), "spring")
        self.assertEqual(resolve_season(datetime(2026, 7, 20)), "summer")
        self.assertEqual(resolve_season(datetime(2026, 10, 10)), "autumn")
        self.assertEqual(resolve_season(datetime(2026, 1, 5)), "winter")

    def test_season_calendar_boundaries(self):
        # Feb/Mar transition (including leap year Feb 29)
        self.assertEqual(resolve_season(datetime(2024, 2, 29)), "winter")
        self.assertEqual(resolve_season(datetime(2026, 2, 28)), "winter")
        self.assertEqual(resolve_season(datetime(2026, 3, 1)), "spring")
        # Spring/Summer/Autumn/Winter transitions
        self.assertEqual(resolve_season(datetime(2026, 5, 31)), "spring")
        self.assertEqual(resolve_season(datetime(2026, 6, 1)), "summer")
        self.assertEqual(resolve_season(datetime(2026, 8, 31)), "summer")
        self.assertEqual(resolve_season(datetime(2026, 9, 1)), "autumn")
        self.assertEqual(resolve_season(datetime(2026, 11, 30)), "autumn")
        self.assertEqual(resolve_season(datetime(2026, 12, 1)), "winter")

    def test_festive_detection(self):
        self.assertTrue(is_festive_season(datetime(2026, 12, 15)))
        self.assertTrue(is_festive_season(datetime(2026, 1, 3)))
        self.assertFalse(is_festive_season(datetime(2026, 6, 1)))
        # Exact holiday boundaries (Dec 1 - Jan 6)
        self.assertFalse(is_festive_season(datetime(2026, 11, 30)))
        self.assertTrue(is_festive_season(datetime(2026, 12, 1)))
        self.assertTrue(is_festive_season(datetime(2027, 1, 6)))
        self.assertFalse(is_festive_season(datetime(2027, 1, 7)))
        for non_winter in ("spring", "summer", "autumn"):
            self.assertFalse(BonsaiState(season=non_winter).festive)

if __name__ == "__main__":
    unittest.main()
