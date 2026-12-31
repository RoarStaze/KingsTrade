import unittest
from datetime import timedelta
from king_pooled_joint import stamp
from king_weekly_joint import week, training_sets, coverage_ok

class WeeklyTests(unittest.TestCase):
    def test_utc_calendar_cutoff(self):
        monday=stamp('2026-08-03').timestamp()
        self.assertEqual(week(monday),monday)
        self.assertEqual(week(monday-1),monday-7*86400)
        self.assertEqual(week(monday+6*86400+86399),monday)
    def test_training_is_causal_and_recency_exact(self):
        w=stamp('2026-08-03').timestamp()
        rows=[dict(close=w-61*86400,receipt=w-61*86400+1),
              dict(close=w-60*86400,receipt=w-60*86400+1),
              dict(close=w-7200,receipt=w-1801),
              dict(close=w-7200,receipt=w-1800),
              dict(close=w,receipt=w+1)]
        expanding,rolling=training_sets(rows,w)
        self.assertEqual(expanding,rows[:3]);self.assertEqual(rolling,rows[1:3])
    def test_coverage_requires_both_market_and_day_counts(self):
        w=stamp('2026-08-03').timestamp()
        many=[dict(close=w+i%6*86400+i//6) for i in range(500)]
        self.assertFalse(coverage_ok(many))
        good=[dict(close=w+i%7*86400+i//7) for i in range(500)]
        self.assertTrue(coverage_ok(good));self.assertFalse(coverage_ok(good[:-1]))
