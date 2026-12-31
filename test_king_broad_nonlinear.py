import unittest
from king_broad_nonlinear import fit_nonlinear,PARAMS
class BroadNonlinearTest(unittest.TestCase):
    def test_fixed_capacity_and_insufficient_labels(self):
        self.assertEqual(PARAMS['max_depth'],2)
        self.assertFalse(PARAMS['early_stopping'])
        r=[dict(options=[dict(side='yes',x=[0]*8,won=0)]) for _ in range(80)]
        self.assertIsNone(fit_nonlinear(r))
