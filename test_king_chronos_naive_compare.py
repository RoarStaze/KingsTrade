import unittest
from king_chronos_naive_compare import validate_naive
class NaiveForecastTest(unittest.TestCase):
    def test_fixed_zero_drift(self):
        self.assertEqual(validate_naive([-2.,0.,2.]),[-2.,0.,2.])
        for v in ([-2.,.01,2.],[-2.,0.,1.9],[0.,0.,-1.],[0.,float('nan'),0.]):
            with self.assertRaises(ValueError):validate_naive(v)
