import unittest
import numpy as np
class MonthExpertsTest(unittest.TestCase):
    def test_current_month_is_not_a_completed_expert(self):
        from king_month_experts import completed_months
        from king_paired_walkforward import ts
        r=[dict(close=ts('2026-02-12')),dict(close=ts('2026-03-01'))]
        self.assertEqual(completed_months(r,ts('2026-03-15')),{'2026-02':[r[0]]})
    def test_fixed_ensemble_summaries(self):
        from king_month_experts import aggregates
        a=aggregates(np.array([[.2,.7],[.4,.5],[.9,.2]]))
        np.testing.assert_allclose(a['mean'],[.5,1.4/3])
        np.testing.assert_allclose(a['median'],[.4,.5])
        np.testing.assert_allclose(a['lower_quartile'],[.3,.35])
