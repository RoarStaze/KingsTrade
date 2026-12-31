import unittest
from decimal import Decimal as D
class EnvelopeStressTest(unittest.TestCase):
    def test_never_improve_price_and_complement_no(self):
        from king_envelope_stress import price_stress
        self.assertEqual(price_stress('yes',.45,'.30','.60'),D('.60'))
        self.assertEqual(price_stress('no',.75,'.30','.60'),D('.75'))
        self.assertEqual(price_stress('no',.50,'.30','.60'),D('.70'))
    def test_unsupported_excluded_even_at_more_expensive_price(self):
        from king_envelope_stress import stress
        e=dict(price=.4,side='yes',qty=.2,won=1,supported=False,debit=.086,close=900,horizon=480)
        r=stress([e],{(900,480):('.30','.60')},'centicent')
        self.assertEqual(r['fixed']['supported'],0)
        self.assertEqual(r['fixed']['net'],0.)
    def test_fixed_versus_capped_preserves_original_quantity_bound(self):
        from king_envelope_stress import stress
        from king_size_aware import debit
        q=D('.2')
        e=dict(price=.4,side='yes',qty=float(q),won=1,supported=True,debit=float(debit(.4,'centicent',q)),close=900,horizon=480)
        r=stress([e],{(900,480):('.30','.60')},'centicent')
        self.assertEqual(r['fixed']['cap_exceeded'],1)
        self.assertLessEqual(r['capped']['total_quantity'],r['fixed']['total_quantity'])
        self.assertLess(r['fixed']['net'],r['original']['net'])
        self.assertLessEqual(r['capped']['max_debit'],.10)
