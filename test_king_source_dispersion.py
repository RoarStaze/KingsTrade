import unittest
import numpy as np
from king_source_dispersion import scale_metrics, recent_magnitude
class SourceDispersionTest(unittest.TestCase):
    def test_abs_metric_and_floor(self):
        a=scale_metrics([.0001,-.0002,0],[.0001,.0001,0])
        self.assertEqual(a['count'],3)
        self.assertAlmostEqual(a['mae_bps'],1/3)
        self.assertTrue(np.isfinite(a['gaussian_nll']))
    def test_rolling_complete_window(self):
        bars={i*15:(100*np.exp(.001*i),.1,2.) for i in range(128)}
        self.assertAlmostEqual(recent_magnitude(bars,127*15,270),0.,places=10)
        bars.pop(5*15)
        self.assertIsNone(recent_magnitude(bars,127*15,270))
