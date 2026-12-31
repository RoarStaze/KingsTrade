import unittest
import numpy as np
from king_local_chronos_grid import asof
class CausalForecastGridTest(unittest.TestCase):
    def test_future_availability_rejected(self):
        a=np.array([970000,980000,990000,999999])
        b=np.array([970000000,980000000,1000000000,1000000001])
        p=np.array([10,11,99,999])
        self.assertEqual(asof(a,b,p,1000.),11.)
        self.assertIsNone(asof(a,b,p,970.))
    def test_event_age_rejected(self):
        self.assertIsNone(asof(np.array([969000]),np.array([990000000]),np.array([100]),1000.))
