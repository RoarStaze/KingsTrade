import unittest
from king_dispersion_transfer import qualified
class DispersionTransferTest(unittest.TestCase):
    def test_both_time_supports(self):
        self.assertTrue(qualified(500,7,500,7))
        self.assertFalse(qualified(499,7,500,7))
        self.assertFalse(qualified(500,7,500,6))
