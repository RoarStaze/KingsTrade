import unittest
from king_usd_supported_anchor import source_features
class USDGapSupportTest(unittest.TestCase):
    def test_source_identity_and_scale(self):
        f=[0.]*28;f[14]=.001;f[15]=.0001;f[22]=.0001
        u=f+[.0001,.0002]+[0.]*11
        r=dict(row=dict(full=f),usd=u,gap=.0002,sigma=.0001)
        g,v=source_features(r);self.assertGreater(g,v)
        with self.assertRaises(ValueError):source_features(dict(r,gap=.0004))
