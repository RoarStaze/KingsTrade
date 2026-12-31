import unittest
from king_joint_friction import stress
class JointFrictionTest(unittest.TestCase):
    def test_cost_scenarios_and_break_even(self):
        s=stress(.5,20.)
        self.assertAlmostEqual(s['additional_cost']['0.01'],.3)
        self.assertAlmostEqual(s['additional_cost']['0.03'],-.1)
        self.assertAlmostEqual(s['break_even_per_unit'],.025)
        self.assertIsNone(stress(0,0)['break_even_per_unit'])
        with self.assertRaises(ValueError):stress(.5,-1)
