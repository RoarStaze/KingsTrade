import unittest
class RobustDayAnchorTest(unittest.TestCase):
    def test_fixed_design_does_not_include_current_day(self):
        from king_robust_day_anchor import prior_day_groups
        from king_paired_walkforward import ts
        row=dict(close=ts('2026-07-08'),options=[dict(supported=True,won=i%2) for i in range(60)])
        self.assertEqual(prior_day_groups([row],ts('2026-07-08')), {})
