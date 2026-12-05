import unittest
from king_adverse_value import mirror, joint_ev, evidence_label, choose, replay, qualify

class AdverseValueTests(unittest.TestCase):
    def setUp(self):
        self.e=dict(ticker='K',observed=100,settled=240,side='yes',ask=.42,market=.40,probability=.65,won=1,horizon=2,original=True)
    def test_mirror(self):
        m=mirror(self.e)
        self.assertEqual(m['side'],'no')
        self.assertAlmostEqual(m['ask'],.62)
        self.assertAlmostEqual(m['probability'],.35)
        self.assertEqual(m['won'],0)
        self.assertFalse(m['original'])
    def test_joint_ev_not_unconditional_win(self):
        self.assertAlmostEqual(joint_ev(.6,.15,.4),-.09)
        self.assertAlmostEqual(joint_ev(.6,.45,.4),.21)
        with self.assertRaises(ValueError): joint_ev(.2,.3,.4)
    def test_missing_not_negative(self):
        self.assertIsNone(evidence_label(None,1))
        self.assertEqual(evidence_label(False,1),0)
        self.assertEqual(evidence_label(True,0),1)
        self.assertEqual(evidence_label(True,1),2)
    def test_cost_and_risk(self):
        options=[dict(side='yes',route='passive',price=.40,s=.5,w=.4)]
        t=choose(options,100,.01)
        self.assertIsNotNone(t)
        self.assertLessEqual(t['cost'],2)
        self.assertLessEqual(t['quantity'],10)
        self.assertGreater(t['expected'],0)
        self.assertIsNone(choose(options,1,.01))
    def test_ignores_future_support_in_choice(self):
        a=dict(side='yes',route='passive',price=.40,s=.8,w=.7,through=False,won=0)
        b=dict(a,through=True,won=1)
        self.assertEqual(choose([a],2000,.01),choose([b],2000,.01))
    def test_replay_keeps_unknown_and_no_trade(self):
        a=dict(self.e,options=[dict(side='yes',route='passive',price=.40,s=.8,w=.7,through=None,worst=None,won=1)])
        b=dict(a,ticker='B',observed=110)
        r=replay([a,b],.01,'through')
        self.assertEqual(r['proposed'],1)
        self.assertEqual(r['missing'],1)
        self.assertEqual(r['trades'],0)
        self.assertEqual(r['pnl'],0)
    def test_no_gate_weakening(self):
        good=dict(trades=25,pnl=10,roi=.1,ci_low=1,days=6,missing=0)
        self.assertTrue(qualify([good]*4))
        self.assertFalse(qualify([good]*3+[dict(good,trades=0)]))
        self.assertFalse(qualify([good]*3+[dict(good,missing=1)]))
