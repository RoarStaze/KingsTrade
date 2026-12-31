import unittest
from king_daily_micro_context import qualified_day

class DailyMicroTest(unittest.TestCase):
    def test_coverage_never_relaxed(self):
        self.assertTrue(qualified_day(500,7,1))
        self.assertFalse(qualified_day(499,7,1))
        self.assertFalse(qualified_day(500,6,1))
        self.assertFalse(qualified_day(500,7,0))
