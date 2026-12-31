import unittest
import numpy as np
from king_micro_context import features

class MicroContextTest(unittest.TestCase):
    def test_causal_and_signed(self):
        # Checkpoint at 1017s; cut at 1000. Future availability must not leak.
        a=np.array([939000,940000,969000,970000,994000,995000,999000,999500,980000,1000000],dtype=np.int64)
        b=np.array([939000000,940000000,969000000,970000000,994000000,995000000,999000000,1000000000,1000000001,1000000002],dtype=np.int64)
        d=(a,b,np.array([90,100,105,110,115,120,130,999,999,999]),np.array([1,1,1,1,1,1,1,99,99,99]),np.array([1,-1,1,-1,-1,1,-1,1,1,1]))
        f=features(d,1017.)
        self.assertIsNotNone(f)
        self.assertAlmostEqual(f[0],np.log(130/115))
        self.assertAlmostEqual(f[1],np.log(130/105))
        self.assertAlmostEqual(f[2],np.log(130/90))
        self.assertAlmostEqual(f[3],0.)
        self.assertAlmostEqual(f[4],-.5)
        self.assertAlmostEqual(f[5],-1/3)
    def test_missing(self):
        d=(np.array([999000]),np.array([999000000]),np.array([130]),np.array([1]),np.array([1]))
        self.assertIsNone(features(d,1017.))
