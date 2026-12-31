import unittest
import numpy as np
from sklearn.preprocessing import StandardScaler
class AnchoredExpertsTest(unittest.TestCase):
    def test_zero_residual_preserves_market_anchors(self):
        from king_anchored_day_experts import expert_matrix
        sc=StandardScaler().fit(np.zeros((3,7)))
        m=(sc,np.zeros(8))
        p=expert_matrix([m,m,m],[[0.]*8,[1.]+[0.]*7])
        np.testing.assert_allclose(p,np.tile([.5,.7310585786300049],(3,1)))
