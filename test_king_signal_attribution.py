import copy
import unittest
from datetime import datetime,timezone
from paper import fee
from king_signal_attribution import audit

def fixtures(side='no'):
    close=1790800200 # synthetic pre-protection round
    at=close-120
    row=dict(ticker='synthetic',observed=close-480,settled=close+30,outcome=0)
    def candle(t,mid):
        return dict(end_period_ts=t,yes_bid=dict(close_dollars=mid-.01),yes_ask=dict(close_dollars=mid+.01))
    quotes={'synthetic':[candle(at-60,.5),candle(at,.6),candle(at+60,.7)]}
    probability=.7
    market=.4 if side=='no' else .6
    ask=market+.01
    price=round(ask+.03,4)
    cost=price+fee(10,price)/10
    y=int(side=='no')
    e=dict(ticker='synthetic',observed=at,horizon=2,side=side,ask=ask,market=market,probability=probability,won=y,price=price,cost=cost,net=y-cost,expected=probability-cost)
    original={'diagnostic':{'fit':{'0.03':{'records':[e]}}}}
    return [row],quotes,original

class AttributionTests(unittest.TestCase):
    def test_no_is_oriented_and_markout_is_not_settlement(self):
        r=audit(*fixtures())['parts']['fit']['matched']
        self.assertEqual(r['n'],1)
        self.assertAlmostEqual(r['avg_prior'],.5)
        self.assertAlmostEqual(r['avg_now'],.4)
        self.assertAlmostEqual(r['avg_next'],.3)
        self.assertAlmostEqual(r['next_markout']['mean'],-.1)
        self.assertAlmostEqual(r['settlement_win'],1)
        self.assertAlmostEqual(r['gross_settlement'],.59)
        self.assertAlmostEqual(r['net_settlement'],1-(.44+fee(10,.44)/10))
        self.assertIsNone(r['next_markout']['low']) # one day is descriptive, not uncertainty
    def test_yes_is_oriented(self):
        r=audit(*fixtures('yes'))['parts']['fit']['matched']
        self.assertAlmostEqual(r['next_markout']['mean'],.1)
        self.assertEqual(r['settlement_win'],0)
    def test_missing_future_does_not_become_zero_markout(self):
        rows,q,m=fixtures();q['synthetic'].pop()
        r=audit(rows,q,m)['parts']['fit']
        self.assertEqual(r['original'],1)
        self.assertEqual(r['missing'],1)
        self.assertEqual(r['matched']['n'],0)
    def test_reject_result_and_price_mismatch(self):
        for key,value in [('won',0),('market',.39),('cost',.3),('horizon',3)]:
            rows,q,m=fixtures();m['diagnostic']['fit']['0.03']['records'][0][key]=value
            with self.assertRaises(ValueError):audit(rows,q,m)
    def test_reject_duplicate_and_protected_market(self):
        rows,q,m=fixtures()
        rec=m['diagnostic']['fit']['0.03']['records'][0]
        m['diagnostic']['validation']={'0.03':{'records':[copy.deepcopy(rec)]}}
        with self.assertRaises(ValueError):audit(rows,q,m)
        rows,q,m=fixtures()
        rows[0]['settled']=datetime(2026,12,3,tzinfo=timezone.utc).timestamp()
        with self.assertRaises(ValueError):audit(rows,q,m)
