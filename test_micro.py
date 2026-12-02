import unittest
from micro import snapshot, features, forecast, report

def raw(y=.4,n=.5,yq=30,nq=10):
    return {'orderbook_fp':{'yes_dollars':[[str(y-.01),'20'],[str(y),str(yq)]],'no_dollars':[[str(n-.01),'10'],[str(n),str(nq)]]}}

def snap(t,y=.4,n=.5): return snapshot(raw(y,n),t-.1,t)

class MicroTests(unittest.TestCase):
    def test_weighted_mid(self):
        s=snap(50); self.assertAlmostEqual(s['mid'],.45); self.assertAlmostEqual(s['weighted_mid'],.475); self.assertAlmostEqual(s['imbalance5'],3/7)
    def test_crossed(self): self.assertRaises(ValueError,snapshot,raw(.7,.5),49,50)
    def test_slow(self): self.assertRaises(ValueError,snapshot,raw(),40,50)
    def test_future_and_stale(self):
        self.assertIsNone(features([snap(50),snap(65),snap(101)],snap(102),100,[0]*8))
        self.assertIsNone(features([snap(40),snap(50),snap(60)],snap(102),100,[0]*8))
    def test_features(self):
        f=features([snap(50),snap(70),snap(90)],snap(102),100,[0]*8)
        self.assertEqual(f['count'],3); self.assertAlmostEqual(f['mid_change'],0); self.assertAlmostEqual(f['weighted_mid'],.475)
    def test_cold(self):
        f=features([snap(50),snap(70),snap(90)],snap(102),100,[0]*8)
        self.assertAlmostEqual(forecast([],.8,.45,f,102)['probability'],.6375)
    def test_report(self):
        f=features([snap(50),snap(70),snap(90)],snap(102),100,[0]*8)
        d=dict(event='decision',ticker='x',time=102,close=580,p=.8,mid=.45,micro=forecast([],.8,.45,f,102))
        self.assertEqual(report([d])['n'],0)
        self.assertEqual(report([d,dict(event='settlement',ticker='x',time=581,result='yes')])['n'],1)
