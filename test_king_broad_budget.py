import unittest
from king_broad_budget import direct_concentration
from king_budget_payoff import replay_direct
class BroadBudgetTest(unittest.TestCase):
    def test_tape_reconciles_and_holds(self):
        a=dict(side='yes',qty=.2,debit=.09,cost=.45,p=.8,direct=.2,supported=True,won=1)
        rows=[dict(close=900,at=600,receipt=1000,options=[a]),dict(close=1100,at=800,receipt=1200,options=[a]),dict(close=1800,at=1500,receipt=1900,options=[dict(a,won=0)])]
        result=direct_concentration(rows)
        self.assertEqual(result['replay'],replay_direct(rows))
        self.assertAlmostEqual(result['net_without_biggest_win'],-.09)
        self.assertEqual(result['replay']['supported'],2)
