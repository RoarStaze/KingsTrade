import unittest
from adaptive import gate, select, replay

def row(**kw):
    r=dict(ticker='a',observed=100,settled=200,outcome=1,x=[.8,.01,.01,.02,.03,.04,.05,.01],up_ask=.51,down_ask=.51)
    r.update(kw); return r

def trade():
    return dict(side='yes',quantity=10,price=.52,cost=5.38,edge=.262)

class AdaptiveTests(unittest.TestCase):
    def test_passthrough(self):
        self.assertTrue(gate(row(),.8,.6,trade(),.1,None))
    def test_cost(self):
        self.assertFalse(gate(row(),.8,.6,trade(),.50,(1.,0.,0.)))
        self.assertTrue(gate(row(),.8,.6,trade(),.8,(1.,0.,0.)))
    def test_disagreement_penalty(self):
        self.assertTrue(gate(row(),.8,.8,trade(),.60,(1.,.02,1.)))
        self.assertFalse(gate(row(),.8,.4,trade(),.60,(1.,.02,1.)))
    def test_no_label(self):
        a=row(outcome=0); b=row(outcome=1)
        self.assertEqual(gate(a,.8,.6,trade(),.7,(.5,.02,1.)),gate(b,.8,.6,trade(),.7,(.5,.02,1.)))
    def test_reject_no_validation_gain(self):
        b=dict(pnl=10,trades=100,drawdown=.03)
        self.assertEqual(select({'incumbent':[b]*3,'bad':[dict(pnl=9,trades=100,drawdown=.02)]*3}), 'incumbent')
    def test_select_robust(self):
        b=dict(pnl=10,trades=100,drawdown=.03)
        good=dict(pnl=11,trades=80,drawdown=.02)
        bad=dict(pnl=30,trades=10,drawdown=.01)
        self.assertEqual(select({'incumbent':[b]*3,'good':[good]*3,'low_coverage':[bad]*3}), 'good')
    def test_replay_passthrough(self):
        r=row()
        out=replay([(r,.8,.7),(dict(r,ticker='b',observed=150,settled=250),.8,.7)],None,None,.01)
        self.assertEqual(out['trades'],1)
        self.assertAlmostEqual(out['pnl'],4.62)
