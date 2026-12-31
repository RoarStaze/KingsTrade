import unittest,math
from king_octnov_usd_forecast import normalize,align
class OctNovForecastTest(unittest.TestCase):
    def test_fixed_horizon_scale_and_bounds(self):
        self.assertAlmostEqual(normalize(.0001,.0001),1/math.sqrt(480))
        self.assertEqual(normalize(1.,0),8)
        self.assertEqual(normalize(-1.,0),-8)
        with self.assertRaises(ValueError):normalize(1.,-1)
    def test_alignment_label_independent(self):
        a=[dict(close=d*86400+i,day=d*86400,yes=0,raw=.5,usdt=2,usd=1) for d in range(4) for i in range(64)]
        b=[dict(r,yes=1) for r in a]
        x,y=align(a),align(b)
        self.assertEqual(len(x),64);self.assertEqual([r['usd_corrected'] for r in x],[r['usd_corrected'] for r in y])
