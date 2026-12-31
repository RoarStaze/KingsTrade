import unittest
class EvidenceAuditTest(unittest.TestCase):
    def sample(self):
        return dict(replay=dict(markets=100,intents=5,supported=3,wins=2,pnl=.2,daily_net={'1':.3,'2':-.1},spent=.3,drawdown=.1),concentration=dict(net_without_biggest_win=-.05))
    def test_largest_day_and_largest_win_are_distinct(self):
        from king_evidence_audit import metric
        a=metric(self.sample())
        self.assertAlmostEqual(a['net_without_best_day'],-.1)
        self.assertEqual(a['net_without_biggest_win'],-.05)
        self.assertEqual(a['calendar_days'],2)
    def test_bad_daily_reconciliation_fails(self):
        from king_evidence_audit import metric
        a=self.sample();a['replay']['pnl']=.5
        with self.assertRaises(ValueError):metric(a)
    def test_zero_abstention_not_positive(self):
        from king_evidence_audit import pair_status
        a=metric_zero=dict(net=0,supported=0,net_without_best_day=0,net_without_biggest_win=0)
        b=dict(net=.2,supported=4,net_without_best_day=.01,net_without_biggest_win=.02)
        self.assertEqual(pair_status(a,b),dict(both_positive=False,both_positive_sans_largest_win=False,both_positive_sans_best_day=False,both_positive_sans_either=False))
