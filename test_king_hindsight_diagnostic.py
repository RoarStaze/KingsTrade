import unittest
class HindsightDiagnosticTest(unittest.TestCase):
    def test_ceiling_uses_only_supported_winning_side_and_fee_inclusive_debit(self):
        from king_hindsight_diagnostic import relaxed_ceiling
        mk=lambda day,opts:dict(close=day*86400,options=opts)
        a=dict(won=1,supported=True,qty=.25,debit=.1)
        b=dict(won=0,supported=True,qty=1.,debit=.1)
        c=dict(won=1,supported=False,qty=2.,debit=.1)
        q=relaxed_ceiling([mk(1,[a,b,c]),mk(2,[b,c])])
        self.assertEqual(q['markets_with_positive_supported_winner'],1)
        self.assertAlmostEqual(q['relaxed_net_ceiling'],.15)
