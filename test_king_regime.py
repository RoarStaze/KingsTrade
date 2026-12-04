import unittest
from king_regime import regime, thresholds, eligible_history, estimate, fair_value, walk_forward, qualify

def event(i=0,ask=.30,won=1,sigma=.002,activity=5.,flow=.3):
    t=i*86400+1000
    return dict(ticker=str(i),observed=t,settled=t+180,side='yes',ask=ask,won=won,
                sigma=sigma,activity=activity,flow=flow,probability=.75)

class RegimeTests(unittest.TestCase):
    def test_regime_thresholds_use_fit_only(self):
        rs=[event(0,sigma=.001),event(1,sigma=.003)]
        limits=thresholds(rs)
        self.assertAlmostEqual(limits['sigma'],.002)
        self.assertEqual(regime(event(sigma=.003),'volatility',limits),'high')
    def test_flow_is_side_oriented(self):
        self.assertEqual(regime(event(flow=-.1),'flow',dict()),'opposed')
    def test_future_and_unsettled_events_excluded(self):
        a,b,c=event(0),event(1),event(2)
        self.assertEqual(eligible_history([a,b,c],2*86400,14),[a,b])
        b['settled']=2*86400
        self.assertEqual(eligible_history([a,b,c],2*86400,14),[a])
    def test_lookback_excludes_old_events(self):
        self.assertEqual(eligible_history([event(0),event(10)],20*86400,14),[event(10)])
    def test_small_sample_abstains(self):
        self.assertIsNone(estimate([event(i) for i in range(59)]))
    def test_many_events_one_day_abstain(self):
        rs=[dict(event(i),observed=1000,settled=1180) for i in range(60)]
        self.assertIsNone(estimate(rs))
    def test_correction_shrinks_to_price(self):
        s=estimate([event(i) for i in range(60)])
        self.assertAlmostEqual(fair_value(event(),s,'mean'),.30+.70*60/160)
        self.assertEqual(fair_value(event(),None,'mean'),.30)
    def test_negative_correction_abstains(self):
        s=estimate([event(i,won=0) for i in range(60)])
        self.assertEqual(fair_value(event(),s,'mean'),.30)
    def test_walk_forward_is_frozen_within_day(self):
        history=[event(i) for i in range(60)]
        a=event(60); b=dict(event(61),observed=a['observed']+300,settled=a['settled']+300)
        ps=walk_forward(history+[a,b],[a,b],100,'global',{},'mean')
        self.assertEqual(ps[0],ps[1])
        self.assertEqual(ps,walk_forward(history+[dict(a,won=0),dict(b,won=0)],[a,b],100,'global',{},'mean'))
    def test_gate_requires_coverage_and_profit(self):
        s=dict(trades=30,pnl=10,ci_low=1,days=8)
        self.assertTrue(qualify(True,[s]*4))
        self.assertFalse(qualify(False,[s]*4))
