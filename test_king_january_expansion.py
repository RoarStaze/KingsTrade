import unittest
from king_january_expansion import combine

class ExpansionTest(unittest.TestCase):
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            combine([{'close':1}], [{'close':1}])
    def test_ordered_combination(self):
        self.assertEqual(combine([{'close':2}],[{'close':1}]),[{'close':1},{'close':2}])
