import math,unittest
from king_perp_reference import midpoint_index,minute_average,reference_design,reference_features

class PerpReferenceTests(unittest.TestCase):
    def test_grid_uses_only_strictly_prior_receipts(self):
        t=1785580800
        rows=[(t-5*i-1,t-5*i-1.5,100.+i) for i in range(12)]
        rows.append((t,t-.5,10000.))
        self.assertAlmostEqual(minute_average(midpoint_index(rows),t),105.5)
    def test_missing_or_stale_grid_is_unknown(self):
        t=1785580800
        self.assertIsNone(minute_average(midpoint_index([(t-1,t-1.5,100.)]),t))
    def test_reference_sign_symmetry(self):
        a=reference_design(.001,.0001,math.log(101/100),.2)
        b=reference_design(-.001,.0001,-math.log(101/100),-.2)
        self.assertAlmostEqual(a[0],-b[0])
        self.assertAlmostEqual(a[1],-b[1])
    def test_reference_requires_open_and_current(self):
        c=1785581700;t=c-480
        rs=[(t-17-5*i-1,t-17-5*i-1.2,100.) for i in range(12)]
        self.assertIsNone(reference_features(midpoint_index(rs),c,t,.001,.0001,.2))
    def test_protected_and_duplicate_rejected(self):
        with self.assertRaises(ValueError):midpoint_index([(1796256000,1796255999,100.)])
        with self.assertRaises(ValueError):midpoint_index([(1785580800,1785580799,100.)]*2)
