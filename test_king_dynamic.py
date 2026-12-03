import unittest
from unittest.mock import patch
from king_dynamic import buy_proxy, updated_probability, delayed_event, split_ranges, execution_screen

def trade(t,p=.70,side='yes',i='a'):
    return dict(t=t,p=p,side=side,qty=1.,id=i)

def second(t,p=100.):
    return dict(t=t,end=t+1,close=p,volume=1.,buy=.5,trades=1)

class DynamicTests(unittest.TestCase):
    def test_proxy_uses_only_recent_same_side_buys(self):
        rows=[trade(1003,.70,'no'),trade(1004,.99,'yes','b'),trade(1009,.01,'no','c')]
        self.assertAlmostEqual(buy_proxy(rows,'no',1005),.30)
    def test_stale_or_boundary_print_unavailable(self):
        self.assertIsNone(buy_proxy([trade(990)],'yes',1005))
        self.assertIsNone(buy_proxy([trade(1004)],'yes',1005))
    def test_updated_probability_changes_with_price(self):
        a=dict(additive_distance=0.,sigma=.002,spot_close=100.,strike=100.)
        self.assertGreater(updated_probability(a,101.,2.5),.5)
        self.assertLess(updated_probability(a,99.,2.5),.5)
    def test_updated_probability_symmetric_at_strike(self):
        a=dict(additive_distance=0.,sigma=.002,spot_close=100.,strike=100.)
        self.assertAlmostEqual(updated_probability(a,100.,1.),.5)
    def test_future_seconds_do_not_change_reassessment(self):
        e=dict(ticker='a',observed=1000,side='yes',horizon=3,ask=.4,market=.39,probability=.7,won=1)
        a=dict(additive_distance=0.,sigma=.002,spot_close=100.,strike=100.)
        b=[second(t) for t in range(939,1005)]
        k=[trade(1003,.4,'yes'),trade(998,.4,'yes','b')]
        x=delayed_event(e,a,b,k,5)
        self.assertIsNotNone(x)
        self.assertEqual(x,delayed_event(e,a,b+[second(1005,200)],k+[trade(1005,.99,'yes','z')],5))
    def test_disjoint_inclusive_ranges(self):
        r=split_ranges(0,31,8)
        self.assertEqual([i for a,b in r for i in range(a,b+1)],list(range(32)))
    def test_screen_not_future_feature(self):
        k=[trade(1003,.3),trade(1006,.4,'no','b'),trade(1007,.45,'yes','c')]
        self.assertAlmostEqual(execution_screen(k,'yes',1005),.45)
    def test_screen_missing(self):
        self.assertIsNone(execution_screen([trade(1005)],'yes',1005))
