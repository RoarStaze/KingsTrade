import unittest,math
from datetime import datetime,timezone
from king_debit_offline import ticker_for,validate_score_time,print_window,observation_options

class OfflineTests(unittest.TestCase):
    def test_time_protection(self):
        with self.assertRaises(ValueError):validate_score_time(datetime(2027,1,30,tzinfo=timezone.utc).timestamp())
        validate_score_time(datetime(2027,2,1,tzinfo=timezone.utc).timestamp())
    def test_print_clock_bounds(self):
        c=1000.
        def p(t,i):return dict(id=i,side='yes',yes='.5',no='.5',qty='.1',event=t,received=t+.01,block=False)
        self.assertEqual(print_window([p(1001.,'a')],c, 'post', 1005.),{'yes':[['0.5','0.1']],'no':[]})
        with self.assertRaises(ValueError):print_window([p(1000.9,'a')],c,'post',1005.)
        with self.assertRaises(ValueError):print_window([p(1005.,'a')],c,'post',1006.)
        with self.assertRaises(ValueError):print_window([p(999.,'a'),p(999.5,'a')],c,'pre',1000.5)
    def test_ticker_grid(self):
        c=datetime(2027,1,25,tzinfo=timezone.utc).timestamp()
        self.assertEqual(ticker_for(c),'KXBTC15M-27JAN241900-00')
        with self.assertRaises(ValueError):ticker_for(c+1)

    def test_label_free_and_preprint_alignment(self):
        t=datetime(2027,1,25,tzinfo=timezone.utc).timestamp()-240
        p=dict(id='p',side='yes',yes='.6',no='.4',qty='2',event=t-1,received=t-.5,block=False)
        z=math.log(.6/.4);f=[0.]*28
        f[5]=z;f[6]=.05;f[7]=1.;f[8]=math.log1p(2);f[10]=0.;f[12]=1.;f[14]=.001;f[15]=.0001
        r=dict(ticker=ticker_for(t+240),close=t+240,checkpoint=t,sealed_at=t+.2,feature_available_at=t+.1,quote_end=t-60,btc_end=t-.001,btc_available_at=t+.1,
               provenance_sha256='a'*64,p=.6,stale=.55,sigma=.0001,market=f[:5],full=f,pre_prints=[p])
        model=dict(support=dict(kind='constant',value=.8),conditional=dict(kind='constant',value=.7))
        out=observation_options(r,'centicent',model)
        self.assertEqual(len(out['options']),1);self.assertNotIn('won',out['options'][0])
        with self.assertRaises(ValueError):observation_options(dict(r,y=1),'centicent',model)
        with self.assertRaises(ValueError):observation_options(dict(r,sealed_at=t+1),'centicent',model)
