import unittest
from king_chronos_price_sanity import pinball
class PriceSanityTest(unittest.TestCase):
    def test_pinball(self):
        self.assertAlmostEqual(pinball(2,1,.1),.1)
        self.assertAlmostEqual(pinball(1,2,.1),.9)
        self.assertAlmostEqual(pinball(1,1,.5),0.)
