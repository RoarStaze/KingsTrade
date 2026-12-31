import unittest
from paper import fee
from king_matched_attribution import match_pairs, analyze

def fixtures():
    base=1790800200
    rows=[];quotes={};records=[]
    for name,offset,selected,mid,prior in (
        ('s1',0,True,.5,.6),('c1',0,False,.51,.61),
        ('s2',900,True,.5,.6),('c2',900,False,.49,.59),
        ('bad',0,False,.7,.8)):
        close=base+offset;at=close-120
        rows.append(dict(ticker=name,observed=close-480,settled=close+30,outcome=int(selected)))
        def candle(t,p):
            return dict(end_period_ts=t,yes_bid=dict(close_dollars=p-.01),yes_ask=dict(close_dollars=p+.01))
        quotes[name]=[candle(at-60,prior),candle(at,mid),candle(at+60,.6)]
        if selected:
            ask=mid+.01;price=round(ask+.03,4);cost=price+fee(10,price)/10
            records.append(dict(ticker=name,observed=at,horizon=2,side='yes',market=mid,
                probability=.8,won=1,ask=ask,price=price,cost=cost,net=1-cost,expected=.8-cost))
    return rows,quotes,{'diagnostic':{'fit':{'0.03':{'records':records}}}}

class MatchTests(unittest.TestCase):
    def test_outcomes_and_future_quotes_cannot_change_pairs(self):
        rows,q,m=fixtures();pairs=match_pairs(rows,q,m)
        self.assertEqual([(a['ticker'],b['ticker']) for a,b in pairs['fit']],[('s1','c1'),('s2','c2')])
        for r in rows:r.pop('outcome')
        for candles in q.values():candles.pop()
        for e in m['diagnostic']['fit']['0.03']['records']:e.pop('won')
        self.assertEqual(match_pairs(rows,q,m),pairs)
    def test_missing_post_quote_retains_settlement_pair(self):
        rows,q,m=fixtures();q['c1'].pop()
        v=analyze(rows,q,m)['parts']['fit']
        self.assertEqual(v['matched'],2)
        self.assertEqual(v['known_markout'],1)
        self.assertGreater(v['net_settlement']['selected'],0)
        self.assertLess(v['net_settlement']['control'],0)
        self.assertIsNone(v['net_settlement']['paired_difference']['low'])
    def test_one_control_cannot_be_reused(self):
        rows,q,m=fixtures()
        rows=[r for r in rows if r['ticker']!='c2'];q.pop('c2')
        p=match_pairs(rows,q,m)['fit']
        self.assertEqual(len(p),1)
        self.assertEqual(p[0][1]['ticker'],'c1')
