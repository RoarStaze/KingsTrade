import unittest
from king_joint import label, joint_value, decode, fit_haircut, guarded, joint_audit

def entry(i,s=True,y=0):
    return dict(ticker=str(i),observed=100000+i*86400,settled=100600+i*86400,
        support=s,won=y,trade=dict(probability=.8,support_probability=.5,quantity=10,cost=6.,expected_total=1.))

class JointTests(unittest.TestCase):
    def test_joint_label_distinguishes_missing_and_no_support(self):
        self.assertIsNone(label(None,1))
        self.assertEqual(label(False,1),0)
        self.assertEqual(label(True,0),1)
        self.assertEqual(label(True,1),2)
    def test_joint_expected_value_charges_cost_only_on_support(self):
        self.assertAlmostEqual(joint_value([.5,.2,.3],.55),.025)
        self.assertAlmostEqual(joint_value([.5,.2,.3],.65),-.025)
    def test_conditional_decode_and_zero_support(self):
        self.assertEqual(decode([1.,0.,0.]),(0.,0.))
        p,s=decode([.5,.2,.3])
        self.assertAlmostEqual(p,.6); self.assertAlmostEqual(s,.5)
        with self.assertRaises(ValueError): decode([.1,.2,.3])
    def test_haircut_uses_known_unsupported_as_zero_pnl(self):
        es=[entry(i,False,1) for i in range(50)]+[entry(i+50,None,1) for i in range(20)]
        q=fit_haircut(es,10**9)
        self.assertEqual(q['markets'],50)
        self.assertAlmostEqual(q['mean'],.1)
    def test_haircut_strict_embargo(self):
        with self.assertRaises(ValueError): fit_haircut([entry(0)],100600)
    def test_guard_adjusts_joint_not_unconditional_win_probability(self):
        self.assertAlmostEqual(guarded(.8,.5,{'upper':.1}),.6)
        self.assertEqual(guarded(.8,.5,{'upper':-.1}),.8)
        self.assertIsNone(guarded(.8,.5,None))
    def test_joint_audit_tracks_loss_without_support(self):
        es=[entry(0,False,1),entry(1,True,0),entry(2,None,1)]
        r=joint_audit(es)
        self.assertEqual(r['known'],2)
        self.assertAlmostEqual(r['predicted_per_contract'],.1)
        self.assertAlmostEqual(r['actual_per_contract'],-.3)
