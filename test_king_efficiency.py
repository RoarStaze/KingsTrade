import unittest
from king_efficiency import oriented, price_bucket, grouped_residuals, corrected, design, fit_models, predict

def row(i=0,p=.7,y=1,h=8):
    return dict(ticker=str(i),observed=i*86400+1000,settled=i*86400+1600,horizon=h,
                outcome=y,target=dict(yes=p+.01,no=1-p+.01),early=dict(yes=p-.02+.01,no=1-p+.02+.01))

class EfficiencyTests(unittest.TestCase):
    def test_favorite_and_longshot_complement(self):
        a=oriented(row(), 'favorite')
        b=oriented(row(), 'longshot')
        self.assertAlmostEqual(a['prob']+b['prob'],1.)
        self.assertEqual(a['won']+b['won'],1)
        self.assertEqual(a['side'],'yes')
        self.assertEqual(oriented(row(p=.2,y=0),'favorite')['side'],'no')
    def test_bucket_boundary(self):
        self.assertEqual(price_bucket(.2),2)
        self.assertEqual(price_bucket(.999),9)
    def test_market_grouping(self):
        a=row(0,p=.7,y=1)
        b=dict(a,observed=a['observed']+60,horizon=7)
        g=grouped_residuals([a,b],'favorite','price')
        self.assertEqual(sum(v['markets'] for v in g.values()),1)
    def test_future_and_outcome_not_features(self):
        a=row()
        b=dict(a,outcome=0,next={'yes_worst':.99},settled=999999)
        self.assertEqual(design(a,'context'),design(b,'context'))
    def test_conservative_correction(self):
        self.assertAlmostEqual(corrected(.5,dict(markets=100,mean=.2,low=.1,high=.3,supported=True),'mean'),.6)
        self.assertAlmostEqual(corrected(.5,dict(markets=100,mean=.2,low=.1,high=.3,supported=True),'lower'),.55)
        self.assertEqual(corrected(.5,dict(markets=100,mean=.2,low=-.1,high=.3,supported=True),'lower'),.5)
        self.assertEqual(corrected(.5,None,'mean'),.5)
    def test_negative_residual_is_coherent(self):
        self.assertAlmostEqual(corrected(.7,dict(markets=100,mean=-.2,low=-.3,high=-.1,supported=True),'lower'),.65)
    def test_fit_excludes_unsettled(self):
        a=row(0)
        with self.assertRaises(ValueError): fit_models([a],a['settled'])
    def test_market_prediction(self):
        self.assertAlmostEqual(predict(row(p=.23),'market',{},{}),.23)
