import unittest,math
from king_reference import anchor, aligned, probability, drift_sample, replace_signal, audit

def bars(scale=1):
    return {60*i:dict(t=60*i,end=60*(i+1),close=scale*(100+((i%4)-2)*.2)) for i in range(60)}

def row():
    return dict(ticker='a',observed=2400,horizon=8,strike=110.,outcome=1,
                target=dict(yes=.51,no=.51),x=[.01,.01,.002,0.,0.,0.,0.,.002],extra=[0.]*18)

class ReferenceTests(unittest.TestCase):
    def test_reference_anchor_uses_closed_minutes(self):
        d=bars(); a=anchor(d,1800)
        d[1800]=dict(t=1800,end=1860,close=999.)
        self.assertEqual(anchor(d,1800),a)
    def test_ratio_invariant_to_constant_exchange_scale(self):
        a=aligned(bars(),2400,1980,110.)
        b=aligned(bars(1.2),2400,1980,110.)
        self.assertAlmostEqual(a['ratio_distance'],b['ratio_distance'])
    def test_no_future_price_used(self):
        d=bars(); a=aligned(d,2400,1980,110.)
        d[2400]=dict(t=2400,end=2460,close=999.)
        self.assertEqual(aligned(d,2400,1980,110.),a)
    def test_invalid_anchor_fails_closed(self):
        self.assertIsNone(aligned(bars(),1800,1800,110.))
    def test_symmetric_probability(self):
        self.assertAlmostEqual(probability(.001,.002,8),1-probability(-.001,.002,8))
    def test_uncertainty_reduces_extreme_probability(self):
        self.assertGreater(probability(.005,.002,8),probability(.005,.002,8,.01))
    def test_drift_excludes_future_reference(self):
        a=dict(ticker='a',observed=1500,strike=110.,settled=1990)
        b=dict(ticker='b',observed=2400,strike=111.,settled=2890)
        self.assertIsNone(drift_sample(a,b,bars(),1980))
        self.assertIsNotNone(drift_sample(a,b,bars(),3000))
    def test_no_nonadjacent_reference_pairs(self):
        a=dict(ticker='a',observed=1500,strike=110.,settled=1990)
        b=dict(ticker='b',observed=2460,strike=111.,settled=2950)
        self.assertIsNone(drift_sample(a,b,bars(),3100))
    def test_signal_replacement_does_not_modify_original(self):
        r=row(); q=replace_signal(r,.7)
        self.assertEqual(r['x'][0],.01)
        self.assertEqual(q['x'][0],.7)
    def test_audit_counts_direction_without_forcing_balance(self):
        a=row(); b=dict(a,ticker='b',outcome=0)
        self.assertEqual(audit([a,b],[.9,.9])['predicted_yes'],2)
