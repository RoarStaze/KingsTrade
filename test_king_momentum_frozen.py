import unittest
from king_momentum_frozen import frozen_training
class FrozenMomentumTest(unittest.TestCase):
    def test_frozen_cutoff_and_receipt_embargo(self):
        cut=10000
        a=dict(close=7000,receipt=7900,options=[{}])
        b=dict(close=7000,receipt=8200,options=[{}])
        c=dict(close=10100,receipt=10101,options=[{}])
        d=dict(close=7000,receipt=7900,options=[])
        self.assertEqual(frozen_training([a,b,c,d],cut),[a])
