import unittest
import numpy as np
from king_source_distribution import empirical,threshold_scores
class SourceDistributionTest(unittest.TestCase):
    def test_empirical_cdf_inclusive_smoothed(self):
        a=np.array([-1.,0.,0.,2.])
        self.assertAlmostEqual(empirical(a,0),4/6)
        self.assertAlmostEqual(empirical(a,-2),1/6)
        self.assertAlmostEqual(empirical(a,2),5/6)
    def test_fixed_threshold_scoring(self):
        x=threshold_scores([0.,1.],[[.5]*7,[.5]*7])
        self.assertAlmostEqual(x['brier'],.25)
        self.assertAlmostEqual(x['logloss'],np.log(2))
        self.assertEqual(x['count'],2)
