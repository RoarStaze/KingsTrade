import unittest
import numpy as np
from king_opening_reference import last_available,window_mean,displacement

class OpeningReferenceTest(unittest.TestCase):
    def test_excludes_future_block_and_event_and_stale_inputs(self):
        data=(np.array([9000,9900,9990,10000]),np.array([9000000,9900000,10000000,10001000]),np.array([100,110,900,1000]),np.ones(4,dtype=int),np.ones(4,dtype=int))
        self.assertEqual(last_available(data,10_000_000),110)
        self.assertIsNone(last_available(data,20_020_000))
    def test_requires_all_twelve_samples(self):
        from datetime import datetime,timezone
        t=datetime(2026,7,1,tzinfo=timezone.utc).timestamp()+180
        a=np.array([int((t-i*5-1)*1000) for i in range(11,-1,-1)])
        b=a*1000
        data=(a,b,np.full(12,100),np.ones(12,dtype=int),np.ones(12,dtype=int))
        key='2026-07-01-00'
        self.assertEqual(window_mean({key:data},t),100.)
        partial=tuple(x[2:] for x in data)
        self.assertIsNone(window_mean({key:partial},t))
    def test_displacement_validates_positive(self):
        self.assertAlmostEqual(displacement(100.,101.),np.log(1.01))
        with self.assertRaises(ValueError):displacement(0.,100.)
