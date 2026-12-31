import unittest
from king_market_intercept import fit_intercept
class MarketInterceptTest(unittest.TestCase):
    def test_fixed_regularization_and_sign(self):
        self.assertAlmostEqual(fit_intercept([0]*100,[0]*50+[1]*50),0.)
        self.assertLess(fit_intercept([0]*100,[0]*60+[1]*40),0.)
        self.assertGreater(fit_intercept([0]*100,[0]*40+[1]*60),0.)
        with self.assertRaises(ValueError):fit_intercept([0]*20,[0]*10+[1]*10)
