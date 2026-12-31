import unittest
class LateEconomicWeightTest(unittest.TestCase):
    def test_day_split_requires_settlement_receipt_embargo(self):
        from king_late_economic_weight import split
        day=100000.
        a=[{'close':day-3600,'receipt':day-1801},{}]
        b=[{'close':day-3600,'receipt':day-1799},{}]
        c=[{'close':day,'receipt':day+200},{}]
        self.assertEqual(split([a,b,c],day),([a],[c]))
