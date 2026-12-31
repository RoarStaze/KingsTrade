import math,unittest
class LastPricePriorTest(unittest.TestCase):
    def test_removes_fixed_reserve_and_uses_side_price(self):
        from king_last_price_anchor import last_logit
        self.assertAlmostEqual(last_logit(.21),math.log(.2/.8))
        self.assertAlmostEqual(last_logit(.81),math.log(.8/.2))
    def test_invalid_proxy_rejected(self):
        from king_last_price_anchor import last_logit
        with self.assertRaises(ValueError):last_logit(.005)
