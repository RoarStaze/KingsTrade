import unittest
from king_value import entry, scan, select, bucket, calibration

def row(t,yes=.41,no=.61):
    return dict(ticker='a',observed=t,settled=900,horizon=12 if t==60 else 11,outcome=1,target=dict(yes=yes,no=no),next=dict(yes_worst=.43,no_worst=.64))

class KingValueTests(unittest.TestCase):
    def test_high_confidence_is_not_value(self):
        self.assertIsNone(entry(row(60,.95,.11),.90,0.,2000,.01,.01))
    def test_expensive_yes_can_mean_cheap_no(self):
        self.assertEqual(entry(row(60,.95,.07),.90,0.,2000,.01,.01)['side'],'no')
    def test_low_confidence_can_be_value(self):
        r=row(60,.25,.77)
        t=entry(r,.40,0.,2000,.01,.01)
        self.assertEqual(t['side'],'yes')
        self.assertGreater(t['edge'],.10)
        self.assertLessEqual(t['cost'],40)
    def test_no_side(self):
        self.assertEqual(entry(row(60,.81,.21),.60,0.,2000,.01,.01)['side'],'no')
    def test_fee_rejects_apparent_edge(self):
        self.assertIsNone(entry(row(60,.50,.52),.525,0.,2000,.01,.001))
    def test_uncertainty_blocks_trade(self):
        self.assertIsNone(entry(row(60,.25,.77),.40,.15,2000,.01,.01))
    def test_first_opportunity_not_best_hindsight(self):
        rs=[row(60),row(120)]
        report=scan(rs,[.65,.90],None,.01,.01,False)
        self.assertEqual(report['trades'],1)
        self.assertEqual(report['entries'][0]['observed'],60)
    def test_missing_future_does_not_skip_signal(self):
        r=row(60); r['next']=None
        report=scan([r],[.65],None,.01,.01,True)
        self.assertEqual(report['proposed'],1)
        self.assertEqual(report['missing'],1)
        self.assertEqual(report['trades'],0)
    def test_profit_not_brier_gate(self):
        good=dict(pnl=10,trades=30,roi=.1,days=5,ci_low=.01)
        self.assertEqual(select({'a':dict(scenarios=[good]*4,brier_gain=-.1)}),'a')
    def test_sparse_bucket_rejected(self):
        r=row(60,.25,.77)
        c=calibration([r],[.40])
        self.assertNotIn(bucket(r,.40,'yes'),c)
