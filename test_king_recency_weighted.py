import unittest
from king_recency_weighted import normalize,market_weight,weighted_samples
class RecencyWeightTest(unittest.TestCase):
    def test_weight_half_life_and_normalization(self):
        t=30*86400*10
        self.assertAlmostEqual(market_weight(t-30*86400,t),.5)
        self.assertEqual(normalize([1.,.5],2.),[4/3,2/3])
        with self.assertRaises(ValueError):market_weight(t,t)
    def test_support_and_conditional_market_totals(self):
        t=100*86400
        r=[dict(close=t-30*86400,receipt=t-2000,options=[dict(x=[0]*8,supported=True,won=1),dict(x=[1]*8,supported=True,won=0)]),
           dict(close=t-60*86400,receipt=t-2000,options=[dict(x=[2]*8,supported=False,won=1)])]
        a,b=weighted_samples(r,t)
        self.assertAlmostEqual(sum(a[2]),2.)
        self.assertAlmostEqual(sum(b[2]),1.)
        self.assertAlmostEqual(a[2][0],a[2][1])
        self.assertEqual(b[1],[1,0])
