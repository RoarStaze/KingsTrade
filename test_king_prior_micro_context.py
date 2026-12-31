import unittest
import numpy as np
from king_prior_micro_context import prior_vector

class PriorMicroTest(unittest.TestCase):
    def test_expansion_zeros_external(self):
        x=np.arange(9.)
        np.testing.assert_equal(prior_vector(x,8),x)
        np.testing.assert_equal(prior_vector(x,14),np.r_[x,np.zeros(6)])
    def test_reject_bad_prior(self):
        for x,n in [(np.ones(8),14),(np.ones(9),9),(np.r_[np.ones(8),np.nan],14)]:
            with self.assertRaises(ValueError):prior_vector(x,n)
