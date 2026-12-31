import unittest
from king_paired_calendar import ALT_FIT, ALT_CAL, ALT_BLOCKS, verify_prior
from king_paired_walkforward import ts

class CalendarTests(unittest.TestCase):
    def test_fixed_calendar_sequential(self):
        self.assertLess(ts(ALT_FIT),ts(ALT_CAL))
        self.assertEqual(ALT_BLOCKS[0][0],ALT_CAL)
        self.assertEqual(ALT_BLOCKS[0][1],ALT_BLOCKS[1][0])
    def test_prior_exact(self):
        verify_prior({'a':1},{'a':1})
        with self.assertRaises(ValueError):verify_prior({'a':1},{'a':2})
