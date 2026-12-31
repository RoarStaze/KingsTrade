import unittest
from king_own_momentum_anchor import momentum
class OwnMomentumTest(unittest.TestCase):
    def test_fixed_15_60_acceleration(self):
        a=[0.]*24;a[4]=.03;a[20]=.12
        self.assertAlmostEqual(momentum(a)['acceleration'],0.)
        a[4]=.06
        self.assertAlmostEqual(momentum(a)['acceleration'],.04)
        a[20]=1.1
        with self.assertRaises(ValueError):momentum(a)
