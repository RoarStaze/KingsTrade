import unittest
import numpy as np
from king_naive_chronos_grid import random_walk_quantiles
class NaiveGridTest(unittest.TestCase):
    def test_constant_steps(self):
        self.assertEqual(random_walk_quantiles(np.arange(128.)),[0.,0.,0.])
    def test_invalid_length(self):
        with self.assertRaises(ValueError):random_walk_quantiles(np.arange(2.))
