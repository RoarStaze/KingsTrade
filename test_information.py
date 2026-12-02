import unittest
from information import parse_kline, flow_features, basis_features, cross_features, eligible_group

def bar(t,close=100,vol=10,buy=7,trades=10):
    return dict(t=t,end=t+60,close=close,high=close+1,low=close-1,volume=vol,buy=buy,trades=trades)

class InformationTests(unittest.TestCase):
    def test_ms_and_us(self):
        for unit in (1000,1000000):
            k=[1800000000*unit,'100','101','99','100','10',1800000060*unit-1,'1000',10,'7','700','0']
            self.assertEqual(parse_kline(k)['end'],1800000060)
            self.assertEqual(parse_kline(k)['buy'],7)
    def test_invalid_buy_volume(self):
        k=[1800000000000,'100','101','99','100','10',1800000059999,'1000',10,'11','700','0']
        self.assertIsNone(parse_kline(k))
    def test_flow_no_future(self):
        a={i*60:bar(i*60) for i in range(30)}
        b=dict(a); b[1800]=bar(1800,buy=0)
        self.assertEqual(flow_features(a,1800),flow_features(b,1800))
        self.assertAlmostEqual(flow_features(a,1800)[0],.4)
    def test_flow_gap(self):
        a={i*60:bar(i*60) for i in range(30)}; del a[1740]
        self.assertIsNone(flow_features(a,1800))
    def test_basis_same_close(self):
        a={i*60:bar(i*60) for i in range(30)}
        b={i*60:bar(i*60,close=101) for i in range(30)}
        self.assertAlmostEqual(basis_features(a,b,1800)[0],.009950330853168092)
    def test_cross_completed_bucket(self):
        a={i*60:bar(i*60) for i in range(40)}
        c={900:101,1200:101,1500:101,1800:1000}
        self.assertAlmostEqual(cross_features(a,c,1860)[0],.009950330853168092)
    def test_coverage(self):
        self.assertFalse(eligible_group([{'flow':[1]},{'flow':None}], 'flow'))
        self.assertTrue(eligible_group([{'flow':[1]}]*100,'flow'))
