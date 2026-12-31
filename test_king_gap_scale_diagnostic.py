import unittest
from scipy.special import ndtr
from king_gap_scale_diagnostic import transform,evaluate

class GapScaleTest(unittest.TestCase):
    def test_earlier_only_and_dimension(self):
        r=[dict(day=d*86400,gap=3+2*z,raw_quote=float(ndtr(z))) for d in range(3) for z in [-1.,1.]*32]
        m,n,d=transform(r,3*86400)
        self.assertEqual((n,d),(192,3))
        self.assertAlmostEqual(m[0],3.)
        self.assertAlmostEqual(m[1],0.)
        self.assertAlmostEqual(m[2],.5)
        r.extend([dict(day=3*86400,gap=100.,raw_quote=.5)]*100)
        self.assertEqual(transform(r,3*86400)[0],m)
        x,_=evaluate([dict(v,yes=0,close=i) for i,v in enumerate(r)])
        y,_=evaluate([dict(v,yes=1,close=i) for i,v in enumerate(r)])
        self.assertEqual([q['affine_gap'] for q in x],[q['affine_gap'] for q in y])
    def test_no_degenerate_scale(self):
        r=[dict(day=d*86400,gap=2,raw_quote=.5) for d in range(3) for _ in range(64)]
        self.assertEqual(transform(r,3*86400),(None,192,3))
