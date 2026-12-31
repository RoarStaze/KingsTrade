import unittest
from math import log
from king_reverse_directional_diagnostic import market_baseline
class ReverseDirectionalTest(unittest.TestCase):
    def test_fixed_matched_baseline(self):
        rows=[dict(options=[dict(x=[log(3)],won=1)]),dict(options=[dict(x=[log(1/3)],won=1)]),dict(options=[])]
        x=market_baseline(rows)
        self.assertEqual(x['markets'],2);self.assertEqual(x['accuracy'],.5)
        self.assertAlmostEqual(x['brier'],(.25**2+.75**2)/2)
        with self.assertRaises(ValueError):market_baseline([dict(options=[dict(x=[float('nan')],won=1)])])
