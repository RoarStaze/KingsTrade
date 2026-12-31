import unittest
from king_structural_anchor import priors
class StructuralAnchorTest(unittest.TestCase):
    def test_fixed_gap_and_market_orientation(self):
        rows=[]
        for i in range(40):
            x=[0,0,0,0,-1 if i<20 else 1,.3,0,0]
            rows.append(dict(close=i,options=[dict(side='yes',x=x,won=int(i>=20))]))
        m=priors(rows)
        a=[0,0,0,0,-1,0,0];b=[0,0,0,0,1,0,0]
        self.assertAlmostEqual(m['gap_normal'](a)+m['gap_normal'](b),1)
        for k in ('gap_normal','gap_logistic','gap_anchor'):self.assertGreater(m[k](b),m[k](a))
        c=list(b);c[0]=2
        self.assertEqual(m['gap_normal'](b),m['gap_normal'](c))
        self.assertGreater(m['gap_anchor'](c),m['gap_anchor'](b))
