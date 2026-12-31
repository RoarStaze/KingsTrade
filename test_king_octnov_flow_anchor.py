import unittest
from king_octnov_flow_anchor import features
class OctNovFlowAnchorTest(unittest.TestCase):
    def test_fixed_feature_ablation(self):
        r=dict(flow=.5,usd=-1.,logit=.1,yes=0)
        self.assertEqual(features(r,'usd_anchor'),[.1,-1.])
        self.assertEqual(features(r,'flow_anchor'),[.1,.5])
        self.assertEqual(features(r,'usd_flow'),[.1,-1.,.5])
        r['yes']=1
        self.assertEqual(features(r,'usd_flow'),[.1,-1.,.5])
        with self.assertRaises(ValueError):features(dict(r,flow=2),'usd_flow')
