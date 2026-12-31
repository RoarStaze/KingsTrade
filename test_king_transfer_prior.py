import unittest
import numpy as np
from king_transfer_prior import examples,fit_stage,predict_stage

class PriorTests(unittest.TestCase):
 def test_market_weights_and_shared_features(self):
  x=[1.,2.,3.,4.,5.,6.,7.,8.,1.,2.,3.]
  r=[dict(options=[dict(x=x,supported=True,won=i%2),dict(x=x,supported=False,won=0)]) for i in range(60)]
  a,y,w=examples(r,False)
  self.assertEqual(a.shape,(120,8));self.assertAlmostEqual(sum(w),60)
  a,y,w=examples(r,True);self.assertEqual(a.shape,(60,8));self.assertAlmostEqual(sum(w),60)
 def test_fit_and_bounded_prediction(self):
  r=[dict(options=[dict(x=[float(i%3)]*8,supported=i%2==0,won=(i//2)%2)]) for i in range(100)]
  m=fit_stage(r,r,True)
  p=predict_stage(m,[0.]*8)
  self.assertTrue(0<=p<=1)
