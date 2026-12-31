import unittest
from king_recent_residual import history, recent_feature

def market(i,close,y=1,p=.4,settled=None):
    return dict(ticker=str(i),close=close,settled=close+1 if settled is None else settled,
                y=y,obs=[dict(h=8,p=p)])

class RecentResidualTests(unittest.TestCase):
    def test_receipt_embargo_and_current_market(self):
        h=history([market(i,1000+i*900) for i in range(6)]+[
            market(6,6400,y=0,settled=6500),
            market(7,10000,y=0,settled=10001)])
        self.assertAlmostEqual(recent_feature(h,7400,10000),.6)
        self.assertAlmostEqual(recent_feature(h,7401,10000),(6*.6-.4)/7)

    def test_future_labels_do_not_affect_earlier_features(self):
        old=[market(i,1000+i*900) for i in range(6)]
        a=history(old+[market(6,9000,y=1)])
        b=history(old+[market(6,9000,y=0)])
        self.assertEqual(recent_feature(a,7500,10000),recent_feature(b,7500,10000))

    def test_minimum_history_and_four_hour_cutoff(self):
        h=history([market(i,1000+i*900) for i in range(5)])
        self.assertIsNone(recent_feature(h,8000,10000))
        h=history([market(i,1000+i*900) for i in range(6)])
        self.assertIsNone(recent_feature(h,25000,27000))

    def test_last_twelve_only(self):
        h=history([market(i,1000+i*900,y=int(i>=2)) for i in range(14)])
        self.assertAlmostEqual(recent_feature(h,15000,16000),.6)

    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):history([market(1,1000),market(1,2000)])
