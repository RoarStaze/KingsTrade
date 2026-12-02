import unittest
from king_inefficiencies import trigger, first_triggers, learn, probabilities, evidence, HYPOTHESES

def row(i=0,mid=.65,move=.12,gaussian=.49):
    return dict(ticker=str(i),observed=i*86400+1000,settled=i*86400+1480,horizon=8,
        outcome=0,target=dict(ts=i*86400+1000,yes=mid+.01,no=1-mid+.01),
        early=dict(ts=i*86400+940,yes=mid-move+.01,no=1-mid+move+.01),
        next=dict(yes_worst=.68,no_worst=.38),x=[gaussian,.001,.002,0.,0.,0.,0.,.002],
        extra=[0.]*3+[move,move,0.,0.]+[0.]*11)

class InefficiencyTests(unittest.TestCase):
    def test_overreaction_fades_up_move(self):
        self.assertEqual(trigger('overreaction',row()),'no')
    def test_overreaction_requires_disagreement(self):
        self.assertIsNone(trigger('overreaction',row(gaussian=.9)))
    def test_underreaction_buys_lagging_side(self):
        r=row(mid=.50,move=0.,gaussian=.8); r['x'][3]=.01
        self.assertEqual(trigger('underreaction',r),'yes')
    def test_outcome_does_not_affect_trigger(self):
        r=row(); a={h:trigger(h,r) for h in HYPOTHESES}
        r['outcome']=1; r['next']=None
        self.assertEqual(a,{h:trigger(h,r) for h in HYPOTHESES})
    def test_first_trigger_only(self):
        a=row(); b=dict(a,observed=1060)
        self.assertEqual([r['observed'] for r,s in first_triggers([b,a],'overreaction')],[1000])
    def test_sparse_evidence_not_used(self):
        self.assertIsNone(learn([row(i) for i in range(5)],'overreaction'))
    def test_positive_local_residual(self):
        rs=[row(i) for i in range(70)]
        fit=learn(rs,'overreaction')
        self.assertGreater(fit['correction'],0)
        self.assertLess(probabilities([row(100)],'overreaction',fit,1.)[0],.65)
    def test_no_signal_no_probability(self):
        self.assertEqual(probabilities([row(gaussian=.9)],'overreaction',dict(correction=.1),1.),[None])
    def test_missing_quotes_not_zero_profit(self):
        r=row(); r['next']=None
        e=evidence([r],[.05],.01,.01,True)
        self.assertEqual(e['missing'],1)
        self.assertEqual(e['trades'],0)
