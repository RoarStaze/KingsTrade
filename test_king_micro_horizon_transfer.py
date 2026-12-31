import unittest
from king_micro_horizon_transfer import qualified_set
class HorizonTransferTest(unittest.TestCase):
    def test_minimum_market_days(self):
        self.assertFalse(qualified_set([dict(close=1000)]*500))
        self.assertTrue(qualified_set([dict(close=i*86400+j) for i in range(7) for j in range(80)]))
