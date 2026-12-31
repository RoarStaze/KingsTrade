import unittest
from king_broad_reverse import predict_with_prior,market_accuracy

class BroadReverseTest(unittest.TestCase):
    def test_market_complement_and_joint(self):
        a=dict(side='yes',x=[0,0,0,0,0,.2,1,1],won=1,supported=True)
        b=dict(side='no',x=[0,0,0,0,0,.8,1,1],won=0,supported=False)
        market=dict(close=1,options=[a,b])
        out=predict_with_prior([market],8,.8,.2,lambda x:.6)[0]
        y,n=out['options']
        self.assertAlmostEqual(y['unconditional']+n['unconditional'],1)
        self.assertAlmostEqual(y['s']*y['p'],.48)
        self.assertAlmostEqual(n['s']*n['p'],.32)
        self.assertEqual(market_accuracy([out])['accuracy'],1.)
        self.assertNotIn('p',market['options'][0])
