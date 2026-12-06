import unittest
import numpy as np
from king_market_residual import anchored, fit_offset, predict_offset, verify_controls

class ResidualTests(unittest.TestCase):
    def test_zero_residual_preserves_market(self):
        for p in (.01,.25,.5,.99):
            self.assertAlmostEqual(anchored(p,0.,1.),p)
            self.assertAlmostEqual(anchored(p,3.,0.),p)
    def test_shrinkage_and_bounds(self):
        self.assertLess(anchored(.4,.8,.25),anchored(.4,.8,1.))
        self.assertGreater(anchored(.4,.8,.25),.4)
        self.assertGreater(anchored(.01,-100,1.),0)
        self.assertLess(anchored(.99,100,1.),1)
        self.assertAlmostEqual(anchored(.4,2,1),anchored(.4,20,1))
    def test_invalid_inputs(self):
        for p,d,s in [(0,1,1),(.5,float('nan'),1),(.5,1,1.1)]:
            with self.assertRaises(ValueError): anchored(p,d,s)
    def test_offset_fits_known_residual(self):
        x=np.zeros((120,1))
        market=np.full(120,.2)
        y=np.array([1]*60+[0]*60)
        model=fit_offset(x,market,y,np.ones(120))
        self.assertGreater(predict_offset(model,[0],.2,1.),.2)
        self.assertAlmostEqual(predict_offset(model,[0],.2,0.),.2)
    def test_no_market_signal_does_not_move_anchor(self):
        model=fit_offset(np.zeros((100,1)),np.full(100,.4),np.array([1]*40+[0]*60),np.ones(100))
        self.assertAlmostEqual(predict_offset(model,[0],.4,1.),.4,places=6)
    def test_baseline_reproduction_rejects_difference(self):
        row=dict(reserve=.01,screen='through',trades=20,pnl=1.,proposed=21)
        r=dict(coverage={'fit':1},qualified=0,selected_policy=None,results={'test':{'raw':[row]}})
        self.assertTrue(verify_controls(r,r))
        wrong=dict(r,results={'test':{'raw':[dict(row,pnl=2.)]}})
        with self.assertRaises(ValueError): verify_controls(r,wrong)
