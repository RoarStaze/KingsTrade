import unittest
from shadow import forecast, report

def row(t,p=.8,mid=.6,regime='normal'):
    return dict(event='decision',ticker=t,p=p,mid=mid,time=10,close=20,shadow=forecast([],p,mid,regime))
def done(t,y='yes',time=21):
    return dict(event='settlement',ticker=t,result=y,time=time)

class ShadowTests(unittest.TestCase):
    def test_cold_start(self):
        f=forecast([],.8,.6,'normal'); self.assertAlmostEqual(f['fixed'],.7); self.assertAlmostEqual(f['adaptive'],.7)
    def test_future_excluded(self):
        history=[row('a'),done('a')]; self.assertEqual(forecast(history,.8,.6,'normal',asof=15),forecast([],.8,.6,'normal',asof=15))
    def test_adapt_after_minimum(self):
        history=[]
        for i in range(100): history.extend([row(str(i),.9,.1),done(str(i))])
        f=forecast(history,.9,.1,'normal',asof=30); self.assertGreater(f['adaptive'],.5); self.assertEqual(f['training_count'],100)
    def test_report_paired_only(self):
        r=report([dict(event='decision',ticker='old',p=.5,mid=.5,time=10,close=20),done('old'),row('a'),done('a')]); self.assertEqual(r['n'],1); self.assertAlmostEqual(r['brier']['fixed'],.09)
    def test_duplicate(self):
        with self.assertRaises(ValueError): report([row('a'),done('a'),done('a')])
    def test_invalid(self):
        with self.assertRaises(ValueError): forecast([],1.1,.6,'normal')
