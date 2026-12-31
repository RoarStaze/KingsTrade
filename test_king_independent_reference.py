import unittest,math
from king_independent_reference import ref_features
from king_perp_reference import midpoint_index

class IndependentReferenceTests(unittest.TestCase):
    def test_missing_or_wrong_horizon(self):
        row=dict(observed=1000.,x=[0.,0.,.001,0.,0.,0.,0.,0.])
        self.assertIsNone(ref_features(midpoint_index([]),row,1240.))
        with self.assertRaises(ValueError):ref_features(midpoint_index([]),row,1241.)
    def test_future_midpoint_does_not_affect_features(self):
        row=dict(observed=1000.,x=[0.,0.,.001,0.,0.,0.,0.,0.])
        rows=[(float(t),float(t)-1,100.+t/10000) for t in range(480,1181,5)]
        a=ref_features(midpoint_index(rows),row,1240.)
        b=ref_features(midpoint_index(rows+[(1185.,1184.,100000.)]),row,1240.)
        self.assertIsNotNone(a);self.assertEqual(a,b)
        self.assertTrue(all(math.isfinite(x) for x in a))
