import unittest
from decimal import Decimal as D
from king_size_aware import debit,resized,choose

class SizeAwareTests(unittest.TestCase):
    def test_combined_centicent_debit(self):
        self.assertEqual(debit(.5,'centicent'),D('.0518'))
        self.assertEqual(debit(.5,'cent'),D('.06'))
        self.assertEqual(debit(.3333,'centicent'),D('.0349'))
    def test_resized_support_and_cost(self):
        o=dict(side='yes',price=.5,x=[0.]*8,supported=False,won=1)
        r=resized(dict(options=[o]),{'post':{'yes':[['.5','.1']],'no':[]}},'centicent')
        self.assertTrue(r['options'][0]['supported'])
        self.assertAlmostEqual(r['options'][0]['cost'],.518)
        self.assertAlmostEqual(r['options'][0]['x'][5],.518)
        self.assertFalse(o['supported'])
    def test_gate_remains_joint_and_conditional(self):
        a=dict(side='yes',cost=.518,p=.7,s=.2)
        self.assertIsNone(choose([a],2000.))
        self.assertIsNone(choose([dict(a,p=.55,s=1.)],2000.))
        self.assertIsNotNone(choose([dict(a,s=.9)],2000.))
