import unittest
import numpy as np
from king_nonlinear_joint import boost,fast_probs

class Proxy:
    def __init__(self,shift):self.shift=shift
    def predict_proba(self,x):
        p=np.asarray([r[0]+self.shift for r in x])
        return np.column_stack([1-p,p])

class NonlinearTests(unittest.TestCase):
    def test_insufficient_population(self):
        with self.assertRaises(ValueError):boost([[0.]]*499,[0]*250+[1]*249,[1.]*499)
        with self.assertRaises(ValueError):boost([[0.]]*500,[0]*451+[1]*49,[1.]*500)
    def test_batch_preserves_market_and_side_alignment(self):
        rows=[dict(close=1,options=[dict(side='yes',x=[.1]),dict(side='no',x=[.2])]),dict(close=2,options=[]),dict(close=3,options=[dict(side='no',x=[.3])])]
        r=fast_probs(rows,(1,Proxy(.1),Proxy(.2)))
        self.assertEqual([x['close'] for x in r],[1,2,3])
        self.assertEqual([len(x['options']) for x in r],[2,0,1])
        self.assertAlmostEqual(r[0]['options'][1]['s'],.3)
        self.assertAlmostEqual(r[2]['options'][0]['p'],.5)
        self.assertNotIn('p',rows[0]['options'][0])
    def test_empty_market_has_no_prediction(self):
        r=[dict(close=1,options=[])]
        self.assertEqual(fast_probs(r,(1,Proxy(.1),Proxy(.2))),r)
