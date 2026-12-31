import unittest
from king_broad_oof_calibration import prior_points
class BroadOOFTest(unittest.TestCase):
    def test_earlier_receipt_embargo(self):
        t=10000
        row=dict(close=t-3000,receipt=t-1801,options=[dict(s=.8,p=.7,cost=.4,side='yes',supported=True,won=1)])
        self.assertEqual(len(prior_points([row],t)),1)
        self.assertEqual(prior_points([dict(row,receipt=t-1800),dict(row,close=t)],t),[])
