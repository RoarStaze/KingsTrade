import unittest
from king_later_daily_micro import earlier_rows
class LaterDailyTest(unittest.TestCase):
    def test_exclude_late_receipt_and_current(self):
        x=[dict(close=1,receipt=2),dict(close=1,receipt=1200),dict(close=3000,receipt=3001)]
        self.assertEqual(earlier_rows(x,3000),[x[0]])
