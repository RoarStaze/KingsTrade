import unittest
from king_resilient import normalize, evaluate_group, choose, SOURCES, eligible

def response(mid=100.,start=10.,end=10.2):
    return dict(request=start,time=end,book=dict(mid=mid,exchange_time=None))

class ResilientTests(unittest.TestCase):
    def test_kraken_pair_and_level_timestamps(self):
        raw={'error':[],'result':{'XXBTZUSD':{'bids':[['99','2',1]],'asks':[['101','3',1]]}}}
        b=normalize('kraken',raw,10.,10.2)
        self.assertEqual(b['mid'],100.)
        self.assertIsNone(b['exchange_time'])
        raw['result']['OTHER']=raw['result']['XXBTZUSD']
        with self.assertRaises(ValueError): normalize('kraken',raw,10.,10.2)
    def test_gemini_dummy_time_not_used(self):
        b=normalize('gemini',{'bids':[{'price':'99','amount':'2','timestamp':'1'}],'asks':[{'price':'101','amount':'3','timestamp':'1'}]},10.,10.2)
        self.assertEqual(b['mid'],100.)
        self.assertIsNone(b['exchange_time'])
    def test_coinbase_product_and_freshness(self):
        b={'product_id':'BTC-USD','bids':[{'price':'99','size':'2'}],'asks':[{'price':'101','size':'3'}],'time':'1970-01-01T00:00:10Z'}
        self.assertEqual(normalize('coinbase_public',{'pricebook':b},10.,10.2)['mid'],100.)
        with self.assertRaises(ValueError): normalize('coinbase_public',{'pricebook':b},20.,20.2)
        b['product_id']='ETH-USD'
        with self.assertRaises(ValueError): normalize('coinbase_public',{'pricebook':b},10.,10.2)
    def test_pair_requires_all_four_sources_and_unchanged_skew(self):
        r={s:response() for s in ('kalshi','binance','kraken','bitstamp')}
        self.assertTrue(evaluate_group(r,('kraken','bitstamp'))['accepted'])
        r['bitstamp']=response(end=11.1)
        self.assertFalse(evaluate_group(r,('kraken','bitstamp'))['accepted'])
        del r['bitstamp']
        self.assertFalse(evaluate_group(r,('kraken','bitstamp'))['accepted'])
    def test_two_distinct_usd_venues_required(self):
        r={s:response() for s in SOURCES}
        with self.assertRaises(ValueError): evaluate_group(r,('kraken','kraken'))
        with self.assertRaises(ValueError): evaluate_group(r,('kraken','binance'))
    def test_gate_and_ranking(self):
        a=dict(attempts=20,accepted=16,paired_fraction=.8,receipt_skew_ms={'p95':400})
        b=dict(a,accepted=15,paired_fraction=.75)
        c=dict(a,receipt_skew_ms={'p95':200})
        self.assertTrue(eligible(a)); self.assertFalse(eligible(b))
        self.assertEqual(choose({'cold:kraken:bitstamp':a,'persistent:kraken:bitstamp':c,'bad':b}),'persistent:kraken:bitstamp')
        self.assertIsNone(choose({'bad':b}))
