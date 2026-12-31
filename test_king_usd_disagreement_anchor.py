import unittest
from king_usd_disagreement_anchor import residual,features
class USDDisagreementTest(unittest.TestCase):
    def test_residual_orientation(self):
        self.assertAlmostEqual(residual(0,1),1.)
        self.assertAlmostEqual(residual(2,1),-residual(-2,-1))
        self.assertEqual(features([0],-1,1,'usd_anchor'),[0,1])
        self.assertEqual(features([0],-1,1,'usdt_residual'),[0,-1])
        with self.assertRaises(ValueError):residual(0,9)
