import unittest
import numpy as np
from king_distribution import path_sample, empirical_probability, conservative, max_price, bank, state

def series():
    return {i*60:dict(t=i*60,end=(i+1)*60,close=100+i*.02+(.1 if i%2 else 0.)) for i in range(90)}

class DistributionTests(unittest.TestCase):
    def test_final_minute_endpoints(self):
        d={0:dict(t=0,end=60,close=100.),60:dict(t=60,end=120,close=110.),120:dict(t=120,end=180,close=120.)}
        x=path_sample(d,60,2,181,1.)
        np.testing.assert_allclose(x,[np.log(1.1),np.log(1.2)])
        np.testing.assert_allclose(path_sample(d,60,1,121,1.),[0.,np.log(1.1)])
    def test_path_cutoff_and_gap(self):
        d=series()
        self.assertIsNone(path_sample(d,2400,2,2520,1.))
        del d[2460]
        self.assertIsNone(path_sample(d,2400,2,2521,1.))
    def test_state_ignores_future(self):
        d=series(); x=state(d,2400,1980,100.)
        d[2400]['close']=999.
        self.assertEqual(x,state(d,2400,1980,100.))
    def test_empirical_arithmetic_not_log_average(self):
        # At scale 1, mean of 0.5 and 1.6 is 1.05, not geometric mean.
        x=np.log(np.array([[.5,1.6],[.5,.5]]))
        self.assertAlmostEqual(empirical_probability(x,0.,1.,0.),.5)
    def test_empirical_distance_monotonic(self):
        x=np.array([[-1.,-1.],[0.,0.],[1.,1.]])
        self.assertGreater(empirical_probability(x,.001,.001,0.),empirical_probability(x,-.001,.001,0.))
    def test_conservative_value_never_crosses_market(self):
        self.assertEqual(conservative([.2,.8],.5),.5)
        self.assertAlmostEqual(conservative([.6,.7],.5),.6)
        self.assertAlmostEqual(conservative([.2,.3],.5),.3)
    def test_max_price_includes_fees_and_margin(self):
        from paper import fee
        p=max_price(.70,10,.03,.01)
        self.assertGreater(p,0.)
        self.assertLessEqual(p+.03+fee(10,round(p+.03,4))/10+.01,.70+1e-9)
    def test_bank_excludes_unsettled_and_duplicate(self):
        d=series()
        a=dict(ticker='x',observed=2400,horizon=2,settled=2530,strike=100.)
        self.assertEqual(bank([a],d,2530),{})
        with self.assertRaises(ValueError): bank([a,a],d,3000)
