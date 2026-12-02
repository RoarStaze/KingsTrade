import unittest
from sizing import scale, resize, select, replay

def row(**kw):
    r=dict(ticker='a',observed=100,settled=200,outcome=1,x=[.8,.01,.01,.02,.03,.04,.05,.01],up_ask=.51,down_ask=.51)
    r.update(kw); return r

def trade():
    return dict(side='yes',quantity=10,price=.52,fee=.18,cost=5.38,edge=.262)

class SizingTests(unittest.TestCase):
    def test_quality_monotonic(self):
        r=row(); t=trade()
        self.assertLess(scale(r,.8,.8,t,.55,(1.,.02,.10,0.)),scale(r,.8,.8,t,.85,(1.,.02,.10,0.)))
    def test_risk_penalty(self):
        r=row(); t=trade()
        self.assertLess(scale(r,.8,.4,t,.64,(1.,.02,.10,1.)),scale(r,.8,.8,t,.64,(1.,.02,.10,1.)))
    def test_exact_fee(self):
        t=resize(trade(),.8,3,2000)
        self.assertEqual(t['quantity'],3)
        self.assertAlmostEqual(t['fee'],.06)
        self.assertAlmostEqual(t['cost'],1.62)
        self.assertAlmostEqual(t['edge'],.26)
    def test_cap_and_budget(self):
        self.assertEqual(resize(trade(),.8,100,2000)['quantity'],10)
        self.assertIsNone(resize(trade(),.8,10,10))
    def test_rounding_can_remove_edge(self):
        t=dict(side='yes',quantity=10,price=.5,fee=.18,cost=5.18,edge=.051)
        self.assertIsNone(resize(t,.569,1,2000))
    def test_zero(self):
        self.assertIsNone(resize(trade(),.8,0,2000))
    def test_passthrough_replay(self):
        r=row(); out=replay([(r,.8,.7),(dict(r,ticker='b',observed=150,settled=250),.8,.7)],None,'incumbent',None,.01)
        self.assertEqual(out['trades'],1)
        self.assertEqual(out['contracts'],10)
        self.assertAlmostEqual(out['pnl'],4.62)
    def test_select_no_gain(self):
        b=dict(pnl=10,contracts=100,drawdown=.03)
        self.assertEqual(select({'incumbent':[b]*3,'adaptive':[b]*3,'weak':[dict(pnl=9,contracts=80,drawdown=.02)]*3}), 'incumbent')
    def test_select_underexposure(self):
        b=dict(pnl=10,contracts=100,drawdown=.03)
        self.assertEqual(select({'incumbent':[b]*3,'adaptive':[b]*3,'tiny':[dict(pnl=20,contracts=10,drawdown=.01)]*3}), 'incumbent')
