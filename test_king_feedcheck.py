import unittest
from king_feedcheck import analyze, ready

SOURCES=('kalshi','coinbase','bitstamp','binance')
def sample():
    return dict(request=100.,time=100.4,paired=True,
        timing={k:dict(request=100.,time=100.4) for k in SOURCES},
        book={},coinbase={'exchange_time':100.},bitstamp={'exchange_time':100.},binance={})

class FeedCheckTests(unittest.TestCase):
    def test_parser_errors_are_separate_from_transport(self):
        s=sample(); s['paired']=False; del s['bitstamp']
        s['timing']['bitstamp_parse_error']='Stale or future exchange timestamp'
        a=analyze([s])
        self.assertEqual(a['sources']['bitstamp']['parse_errors'],1)
        self.assertEqual(a['sources']['bitstamp']['transport_errors'],0)
        self.assertEqual(a['sources']['bitstamp']['errors']['Stale or future exchange timestamp'],1)
    def test_transport_failure_count(self):
        s=sample(); s['paired']=False; del s['coinbase']
        s['timing']['coinbase']['error']='HTTP Error 429: Too Many Requests'
        self.assertEqual(analyze([s])['sources']['coinbase']['transport_errors'],1)
    def test_skew_distinguished_from_missing_feed(self):
        s=sample(); s['paired']=False
        s['timing']['coinbase']['time']=101.3; s['time']=101.3
        a=analyze([s])
        self.assertEqual(a['rejections']['receipt_skew'],1)
        self.assertEqual(a['rejections'].get('missing_feed',0),0)
    def test_recorded_pair_mismatch_fails_gate(self):
        s=sample(); s['paired']=False
        a=analyze([s]*20)
        self.assertEqual(a['rejections']['flag_mismatch'],20)
        self.assertFalse(ready(a))
    def test_gate_requires_sample_count_and_coverage(self):
        self.assertFalse(ready(analyze([sample()])))
        self.assertTrue(ready(analyze([sample()]*20)))
        s=sample(); s['paired']=False; del s['book']
        self.assertFalse(ready(analyze([sample()]*15+[s]*5)))
    def test_latency_and_timestamp_are_measured(self):
        a=analyze([sample()])
        self.assertAlmostEqual(a['sources']['kalshi']['rtt_ms']['p95'],400.)
        self.assertAlmostEqual(a['sources']['bitstamp']['exchange_age_ms']['p95'],400.)
