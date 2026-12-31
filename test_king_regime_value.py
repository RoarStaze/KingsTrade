import unittest
import numpy as np
from king_regime_value import regime_logits
from king_distribution_value import proxy_logits
class RegimeValueTest(unittest.TestCase):
    def test_zero_group_matches_pooled(self):
        x=np.array([-2.,-1.,0.,1.,2.])
        self.assertEqual(regime_logits(.5,x,np.array([])),proxy_logits(.5,x,'empirical'))
        p,n=regime_logits(1.,x,np.array([0.,1.,2.]))
        self.assertAlmostEqual(p,-n)
        self.assertGreater(p,0.)
