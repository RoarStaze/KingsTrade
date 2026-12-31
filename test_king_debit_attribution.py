import unittest
from king_debit_attribution import tape,metrics

class DebitAttributionTests(unittest.TestCase):
    def test_tape_decomposition_and_hold(self):
        a=dict(side='yes',price=.5,p=.8,s=.9,cost=.5,qty=.1,debit=.05,supported=True,won=1)
        rows=[dict(at=1,close=10,receipt=12,options=[a]),dict(at=11,close=20,receipt=22,options=[a]),dict(at=13,close=30,receipt=32,options=[dict(a,won=0)])]
        t=metrics(tape(rows))
        self.assertEqual(t['intents'],2);self.assertEqual(t['wins'],1)
        self.assertAlmostEqual(t['pnl'],0)
        self.assertAlmostEqual(t['pnl']-t['expected'],t['support_effect']+t['win_effect'])
        self.assertAlmostEqual(t['net_without_biggest_win'],-.05)
    def test_empty(self):
        t=metrics([]);self.assertIsNone(t['largest_win_share']);self.assertIsNone(t['leave_one_win_out_range'])
