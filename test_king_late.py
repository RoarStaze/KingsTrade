import unittest
from king_late import first_events, forecast, delayed_rows, diagnostic, qualifies

def row(t=1000,p=.75,mid=.50,h=3,ticker='a',outcome=1):
    return dict(ticker=ticker,observed=t,settled=t+h*60+10,horizon=h,outcome=outcome,
        target=dict(ts=t,yes=mid+.01,no=1-mid+.01),
        next=dict(ts=t+60,yes=.53,no=.49,yes_worst=.60,no_worst=.55),
        x=[p,.001,.002,0.,0.,0.,0.,.002])

class LateTests(unittest.TestCase):
    def test_first_late_trigger_is_frozen(self):
        a=row(); b=row(1060,p=.95,h=2)
        self.assertEqual(first_events([b,a]),[(a,'yes')])
    def test_earlier_and_small_gap_not_events(self):
        self.assertEqual(first_events([row(h=4),row(1060,p=.60,h=2)]),[])
    def test_no_side_and_no_future(self):
        a=row(p=.20); b=dict(a,outcome=0,next=None)
        self.assertEqual(first_events([a])[0][1],'no')
        self.assertEqual(forecast([a],'raw'),forecast([b],'raw'))
    def test_non_event_market_probability(self):
        a=row(p=.55)
        self.assertAlmostEqual(forecast([a],'raw')[0],.5)
    def test_delayed_screen_uses_only_next_close(self):
        a=row(); b=delayed_rows([a])[0]
        self.assertEqual(b['next']['yes_worst'],.53)
        self.assertEqual(a['next']['yes_worst'],.60)
        self.assertEqual(b['observed'],a['observed'])
    def test_delayed_rejects_wrong_timestamp(self):
        a=row(); a['next']['ts']=1061
        self.assertIsNone(delayed_rows([a])[0]['next'])
    def test_diagnostic_counts_missing_not_fill(self):
        a=row(); a['next']=None
        d=diagnostic([a],.03)
        self.assertEqual(d['markets'],1)
        self.assertEqual(d['missing_next'],1)
        self.assertEqual(d['next_close_supported'],0)
    def test_calibration_gate_does_not_accept_sparse_profit(self):
        good=dict(trades=19,pnl=50,ci_low=1,days=10)
        self.assertFalse(qualifies([good]*4))
