import unittest
class DayExpertsTest(unittest.TestCase):
    def test_previous_dates_only(self):
        from king_day_experts import earlier_days
        r=[dict(close=86400.),dict(close=172799.),dict(close=172800.)]
        self.assertEqual(earlier_days(r,172801.),{1:r[:2]})
