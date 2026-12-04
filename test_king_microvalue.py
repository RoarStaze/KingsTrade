import unittest
from king_microvalue import past_price, response_features, print_support, limit_row, valuation

def tr(t,p,side='yes',qty=10,i='a'):
    return dict(t=t,p=p,side=side,qty=qty,id=i)

def event():
    return dict(ticker='x',observed=100,settled=200,horizon=2,side='yes',ask=.40,
        probability=.65,original_probability=.60,original_ask=.38,won=1,
        features=dict(spot=[1.,2.,3.,.1,.2,.3,4.],prints=[0.,.02,.1,.2,.3,4.,2.]))

class MicroValueTests(unittest.TestCase):
    def test_price_excludes_boundary_and_future(self):
        k=[tr(97,.39),tr(99,.7),tr(101,.9)]
        self.assertAlmostEqual(past_price(k,'yes','yes',100),.39)
    def test_bid_proxy_uses_opposing_aggressor(self):
        self.assertAlmostEqual(past_price([tr(98,.35,'no')],'yes','no',100),.35)
    def test_response_features_are_causal(self):
        e=event(); k=[tr(80,.30),tr(88,.33),tr(97,.4),tr(98,.35,'no')]
        self.assertEqual(response_features(e,k),response_features(e,k+[tr(99,.9),tr(110,.99)]))
    def test_taker_screen_uses_first_arrival_after_latency(self):
        k=[tr(101,.35),tr(104,.45),tr(105,.39)]
        self.assertAlmostEqual(print_support(k,'yes',100,3,'taker',.41,0),.45)
    def test_maker_requires_strict_trade_through_and_volume(self):
        k=[tr(104,.35,'no',100),tr(105,.34,'no',4),tr(106,.33,'no',5)]
        self.assertIsNone(print_support(k,'yes',100,3,'maker',.35,10))
        k.append(tr(107,.34,'no',1))
        self.assertAlmostEqual(print_support(k,'yes',100,3,'maker',.35,10),.34)
    def test_maker_excludes_same_side_and_pre_latency(self):
        k=[tr(102,.2,'no',100),tr(104,.2,'yes',100)]
        self.assertIsNone(print_support(k,'yes',100,3,'maker',.35,10))
    def test_maker_cost_reserve_not_fill_limit(self):
        e=event(); r=limit_row(e,.35,.34,.03,'maker')
        self.assertAlmostEqual(r['target']['yes'],.35)
        self.assertAlmostEqual(r['next']['yes_worst'],.37)
    def test_valuation_cannot_reverse(self):
        self.assertEqual(valuation(.2,.35),.35)
