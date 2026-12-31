import unittest
import numpy as np
from king_paired_anchor import fit_anchor,predict

class AnchorTests(unittest.TestCase):
    def test_insufficient_supported_population(self):
        self.assertIsNone(fit_anchor([{'options':[{'x':[0.]*8,'supported':False,'won':1}]}]*60))
    def test_anchor_preserves_support_and_does_not_use_outcome(self):
        class Scale:
            def transform(self,x):return np.asarray(x)
        o=dict(x=[1.]+[0.]*7,s=.7,p=.1,supported=True,won=1)
        a=predict([dict(options=[o])],(Scale(),np.zeros(9)))[0]['options'][0]
        b=predict([dict(options=[dict(o,won=0,supported=False)])],(Scale(),np.zeros(9)))[0]['options'][0]
        self.assertAlmostEqual(a['p'],1/(1+np.exp(-1)))
        self.assertEqual(a['p'],b['p']);self.assertEqual(a['s'],.7);self.assertEqual(o['p'],.1)
