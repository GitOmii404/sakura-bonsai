import unittest
from datetime import datetime, timezone
from sakura_bonsai.collector import GitHubCollector

class TestGitHubCollector(unittest.TestCase):

    def test_mock_stats(self):
        collector = GitHubCollector()
        stats = collector._mock_stats("octocat")
        self.assertEqual(stats["username"], "octocat")
        self.assertGreaterEqual(stats["contrib"], 0)
        self.assertGreaterEqual(stats["streak"], 0)
        self.assertIn("languages", stats)

    def test_streak_calculation(self):
        collector = GitHubCollector()
        days = [
            ("2026-11-20", 3),
            ("2026-11-21", 5),
            ("2026-11-22", 0),
            ("2026-11-23", 2),
            ("2026-11-24", 4),
        ]
        # Reference date is same day as last active day (2026-11-24)
        ref_date = datetime(2026, 11, 24, tzinfo=timezone.utc)
        streak, inactive = collector._calculate_streak_and_inactivity(days, reference_date=ref_date)
        self.assertEqual(streak, 2)
        self.assertEqual(inactive, 0)

if __name__ == "__main__":
    unittest.main()
