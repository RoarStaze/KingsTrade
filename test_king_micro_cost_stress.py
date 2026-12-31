import unittest
from king_micro_cost_stress import stress
class MicroCostTest(unittest.TestCase):
    def test_stress_exact(self):
        e=[dict(day=1,supported=1,qty=.5,net=.2,spent=.1),dict(day=2,supported=1,qty=1.,net=-.1,spent=.1),dict(day=2,supported=0,qty=1.,net=0.,spent=0.)]
        r=stress(e,[1,2],.03)
        self.assertAlmostEqual(r['pnl'],.055)
        self.assertAlmostEqual(r['drawdown'],.13)
        self.assertAlmostEqual(r['additional_cost'],.045)
