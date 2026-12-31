import unittest,math
from king_conditional_price_band import price_band,fit_band,predict_band
class ConditionalPriceBandTest(unittest.TestCase):
    def test_fixed_bands_and_shrink(self):
        x=[math.log(p/(1-p)) for p in (.05,.2,.5,.8,.95)]
        self.assertEqual([price_band(v) for v in x],list(range(5)))
        m=fit_band([0.]*100,[1]*60+[0]*40,[1.]*100)
        self.assertGreater(predict_band(0.,m),.5)
        self.assertLess(predict_band(0.,m),.6)
