import unittest
from king_reverse_factorization import market_example,decode,fit_reverse,predict_reverse
class ReverseFactorizationTest(unittest.TestCase):
    def test_decode_and_complementarity(self):
        s,p=decode(.7,.4,.1)
        self.assertAlmostEqual(s,.31)
        self.assertAlmostEqual(s*p,.28)
        self.assertAlmostEqual(decode(0.,0.,0.)[1],0.)
        for x in [(-.1,.4,.1),(.2,1.1,0.)]:
            with self.assertRaises(ValueError):decode(*x)
    def test_market_features_orientation_cost_excluded(self):
        a=dict(side='yes',x=[.1,.2,.3,.4,.5,.7,2.,3.,.1,.2,.3,.4,.5,.6],won=1,supported=True)
        b=dict(side='no',x=[-.1,-.2,-.3,-.4,-.5,.3,2.,3.,-.1,-.2,-.3,-.4,-.5,-.6],won=0,supported=False)
        x,y=market_example(dict(options=[a,b]),14)
        self.assertEqual(x,[.1,.2,.3,.4,.5,2.,3.,.1,.2,.3,.4,.5,.6])
        self.assertEqual(y,1)
        self.assertEqual(market_example(dict(options=[b]),14),(x,y))
        with self.assertRaises(ValueError):market_example(dict(options=[a,dict(b,won=1)]),14)
        with self.assertRaises(ValueError):market_example(dict(options=[a,dict(b,x=[0.]*14)]),14)
    def test_unconditional_fit_uses_unsupported_labels(self):
        rows=[]
        for i in range(80):
            y=i%2
            a=dict(side='yes',x=[float(y),0.,0.,0.,0.,.55,1.,1.],won=y,supported=(i//2)%2==0)
            b=dict(side='no',x=[-float(y),0.,0.,0.,0.,.45,1.,1.],won=1-y,supported=(i//2)%2==1)
            rows.append(dict(options=[a,b]))
        m=fit_reverse(rows,8)
        self.assertIsNotNone(m)
        for r in predict_reverse(rows[:4],m):
            a,b=r['options']
            self.assertAlmostEqual(a['unconditional']+b['unconditional'],1.)
            for o in (a,b):self.assertGreaterEqual(o['s']*o['p'],0.)
