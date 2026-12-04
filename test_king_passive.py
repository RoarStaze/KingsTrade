import unittest
from king_passive import passive_entry, quote_support, supported, replay, focused_probability

def row(t=1000,ticker='x',y=1):
    return dict(ticker=ticker,observed=t,settled=t+180,horizon=3,outcome=y,
        target=dict(yes=.67,no=.35),early=dict(yes=.65,no=.37),
        passive_next=dict(yes=dict(low=.62,high=.66),no=dict(low=.34,high=.38)))

class PassiveTests(unittest.TestCase):
    def test_bid_limit_does_not_cross(self):
        p=passive_entry(row(),.80,2000.,.01,.01,'bid')
        self.assertEqual(p['side'],'yes')
        self.assertAlmostEqual(p['limit'],.65)
        self.assertAlmostEqual(p['price'],.66)
    def test_improved_limit_does_not_cross(self):
        p=passive_entry(row(),.80,2000.,.01,.01,'improve')
        self.assertAlmostEqual(p['limit'],.66)
    def test_cost_cap_preserves_net_edge(self):
        p=passive_entry(row(),.68,2000.,.03,.01,'bid',only_side='yes')
        self.assertLess(p['limit'],.65)
        self.assertGreaterEqual(p['edge'],.01-1e-9)
        self.assertLessEqual(p['cost'],40.)
    def test_no_future_or_outcome_in_proposal(self):
        a=row(); b=dict(a,outcome=0,passive_next=None)
        self.assertEqual(passive_entry(a,.8,2000.,.01,.01,'bid'),passive_entry(b,.8,2000.,.01,.01,'bid'))
    def test_strict_cross_and_no_reserve_widening(self):
        q=row()['passive_next']; t=dict(side='yes',limit=.65,price=.68)
        self.assertTrue(supported(q,t,'through'))
        self.assertFalse(supported(q,t,'worst'))
        self.assertFalse(supported(dict(yes=dict(low=.65,high=.66)),t,'through'))
        self.assertIsNone(supported(None,t,'through'))
    def test_no_ask_is_complement_of_bid_high_low(self):
        c=dict(end_period_ts=1060,yes_bid=dict(low_dollars='.31',high_dollars='.40',close_dollars='.35'),
               yes_ask=dict(low_dollars='.33',high_dollars='.45',close_dollars='.37'))
        q=quote_support([c],1000)
        self.assertAlmostEqual(q['no']['low'],.60)
        self.assertAlmostEqual(q['no']['high'],.69)
        self.assertIsNone(quote_support([c],940))
    def test_first_proposal_not_retried_after_rejection(self):
        a=row(); a['passive_next']=dict(yes=dict(low=.68,high=.7),no=dict(low=.34,high=.4))
        b=row(1060); b['passive_next']=dict(yes=dict(low=.61,high=.62),no=dict(low=.34,high=.38))
        z=replay([a,b],[.8,.8],{0},'bid',.01,.01,'through')
        self.assertEqual(z['proposed'],1)
        self.assertEqual(z['trades'],0)
        self.assertEqual(z['rejected'],1)
    def test_replay_keeps_no_trade_and_settlement_economics(self):
        z=replay([row()],[.8],{0},'bid',.01,.01,'through')
        self.assertEqual(z['trades'],1)
        self.assertAlmostEqual(z['pnl'],3.24)
        self.assertEqual(z['wins'],1)
    def test_focused_valuation_only_predeclared_bucket(self):
        tables={'price':{'6':dict(markets=100,mean=.04,low=.02,high=.06,supported=True)}}
        p,s=focused_probability(row(),tables)
        self.assertAlmostEqual(p,.68)
        self.assertEqual(s,'yes')
        r=dict(row(),target=dict(yes=.82,no=.20))
        self.assertIsNone(focused_probability(r,tables)[1])
