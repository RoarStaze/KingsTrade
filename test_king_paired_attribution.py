import unittest
from king_paired_attribution import tape,totals,group

class PairedAttributionTests(unittest.TestCase):
    def test_support_and_win_surprise_add_to_net_difference(self):
        def row(at,options):return dict(at=at,close=at+240,receipt=at+241,options=options)
        x=dict(side='yes',price=.5,cost=.5,p=.8,s=.75,supported=True,won=0)
        events=tape([row(100,[x]),row(400,[dict(x,supported=False,won=1)])])
        t=totals(events)
        self.assertEqual(t['supported'],1);self.assertEqual(t['wins'],0)
        self.assertAlmostEqual(t['net']-t['modeled_expected'],t['support_effect']+t['win_effect'])
        self.assertAlmostEqual(t['realized_supported_win'],0.)
        self.assertEqual(t['realized_support'],.5)
    def test_empty_and_price_edges(self):
        t=totals([]);self.assertIsNone(t['expected_support']);self.assertEqual(t['net'],0.)
        self.assertTrue(t['sparse']);self.assertEqual(group(.3),'0.3-0.5')
        with self.assertRaises(ValueError):group(1.)
