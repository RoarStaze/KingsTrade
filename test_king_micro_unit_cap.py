import unittest
from decimal import Decimal
from king_micro_unit_cap import capped_size
class UnitCapTest(unittest.TestCase):
    def test_quantity_clamps_and_respects_budget(self):
        self.assertEqual(capped_size(.01,'centicent'),Decimal('1.00'))
        self.assertLess(capped_size(.9,'centicent'),Decimal('1.00'))
        self.assertLessEqual(capped_size(.01,'cent'),Decimal('1.00'))
