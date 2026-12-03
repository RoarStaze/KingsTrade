import unittest
from king_execution import parse_trade, parse_second, pre_features, markouts, reconstruct, select_supported

def event():
    return dict(ticker='a',observed=1000,horizon=3,side='no',ask=.31,market=.30,probability=.60,won=1)

def second(t,close=100.):
    return dict(t=t,end=t+1,close=close,volume=2.,buy=1.5,trades=3)

def trade(t,p=.70,side='yes',i='a'):
    return dict(t=t,p=p,qty=2.,side=side,id=i)

class ExecutionTests(unittest.TestCase):
    def test_parse_fractional_trade(self):
        x=parse_trade(dict(trade_id='x',ticker='a',count_fp='1.25',yes_price_dollars='.70',no_price_dollars='.30',taker_side='yes',created_time='1970-01-01T00:16:39.500Z'),'a')
        self.assertEqual(x['qty'],1.25)
        self.assertEqual(x['t'],999.5)
    def test_mismatched_ticker_rejected(self):
        with self.assertRaises(ValueError):
            parse_trade(dict(ticker='b'),'a')
    def test_second_must_be_closed(self):
        self.assertIsNone(parse_second([1000000,'100','100','100','100','2',1001000,'200',3,'1.5']))
    def test_pre_features_exclude_future_and_boundary(self):
        e=event(); b=[second(t) for t in range(939,999)]
        k=[trade(980,i='a'),trade(998,i='b')]
        x=pre_features(e,b,k)
        self.assertIsNotNone(x)
        self.assertEqual(x,pre_features(e,b+[second(999,1000),second(1000,2000)],k+[trade(999,.01),trade(1001,.99)]))
    def test_missing_second_rejects(self):
        self.assertIsNone(pre_features(event(),[second(t) for t in range(940,999)],[trade(998)]))
    def test_no_recent_trade_rejects(self):
        self.assertIsNone(pre_features(event(),[second(t) for t in range(939,999)],[trade(950)]))
    def test_markout_is_side_oriented_and_not_fill(self):
        e=event(); m=markouts(e,[trade(1000,.99),trade(1003,.80),trade(1004,.40)])
        self.assertAlmostEqual(m['3']['price'],.20)
        self.assertAlmostEqual(m['3']['change'],-.11)
        self.assertNotIn('fill',m['3'])
    def test_reconstruction_preserves_side_and_cost(self):
        e=event(); r=reconstruct(e,1190,None)
        self.assertAlmostEqual(r['target']['no'],.31)
        self.assertAlmostEqual(r['target']['yes'],.71)
        self.assertEqual(r['outcome'],0)
    def test_gate_rejects_no_support(self):
        good=dict(trades=30,pnl=20,roi=.2,ci_low=1,days=10)
        self.assertIsNone(select_supported({'a':dict(calibration_supported=False,scenarios=[good]*4)}))
