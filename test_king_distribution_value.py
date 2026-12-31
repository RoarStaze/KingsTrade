import unittest,math
import numpy as np
from king_distribution_value import proxy_logits
class DistributionValueTest(unittest.TestCase):
    def test_complementary_and_positive_gap(self):
        samples=np.array([-2.,-1.,0.,1.,2.])
        p,n=proxy_logits(1.,samples,'empirical')
        self.assertGreater(p,0.)
        self.assertAlmostEqual(p,-n)
        a,b=proxy_logits(0.,samples,'gaussian')
        self.assertEqual(a,0.)
        self.assertEqual(b,0.)
        self.assertTrue(math.isfinite(proxy_logits(100.,samples,'empirical')[0]))
