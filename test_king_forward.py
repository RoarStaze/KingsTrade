import unittest
from king_forward import usd_book, paired, signal, depth_cost, decide, checks, summarize

def spot(mid):
    return dict(mid=mid,bids=[[mid-.5,2]],asks=[[mid+.5,2]])

def sample(t,price=100.,mid=.5):
    return dict(time=t,request=t-.2,book=dict(request=t-.2,time=t,mid=mid,weighted_mid=mid,
        yes=[[mid-.01,20]],no=[[1-mid-.01,20]]),
        coinbase=spot(price),bitstamp=spot(price),binance=spot(price),paired=True)

class ForwardTests(unittest.TestCase):
    def test_bad_crossed_usd(self):
        with self.assertRaises(ValueError): usd_book(dict(bids=[['101','2']],asks=[['100','1']]))
    def test_stale_exchange_timestamp(self):
        with self.assertRaises(ValueError): usd_book(dict(bids=[['99','2']],asks=[['101','1']],microtimestamp='1000000'),received=10.)
    def test_pair_receipt_skew(self):
        self.assertFalse(paired([dict(request=1,time=1.2),dict(request=2.1,time=2.3)]))
        self.assertTrue(paired([dict(request=1,time=1.2),dict(request=1.1,time=1.3)]))
    def test_signal_uses_agreeing_usd_returns(self):
        a=sample(10,100); b=sample(18,100.2)
        self.assertGreater(signal(b,a,'usd'),.5)
        b['bitstamp']=spot(99.8)
        self.assertEqual(signal(b,a,'usd'),.5)
    def test_signal_rejects_future_prior(self):
        self.assertIsNone(signal(sample(10),sample(11),'usd'))
    def test_depth_walk_and_fee(self):
        b=dict(no=[[.60,2],[.59,3]],yes=[[.39,5]])
        self.assertIsNone(depth_cost(b,'yes',5,.40))
        c=depth_cost(b,'yes',5,.41)
        self.assertAlmostEqual(c['vwap'],.406)
        self.assertAlmostEqual(c['cost'],2.13)
    def test_decision_uses_fixed_max_price(self):
        a=decide(sample(10),.8,2000.)
        self.assertEqual(a['side'],'yes')
        self.assertAlmostEqual(a['limit'],.52)
    def test_delayed_snapshot_cannot_precede_arrival(self):
        t=dict(side='yes',quantity=2,limit=.52)
        a=checks([sample(10.9),sample(11.5),sample(15)],10,t)
        self.assertEqual(a['1']['time'],11.5)
        self.assertIsNone(a['3'])
    def test_summary_rejects_orphan_settlement(self):
        with self.assertRaises(ValueError): summarize([dict(event='settlement',ticker='x',result='yes',time=200)])
