import unittest
from king_chronos_value_compare import quantile_features
class ChronosValueTest(unittest.TestCase):
    def test_side_symmetry(self):
        self.assertEqual(quantile_features([-4.,1.,6.],'yes'),[1.,10.])
        self.assertEqual(quantile_features([-4.,1.,6.],'no'),[-1.,10.])
    def test_invalid(self):
        for v in ([1.,0.,2.],[0.,1.,float('inf')],[0.,1.]):
            with self.assertRaises(ValueError):quantile_features(v,'yes')
