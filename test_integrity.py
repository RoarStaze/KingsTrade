import unittest
from integrity import window, execution, replay, aligned_prices

def candle(t,b=.49,a=.51,low=.45,high=.55):
    return dict(end_period_ts=t,yes_bid=dict(close_dollars=str(b),low_dollars=str(low)),yes_ask=dict(close_dollars=str(a),high_dollars=str(high)))

class IntegrityTests(unittest.TestCase):
    def test_exact_windows(self):
        w=window([candle(40),candle(100),candle(160)],100)
        self.assertEqual(w['early']['ts'],40)
        self.assertEqual(w['target']['ts'],100)
        self.assertAlmostEqual(w['next']['no_worst'],.55)
    def test_missing_window(self):
        self.assertIsNone(window([candle(40),candle(160)],100))
    def test_duplicate(self):
        with self.assertRaises(ValueError): window([candle(40),candle(100),candle(100),candle(160)],100)
    def test_invalid(self):
        self.assertIsNone(window([candle(40),candle(100,b=.7),candle(160)],100))
    def test_future_candle_excluded(self):
        self.assertEqual(aligned_prices({0:(1,59999),60:(2,119999),120:(3,179999)},120),{0:1,60:2})
    def test_no_fill_on_adverse_move(self):
        t=dict(side='yes',quantity=10,price=.52,cost=5.38,fee=.18,edge=.28)
        self.assertIsNone(execution(t,dict(yes_worst=.55,no_worst=.55),.8,2000))
    def test_limit_fill(self):
        t=dict(side='no',quantity=10,price=.56,cost=5.78,fee=.18,edge=.24)
        self.assertEqual(execution(t,dict(yes_worst=.60,no_worst=.55),.2,2000),t)
    def test_same_side_no_future_selection(self):
        r=dict(ticker='a',observed=100,settled=600,outcome=1,p=.8,p_early=.8,early=dict(ts=40,yes=.51,no=.51),target=dict(ts=100,yes=.51,no=.51),next=dict(ts=160,yes_worst=.60,no_worst=.51))
        result=replay([r],'target_limit',.01)
        self.assertEqual(result['proposed'],1)
        self.assertEqual(result['trades'],0)
        self.assertEqual(result['pnl'],0)
