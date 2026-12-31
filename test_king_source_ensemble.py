import unittest
from king_source_ensemble import fuse_probability, fuse, report_set

class SourceEnsembleTest(unittest.TestCase):
    def test_joint_mixture_uses_support_weighted_conditional(self):
        s,p=fuse_probability(.8,.7,.2,.1,'mixture')
        self.assertAlmostEqual(s,.5)
        self.assertAlmostEqual(s*p,.29)
        self.assertAlmostEqual(p,.58)

    def test_componentwise_minimum(self):
        self.assertEqual(fuse_probability(.8,.7,.2,.1,'minimum'),(.2,.1))
        self.assertEqual(fuse_probability(0,.8,0,.7,'mixture'),(0,0))
        with self.assertRaises(ValueError):fuse_probability(1.1,.7,.2,.1,'mixture')
        with self.assertRaises(ValueError):fuse_probability(.8,.7,.2,.1,'invalid')

    def test_fusion_preserves_market_and_checks_identity(self):
        a=dict(close=1000,receipt=1200,at=760,options=[dict(side='yes',price=.2,cost=.3,qty=.2,debit=.06,supported=True,won=1,s=.8,p=.7,x=[1])])
        b=dict(a,options=[dict(a['options'][0],s=.2,p=.1,x=[2])])
        c=fuse([a],[b],'mixture')[0]
        self.assertEqual(c['options'][0]['qty'],.2)
        self.assertAlmostEqual(c['options'][0]['s']*c['options'][0]['p'],.29)
        self.assertEqual(a['options'][0]['s'],.8)
        with self.assertRaises(ValueError):fuse([a],[dict(b,receipt=1201)],'mixture')
        with self.assertRaises(ValueError):fuse([a],[dict(b,options=[dict(b['options'][0],supported=False)])],'minimum')
        with self.assertRaises(ValueError):fuse([a],[],'minimum')
