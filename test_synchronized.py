import unittest
from synchronized import features, split, choose_policy, replay

def row(**kw):
    r=dict(ticker='a',observed=100,settled=600,outcome=1,x=[.8,.01,.02,.03,.04,.05,.06,.07],early=dict(ts=40,yes=.45,no=.57),target=dict(ts=100,yes=.51,no=.51),next=dict(ts=160,yes_worst=.6,no_worst=.6))
    r.update(kw); return r

class SynchronizedTests(unittest.TestCase):
    def test_no_future_or_label_features(self):
        a=row(); b=row(outcome=0,settled=700,next=dict(ts=160,yes_worst=.1,no_worst=.9))
        self.assertEqual(features(a),features(b))
    def test_target_alignment(self):
        a=row(); a['target']['ts']=99
        with self.assertRaises(ValueError): features(a)
    def test_market_move(self):
        a=row(); self.assertAlmostEqual(features(a)[-1],.06)
    def test_embargo(self):
        rows=[row(ticker=str(i),observed=i*1000,settled=i*1000+500) for i in range(500)]
        rows[299]['settled']=300000
        tr,va,te=split(rows)
        self.assertEqual(len(tr),299)
        self.assertLess(max(r['settled'] for r in tr),va[0]['observed'])
        self.assertLess(max(r['settled'] for r in va),te[0]['observed'])
    def test_no_trade_fallback(self):
        self.assertIsNone(choose_policy({'bad':dict(brier=.15,scenarios=[dict(pnl=-1,trades=30)]*4)},.17))
    def test_market_benchmark_required(self):
        self.assertIsNone(choose_policy({'bad':dict(brier=.18,scenarios=[dict(pnl=10,trades=30)]*4)},.17))
    def test_choose(self):
        self.assertEqual(choose_policy({'good':dict(brier=.15,scenarios=[dict(pnl=10,trades=30)]*4)},.17),'good')
    def test_limit_reject(self):
        a=row(); r=replay([a],[.8],.01,True)
        self.assertEqual(r['proposed'],1); self.assertEqual(r['trades'],0)
    def test_no_trade(self):
        self.assertEqual(replay([row()],[None],.01,False)['pnl'],0)
