import unittest
from king_paired_walkforward import eligible, days, ts

class WalkForwardTests(unittest.TestCase):
    def test_receipt_cutoff_strict(self):
        c=ts('2026-07-08')
        self.assertTrue(eligible([{'close':c-7200,'receipt':c-1801}],c))
        self.assertFalse(eligible([{'close':c-7200,'receipt':c-1800}],c))
        self.assertFalse(eligible([{'close':c,'receipt':c+1}],c))
    def test_days_are_distinct_utc_calendar_days(self):
        c=ts('2026-07-08')
        self.assertEqual(days([[{'close':c}],[{'close':c+60}],[{'close':c+86400}]]),2)
