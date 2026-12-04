import unittest
from king_forward_v2 import pack, signal, pilot_ready, validate_events, summarize

def rows(t=100.,price=100.,mid=.5):
    b=dict(request=t-.1,time=t,mid=mid,weighted_mid=mid,yes=[[.49,20]],no=[[.49,20]])
    return {k:dict(request=t-.1,time=t,book=b if k=='kalshi' else dict(mid=price,exchange_time=t-.5 if k=='bitstamp' else None)) for k in ('kalshi','binance','bitstamp','gemini')}

def window(i,cohort='pilot',paired=90,n=100):
    return dict(event='window',version='forward-v2',ticker='m'+str(i),cohort=cohort,close=1000+i*900,
        time=970+i*900,sample_count=n,paired_count=paired,decisions={})

def settlement(w):
    return dict(event='settlement',ticker=w['ticker'],time=w['close']+5,settlement_ts=w['close']+2,result='yes')

class ForwardV2Tests(unittest.TestCase):
    def test_primary_sources_required(self):
        r=rows(); s=pack(r,100.)
        self.assertTrue(s['paired'])
        self.assertIn('gemini',s)
        self.assertNotIn('coinbase',s)
        r['gemini']={'error':'HTTP 403'}
        r['kraken']=rows()['bitstamp']
        s=pack(r,100.)
        self.assertFalse(s['paired'])
        self.assertEqual(s['timing']['gemini']['error'],'HTTP 403')
    def test_skew_gate_unchanged(self):
        r=rows()
        r['gemini']['request']=99.9; r['gemini']['time']=100.8
        self.assertFalse(pack(r,100.8)['paired'])
    def test_usd_disagreement_neutral(self):
        a=pack(rows(100),100.); b=pack(rows(108,100.2),108.)
        self.assertGreater(signal(b,a,'usd'),.5)
        b['gemini']['mid']=99.8
        self.assertEqual(signal(b,a,'usd'),.5)
    def test_pilot_requires_twenty_settled_healthy_windows(self):
        ws=[window(i) for i in range(20)]
        self.assertFalse(pilot_ready(ws))
        es=[e for w in ws for e in (w,settlement(w))]
        self.assertTrue(pilot_ready(es))
        es[0]['paired_count']=79
        self.assertFalse(pilot_ready(es))
    def test_holdout_cannot_start_early(self):
        with self.assertRaises(ValueError): validate_events([window(0,'holdout')])
    def test_old_version_rejected(self):
        w=window(0); w['version']='forward-v1'
        with self.assertRaises(ValueError): validate_events([w])
    def test_report_keeps_incomplete_holdout_locked(self):
        es=[e for i in range(20) for w in [window(i)] for e in (w,settlement(w))]
        es.append(window(20,'holdout'))
        r=summarize(es)
        self.assertEqual(r['version'],'forward-v2')
        self.assertTrue(r['pilot_ready'])
        self.assertEqual(r['holdout']['markets'],1)
        self.assertIsNone(r['holdout']['report'])
