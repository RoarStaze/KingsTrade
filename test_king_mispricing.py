import unittest
import numpy as np
from king_mispricing import unit_cost, target, coherent, side_features, split_sides, opportunity_weights, support_gate, evaluate_policy

def row(i=0):
    return dict(ticker=str(i),observed=1000+i*900,settled=1500+i*900,horizon=8,outcome=1,
                target=dict(ts=1000+i*900,yes=.42,no=.60),early=dict(ts=940+i*900,yes=.40,no=.62),
                next=dict(yes_worst=.43,no_worst=.64),x=[.55,.001,.002,.001,.001,.001,.001,.001],extra=[0.]*18)

class MispricingTests(unittest.TestCase):
    def test_cost_includes_fee_and_slippage(self):
        self.assertAlmostEqual(unit_cost(.40,.03),.448)
    def test_target_is_net_settlement_return(self):
        r=row()
        self.assertAlmostEqual(target(r,'yes',.03),1-unit_cost(.42,.03))
        self.assertAlmostEqual(target(r,'no',.03),-unit_cost(.60,.03))
    def test_coherent_probability(self):
        p=coherent(.20,.10,.45,.65)
        self.assertAlmostEqual(p,.45)
    def test_coherent_bounds(self):
        self.assertEqual(coherent(9,-9,.4,.6),.999)
    def test_future_not_in_features(self):
        r=row(); a=side_features(r,'yes',.03)
        r['outcome']=0; r['next']=None; r['settled']=999999
        self.assertEqual(a,side_features(r,'yes',.03))
    def test_both_sides_retained(self):
        rs=[row(0),row(1)]; x,y,w=split_sides(rs,.03,'uniform')
        self.assertEqual(len(x),4)
        self.assertGreater(y[0],0); self.assertLess(y[1],0)
        self.assertAlmostEqual(sum(w),4)
    def test_equal_market_weight(self):
        a=row(0); b=dict(a,observed=1060); c=row(1)
        w=opportunity_weights([a,b,c],'uniform')
        self.assertAlmostEqual(w[0]+w[1],w[2])
    def test_support_gate_rejects_sparse(self):
        self.assertFalse(support_gate([row(0)],[.8],.01))
    def test_no_hindsight_entry(self):
        a=row(0); b=dict(a,observed=1060)
        report=evaluate_policy([a,b],[.65,.95],None,.01,.01,False)
        self.assertEqual(report['entries'][0]['observed'],1000)
        self.assertEqual(report['trades'],1)
