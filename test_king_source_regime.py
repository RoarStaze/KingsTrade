import unittest
import numpy as np
from king_source_regime import regime, shrink
class SourceRegimeTest(unittest.TestCase):
    def test_no_future_or_missing_history(self):
        r=np.zeros(127);r[-8:]=[.01,-.01]*4
        b={i*15:(p,.1,2.) for i,p in enumerate(np.exp(np.r_[0,np.cumsum(r)]))}
        self.assertEqual(regime(b,127*15),1)
        b[128*15]=(999.,.5,2.)
        self.assertEqual(regime(b,127*15),1)
        del b[15]
        self.assertIsNone(regime(b,127*15))
    def test_fixed_shrink(self):
        self.assertAlmostEqual(shrink(.2,.6,1000),.4)
        self.assertEqual(shrink(.2,.6,0),.6)
