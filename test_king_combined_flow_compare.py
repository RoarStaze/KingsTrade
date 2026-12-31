import unittest
from king_combined_flow_compare import combined_vector
class CombinedFlowTest(unittest.TestCase):
    def test_only_second_imbalance(self):
        self.assertEqual(combined_vector([1,2,3,.1,.2,.3],[4,5,6,.4,.5,.6]),[1,2,3,.1,.2,.3,.4,.5,.6])
    def test_invalid_vector(self):
        with self.assertRaises(ValueError):combined_vector([0]*6,[0]*5)
