import unittest
from decimal import Decimal as D
from king_debit_cap import size_for_price,choose
from king_size_aware import debit

class DebitCapTests(unittest.TestCase):
    def test_max_grid_size_and_total_debit(self):
        for price in (.01,.33,.5,.99):
            for kind in ('cent','centicent'):
                q=size_for_price(price,kind)
                self.assertGreater(q,0);self.assertLessEqual(debit(price,kind,q),D('.10'))
                if q<D(10):self.assertGreater(debit(price,kind,q+D('.01')),D('.10'))
        self.assertEqual(size_for_price(.5,'centicent'),D('.19'))
    def test_budget_violation_rejected(self):
        with self.assertRaises(ValueError):choose([dict(side='yes',cost=.5,p=.9,s=.9,qty=.4,debit=.2)],2000.)
    def test_joint_gate(self):
        o=dict(side='yes',cost=.5,p=.8,s=.1,qty=.1,debit=.05)
        self.assertIsNone(choose([o],2000.))
        self.assertIsNotNone(choose([dict(o,s=.9)],2000.))
