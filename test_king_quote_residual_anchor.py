import unittest
from king_quote_residual_anchor import features
class QuoteResidualAnchorTest(unittest.TestCase):
    def test_only_quote_fields(self):
        self.assertEqual(features([2.,-.1,42.,9.,-3.]),[2.,-.1])
        self.assertEqual(features([2.,-.1,-42.,0.,10.]),[2.,-.1])
        with self.assertRaises(ValueError):features([1.])
