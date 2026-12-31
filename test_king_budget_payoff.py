import unittest
from king_budget_payoff import payoff,features,choose,clip_total

class BudgetPayoffTests(unittest.TestCase):
 def test_target_and_clamp(self):
  a=dict(x=[0.]*8,qty=.2,debit=.1,supported=True,won=1)
  self.assertAlmostEqual(payoff(a),1.)
  self.assertEqual(payoff(dict(a,supported=False)),0.)
  self.assertAlmostEqual(payoff(dict(a,won=0)),-1.)
  self.assertAlmostEqual(clip_total(10,a),.1)
  self.assertAlmostEqual(clip_total(-3,a),-.1)
  self.assertEqual(len(features(a)),9)
 def test_conditional_and_direct_margin(self):
  a=dict(side='yes',p=.8,cost=.5,direct=.1,debit=.1)
  self.assertIsNotNone(choose(dict(options=[a]),2000.))
  self.assertIsNone(choose(dict(options=[dict(a,p=.54)]),2000.))
  self.assertIsNone(choose(dict(options=[dict(a,direct=.04)]),2000.))
