import unittest
from king_daily_economic_gate import qualify
class EconomicGateTest(unittest.TestCase):
    def test_sparse_and_outlier_reject(self):
        self.assertFalse(qualify([],[],0)['qualified'])
        e=[dict(day=i%5,supported=1,qty=.1,net=1. if i==0 else -.01,spent=.1) for i in range(10)]
        self.assertFalse(qualify(e,list(range(5)),5)['qualified'])
    def test_positive_independent_days(self):
        e=[dict(day=i%5,supported=1,qty=.1,net=.1,spent=.1) for i in range(10)]
        self.assertTrue(qualify(e,list(range(5)),5)['qualified'])
