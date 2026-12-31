import unittest
from king_broad_intercept import obs
class BroadInterceptTest(unittest.TestCase):
    def test_canonical_yes_complement(self):
        a=dict(close=1,options=[dict(side='yes',x=[0,0,0,0,0,.3,0,0],won=1,unconditional=.7)])
        b=dict(close=1,options=[dict(side='no',x=[0,0,0,0,0,.7,0,0],won=0,unconditional=.3)])
        self.assertEqual(obs([a]),obs([b]))
        self.assertEqual(obs([dict(close=2,options=[])]),[])
