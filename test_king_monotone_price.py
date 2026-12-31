import unittest
from king_monotone_price import price_samples, sigmoid, replace_probability
class MonotonePriceTest(unittest.TestCase):
    def test_market_weight_and_no_unsupported_labels(self):
        r=[dict(options=[dict(x=[-1],won=0,supported=1),dict(x=[1],won=1,supported=1)]),
           dict(options=[dict(x=[3],won=1,supported=0),dict(x=[-2],won=0,supported=1)])]
        x,y,w=price_samples(r)
        self.assertEqual(x,[-1,1,-2]);self.assertEqual(y,[0,1,0]);self.assertEqual(w,[.5,.5,1.])
    def test_stable_raw_probability_and_label_independence(self):
        self.assertAlmostEqual(sigmoid(0),.5)
        self.assertEqual(sigmoid(1000),1.)
        self.assertEqual(sigmoid(-1000),0.)
        r=[dict(options=[dict(x=[0],s=.8,p=.3,won=1,supported=1)])]
        a=replace_probability(r,sigmoid)
        self.assertEqual(a[0]['options'][0]['s'],.8)
        self.assertEqual(a[0]['options'][0]['p'],.5)
        self.assertEqual(r[0]['options'][0]['p'],.3)
        with self.assertRaises(ValueError):replace_probability(r,lambda x:1.1)
