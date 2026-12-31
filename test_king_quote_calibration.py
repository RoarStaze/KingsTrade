import unittest
from king_quote_calibration import market_windows, make_features, replay


def bar(t,b=.4,a=.42):
    return {'end_period_ts':t,'yes_bid':{'close_dollars':str(b),'low_dollars':str(b),'high_dollars':str(b)},'yes_ask':{'close_dollars':str(a),'low_dollars':str(a),'high_dollars':str(a)}}

class QuoteCalibrationTests(unittest.TestCase):
    def test_features_are_complement_symmetric(self):
        a=make_features(.7,.6,.02,8); b=make_features(.3,.4,.02,8)
        for x,y in zip(a,b): self.assertAlmostEqual(x,-y)

    def test_uses_only_prior_completed_interval_and_future_for_screen(self):
        close=1800; t=close-12*60
        r={'ticker':'m','observed':close-480,'settled':close+1,'outcome':1}
        bars=[bar(t-120,.3,.32),bar(t-60,.4,.42),bar(t,.8,.82),bar(t+60,.6,.62)]
        windows=market_windows(r,bars)['obs']; o=windows[0]
        self.assertEqual(o['at'],t); self.assertAlmostEqual(o['p'],.41);self.assertAlmostEqual(o['ask'],.42)
        self.assertAlmostEqual(o['future']['worst_yes'],.62)
        self.assertAlmostEqual(o['x'][2],.10)

    def test_unknown_execution_screen_does_not_retry(self):
        r={'ticker':'m','close':1800,'settled':1801,'y':1,'obs':[{'at':1000,'h':12,'p':.4,'ask':.41,'no':.61,'future':None},{'at':1060,'h':11,'p':.4,'ask':.41,'no':.61,'future':{'best_yes':.4,'worst_yes':.5}}]}
        x=replay([r],lambda o:.9,.01,'best')
        self.assertEqual((x['proposals'],x['missing'],x['supported'],x['pnl']),(1,1,0,0.))
