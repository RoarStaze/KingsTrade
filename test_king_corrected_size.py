import unittest
from decimal import Decimal
from king_corrected_size import screen, cost_at_size, scenario

class SizeTests(unittest.TestCase):
    def test_fee_rounding(self):
        self.assertEqual(cost_at_size('0.1',.5,'cent'),Decimal('.06'))
        self.assertEqual(cost_at_size('1',.5,'cent'),Decimal('.52'))
        self.assertEqual(cost_at_size('10',.5,'cent'),Decimal('5.18'))
        self.assertEqual(cost_at_size('0.1',.5,'unrounded'),Decimal('.05175'))
    def test_support_quantity_and_price(self):
        ev={'post':{'yes':[['.4','.1'],['.51','12']],'no':[]}}
        self.assertTrue(screen(ev,'yes',.5,Decimal('.1')))
        self.assertFalse(screen(ev,'yes',.5,Decimal('1')))
        self.assertFalse(screen(ev,'no',.5,Decimal('.1')))
    def test_no_support_is_not_fill(self):
        e=dict(observed=100.,side='yes',price=.5,qty=10,supported=0,won=1,p=.8,s=.8)
        r=scenario([e],{100.:{'post':{'yes':[['.4','.1']],'no':[]}}},'0.1','cent')
        self.assertEqual(r['frozen_supported'],0)
        self.assertEqual(r['rescreen_supported'],1)
        self.assertEqual(r['frozen_net'],0.)
        self.assertAlmostEqual(r['rescreen_net'],.04)
