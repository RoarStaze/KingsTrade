import unittest
import numpy as np
class ShrunkDayExpertsTest(unittest.TestCase):
    def test_half_shrink_is_log_odds_midpoint(self):
        from king_shrunk_day_experts import shrink
        p=shrink(np.array([[.8],[.2],[.5]]),np.array([.5]),[500,500,500])
        np.testing.assert_allclose(p[:,0],[2/3,1/3,.5])
    def test_rejects_invalid_sample_counts(self):
        from king_shrunk_day_experts import shrink
        with self.assertRaises(ValueError):shrink(np.array([[.2],[.5],[.8]]),np.array([.5]),[100,0,100])
