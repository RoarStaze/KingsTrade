import unittest
from horizons import anchored, grouped_splits, select_horizon, path_context

def bars(n=40):
    return {60*i:dict(t=60*i,end=60*(i+1),close=100+i*.01) for i in range(n)}

class HorizonTests(unittest.TestCase):
    def test_anchor_no_future(self):
        d=bars(); a=anchored(d,1800,900,100)
        d[1800]=dict(t=1800,end=1860,close=999)
        self.assertEqual(a,anchored(d,1800,900,100))
    def test_anchor_removes_constant_basis(self):
        d=bars()
        self.assertAlmostEqual(anchored(d,1800,900,100)[0],anchored(d,1800,900,110)[0])
    def test_invalid_open(self):
        self.assertIsNone(anchored(bars(),1800,1860,100))
    def test_same_market_no_split(self):
        rows=[dict(ticker=str(i),observed=i*900,settled=i*900+500) for i in range(1000)]
        tr,va,te=grouped_splits(rows,899100,0)
        self.assertFalse(set(r['ticker'] for r in tr)&set(r['ticker'] for r in va+te))
        self.assertLess(max(r['settled'] for r in tr),min(r['observed']-240 for r in va))
    def test_no_trade_baseline(self):
        self.assertIsNone(select_horizon({'a':dict(gain=.001,scenarios=[dict(pnl=-1,trades=40)]*4)}))
    def test_market_benchmark(self):
        self.assertIsNone(select_horizon({'a':dict(gain=-.001,scenarios=[dict(pnl=10,trades=40)]*4)}))
    def test_path_future_excluded(self):
        c=lambda t,p:dict(end_period_ts=t,yes_bid=dict(close_dollars=str(p-.01)),yes_ask=dict(close_dollars=str(p+.01)))
        a=[c(60,.4),c(120,.45),c(180,.5)]
        self.assertEqual(path_context(a,180,0),path_context(a+[c(240,.9)],180,0))
