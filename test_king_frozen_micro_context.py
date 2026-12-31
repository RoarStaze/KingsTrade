import unittest
from king_frozen_micro_context import source_calendar,disjoint
class FrozenMicroTest(unittest.TestCase):
    def test_calendar(self):
        self.assertEqual(source_calendar('2026-08-23','2026-08-31'),['2026-08-22']+[f'2026-08-{i}' for i in range(23,31)])
    def test_disjoint(self):
        disjoint([dict(close=1)],[dict(close=2)])
        with self.assertRaises(ValueError):disjoint([dict(close=1)],[dict(close=1)])
