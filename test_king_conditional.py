import unittest
from king_conditional import limit_at, design, training_examples, proposal, replay

def row(t=1000,y=1):
    return dict(ticker='x',observed=t,settled=t+180,horizon=3,outcome=y,
        target=dict(yes=.67,no=.35),early=dict(yes=.65,no=.37),
        x=[.7,.001,.001,.002,.003,.004,.005,.001],
        extra=[0.]*16,usd_reference=dict(additive_distance=.001,sigma=.001),
        passive_next=dict(yes=dict(low=.60,high=.68),no=dict(low=.30,high=.38)))

class ConditionalTests(unittest.TestCase):
    def test_fixed_limit_grid(self):
        self.assertAlmostEqual(limit_at(row(),'yes',0),.65)
        self.assertAlmostEqual(limit_at(row(),'yes',2),.63)
        self.assertAlmostEqual(limit_at(row(),'no',4),.29)
    def test_features_do_not_read_future(self):
        r=row()
        self.assertEqual(design(r,'yes',.63,'full'),design(dict(r,outcome=0,passive_next=None,settled=9999),'yes',.63,'full'))
    def test_training_embargo(self):
        with self.assertRaises(ValueError): training_examples([row()],1180)
    def test_missing_execution_label_is_not_negative(self):
        self.assertEqual(training_examples([dict(row(),passive_next=None)],1200),[])
    def test_conditional_sides_are_not_complements(self):
        r=row(); a=proposal(r,[('yes',.63,.70,.6),('no',.31,.40,.7)],2000.,.01,.01)
        self.assertEqual(a['side'],'no')
        self.assertAlmostEqual(a['probability'],.40)
    def test_support_probability_affects_choice(self):
        a=proposal(row(),[('yes',.63,.8,.05),('no',.31,.45,.8)],2000.,.01,.01)
        self.assertEqual(a['side'],'no')
    def test_limit_is_not_widened_by_reserve(self):
        a=proposal(row(),[('yes',.63,.80,.6)],2000.,.03,.01)
        self.assertAlmostEqual(a['limit'],.63)
        self.assertAlmostEqual(a['price'],.66)
    def test_unsupported_edge_rejected(self):
        self.assertIsNone(proposal(row(),[('yes',.63,.65,.8)],2000.,.03,.01))
    def test_no_retry_after_first_proposal(self):
        a=row(); a['passive_next']['yes']['low']=.64
        b=row(1060)
        s=replay([a,b],[[('yes',.63,.8,.6)],[('yes',.63,.8,.6)]],{0},.01,.01,'through')
        self.assertEqual(s['proposed'],1)
        self.assertEqual(s['trades'],0)
    def test_fee_and_settlement(self):
        s=replay([row()],[[('yes',.63,.8,.6)]],{0},.03,.01,'through')
        self.assertAlmostEqual(s['pnl'],3.24)
        self.assertEqual(s['trades'],1)
