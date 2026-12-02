import unittest
from prospective import spot_book, trades_summary, choose_sample, depth_check, signal, summarize

def book(t,b=.49,a=.51):
    return dict(request=t,time=t+.1,yes=[(.49,20),(.48,10)],no=[(1-a,3),(.47,10)],mid=(b+a)/2,weighted_mid=.505)

class ProspectiveTests(unittest.TestCase):
    def test_spot_crossed(self):
        with self.assertRaises(ValueError): spot_book({'bids':[['101','1']],'asks':[['100','1']],'lastUpdateId':1})
    def test_trade_clock_and_sign(self):
        rows=[dict(a=1,T=99000,p='100',q='2',m=False),dict(a=2,T=99500,p='100',q='1',m=True),dict(a=3,T=101000,p='100',q='100',m=False)]
        s=trades_summary(rows,100)
        self.assertAlmostEqual(s['imbalance'],1/3)
        self.assertEqual(s['count'],2)
    def test_late_sample_rejected(self):
        self.assertIsNone(choose_sample([book(104)],100,1))
    def test_no_pre_latency_sample(self):
        self.assertIsNone(choose_sample([book(100.9)],100,1))
    def test_depth_partial_rejected(self):
        self.assertIsNone(depth_check(book(103),dict(side='yes',quantity=4,price=.51)))
    def test_depth_vwap_and_limit(self):
        b=book(103)
        v=depth_check(b,dict(side='yes',quantity=5,price=.53))
        self.assertAlmostEqual(v['vwap'],.518)
        self.assertAlmostEqual(v['cost'],2.68)
    def test_signal_no_future(self):
        self.assertIsNone(signal(dict(book=book(100),spot=dict(mid=100),time=100.1),dict(book=book(101),spot=dict(mid=99),time=101.1)))
    def test_report_distinguishes_missing(self):
        e=dict(event='window',ticker='x',decision=dict(p=.7,mid=.6,trade=dict(side='yes',quantity=1,price=.6)),checks={'1':None,'3':dict(status='NO_DEPTH'),'5':dict(status='DEPTH_SUPPORTED',cost=.61),'10':None})
        r=summarize([e,dict(event='settlement',ticker='x',result='yes')])
        self.assertEqual(r['scenarios']['1']['missing'],1)
        self.assertEqual(r['scenarios']['3']['rejected'],1)
        self.assertAlmostEqual(r['scenarios']['5']['pnl'],.39)
