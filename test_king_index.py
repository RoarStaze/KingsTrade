import unittest
from king_index import parse_coinbase, parse_bitstamp, composite, reference, forecasts, choose_groups

def bar(t,p):
    return dict(t=t,end=t+60,close=p)

def series(scale=1.):
    return {60*i:bar(60*i,scale*(100+((i%3)-1)*.1+i*.02)) for i in range(60)}

class IndexTests(unittest.TestCase):
    def test_coinbase_parser(self):
        self.assertEqual(parse_coinbase([60,99,102,100,101,3]),bar(60,101.))
        self.assertIsNone(parse_coinbase([61,99,102,100,101,3]))
    def test_bitstamp_parser(self):
        self.assertEqual(parse_bitstamp(dict(timestamp='60',low='99',high='102',open='100',close='101',volume='3')),bar(60,101.))
        self.assertIsNone(parse_bitstamp(dict(timestamp='60',low='99',high='102',open='100',close='103',volume='3')))
    def test_composite_no_forward_fill(self):
        a={0:bar(0,100),60:bar(60,101)}
        b={0:bar(0,102)}
        self.assertEqual(composite(a,b),{0:bar(0,101)})
    def test_causal_reference(self):
        a=series(); b=series(1.001); x=reference(a,b,2400,1980,100.)
        self.assertIsNotNone(x)
        a[2400]=bar(2400,9999); b[2400]=bar(2400,1)
        self.assertEqual(reference(a,b,2400,1980,100.),x)
    def test_no_stale_reference(self):
        a=series(); b=series(); del a[2340]
        self.assertIsNone(reference(a,b,2400,1980,100.))
    def test_forecasts_shrink_toward_market(self):
        r=dict(ref=dict(additive_distance=.005,raw_distance=.005,sigma=.001,divergence=.0001),horizon=3,target=dict(yes=.51,no=.51))
        p=forecasts([r],'anchor',0.)[0]
        q=forecasts([r],'blend',0.)[0]
        self.assertAlmostEqual(q,(p+.5)/2)
    def test_source_gate_does_not_select_using_test(self):
        c={'coinbase':{'fit':.99,'calibration':.99,'validation':.99,'test':0.},
           'bitstamp':{'fit':.7,'calibration':1.,'validation':1.,'test':1.}}
        self.assertEqual(choose_groups(c),['coinbase'])
