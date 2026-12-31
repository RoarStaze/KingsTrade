import math,unittest
from datetime import datetime,timezone
class OctNovClockTest(unittest.TestCase):
    def test_raw_logit_and_clock_only(self):
        from king_octnov_clock import features
        t=datetime(2026,10,17,12,tzinfo=timezone.utc).timestamp()
        row=dict(at=t,close=t+480,logit=.5,yes=0,usd=1.)
        x=features(row);row.update(yes=1,usd=-12.)
        self.assertEqual(features(row),x)
        self.assertAlmostEqual(x[0],.5)
        self.assertAlmostEqual(x[1],0.)
        self.assertAlmostEqual(x[2],-1.)
        self.assertEqual(x[3],1.)
    def test_invalid_raw_logit_rejected(self):
        from king_octnov_clock import features
        with self.assertRaises(ValueError):features(dict(at=1,close=481,logit=math.nan))
