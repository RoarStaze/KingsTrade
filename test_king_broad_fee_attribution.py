import unittest
from king_broad_fee_attribution import fee_attribution,band
class BroadFeeAttributionTest(unittest.TestCase):
    def test_decomposition(self):
        events=[dict(qty=.2,price=.4,supported=1,won=1,spent=.09,net=.11,expected=.02,support_effect=0,win_effect=.09),
                dict(qty=.3,price=.2,supported=0,won=0,spent=0,net=0,expected=.01,support_effect=-.01,win_effect=0)]
        r=fee_attribution(events)
        self.assertAlmostEqual(r['notional'],.08)
        self.assertAlmostEqual(r['fees_and_rounding'],.01)
        self.assertAlmostEqual(r['gross_before_fees'],.12)
        self.assertAlmostEqual(r['net'],.11)
        self.assertEqual(r['supported'],1)
    def test_fixed_price_bands(self):
        self.assertEqual(band(.09999),'lt10')
        self.assertEqual(band(.1),'10_30')
        self.assertEqual(band(.3),'30_70')
        self.assertEqual(band(.7),'ge70')
        with self.assertRaises(ValueError):band(1.1)
