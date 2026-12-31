import unittest
from king_bankroll_audit import risk_replay

def option(close, supported=True, won=1):
    return dict(close=close,side='yes',p=.9,s=.9,cost=.6,qty=.15,debit=.09,supported=supported,won=won)

class BankrollAuditTest(unittest.TestCase):
    def test_small_balance_rejects_fixed_debit(self):
        r=risk_replay([option(100)],3)
        self.assertEqual((r['blocked'],r['supported'],r['net']),(1,0,0))
    def test_paths_preserve_fixed_quantity_and_cost(self):
        r=risk_replay([option(100),option(1000,False)],5)
        self.assertEqual((r['accepted'],r['supported'],r['wins']),(2,1,1))
        self.assertAlmostEqual(r['net'],.06)
    def test_reject_unsorted(self):
        with self.assertRaises(ValueError):risk_replay([option(1000),option(100)],5)
