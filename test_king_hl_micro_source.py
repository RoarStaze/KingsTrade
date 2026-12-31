import unittest
import numpy as np
from king_hl_micro_source import validate_hour
class HLSourceTest(unittest.TestCase):
    def test_validate_timestamps_and_duplicates(self):
        t=1782864000000
        d=(np.array([t,t+1]),np.array([t*1000,(t+1)*1000]),np.array([100,101]),np.array([1,2]),np.array([1,-1]),np.array([9,10]))
        validate_hour(d,t,2)
        with self.assertRaises(ValueError):validate_hour((*d[:-1],np.array([9,9])),t,2)
        with self.assertRaises(ValueError):validate_hour((d[0],d[1]-1,*d[2:]),t,2)
