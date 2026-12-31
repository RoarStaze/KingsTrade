import unittest
import math
from king_source_direction import scores
class SourceDirectionTest(unittest.TestCase):
    def test_probabilities_and_neutral(self):
        v=scores([1,0,1],[.5,.2,.8])
        self.assertAlmostEqual(v['accuracy'],2.5/3)
        self.assertAlmostEqual(v['brier'],(.25+.04+.04)/3)
        self.assertTrue(math.isfinite(v['logloss']))
        with self.assertRaises(ValueError):scores([1],[1.1])
