import unittest
from king_print_quote_bridge import lagged_prices,price_diff

class BridgeTests(unittest.TestCase):
    def test_reconstruct_prior_side_quotes(self):
        y,n=lagged_prices(.6,.04)
        self.assertAlmostEqual(y,.62);self.assertAlmostEqual(n,.42)
        self.assertIsNone(lagged_prices(.02,.06))
    def test_price_and_support_comparison(self):
        x={'options':[{'price':.4,'supported':True},{'price':.6,'supported':False}]}
        y={'options':[{'price':.41,'supported':False},{'price':.61,'supported':False}]}
        r=price_diff([(x,y)])
        self.assertAlmostEqual(r['mean_lagged_minus_fresh_price'],.01)
        self.assertAlmostEqual(r['mean_support_rate_difference'],-.5)
