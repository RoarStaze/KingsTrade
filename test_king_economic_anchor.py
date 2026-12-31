import unittest
class EconomicAnchorTest(unittest.TestCase):
    def test_market_prior_coefficient_is_fixed(self):
        from king_economic_anchor import predict_anchor
        import numpy as np
        from sklearn.preprocessing import StandardScaler
        sc=StandardScaler().fit(np.zeros((3,7)))
        a=(sc,np.zeros(8))
        self.assertAlmostEqual(predict_anchor([0.]*8,a),.5)
        self.assertAlmostEqual(predict_anchor([1.]+[0.]*7,a),.7310585786300049)
