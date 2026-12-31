import unittest
import numpy as np
from king_source_sequence import features, eligible_training, metrics, market_decision_day

class SourceSequenceTests(unittest.TestCase):
    def test_nine_prices_eight_flows_and_no_gap(self):
        b={i*15:(float(i+1),.1*i,2.) for i in range(9)}
        x=features(b,120)
        self.assertEqual(len(x),24)
        self.assertAlmostEqual(x[0],np.log(2.))
        self.assertAlmostEqual(x[7],np.log(9/8))
        self.assertEqual(x[8:16],[.1*i for i in range(1,9)])
        self.assertIsNone(features({k:v for k,v in b.items() if k!=45},120))
        b[0]=(None,.1,2.)
        self.assertIsNone(features(b,120))
    def test_strict_resolution_cutoff(self):
        t=6*86400
        starts=np.array([t-2500,t-2310,t-2309,t-540])
        self.assertEqual(eligible_training(starts,510,t).tolist(),[True,False,False,False])
        self.assertEqual(market_decision_day(86400,510),0)
    def test_neutral_direction_and_zero_truth(self):
        d=metrics(np.array([1.,-1.,0.,1.]),np.array([0.,-2.,1.,-1.]))
        self.assertEqual(d['direction_count'],3)
        self.assertAlmostEqual(d['direction_accuracy'],.5)
        self.assertAlmostEqual(d['mae_bps'],1.25*1e4)
