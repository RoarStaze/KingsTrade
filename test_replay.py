import unittest
from replay import Row, replay, probability
class Tests(unittest.TestCase):
 def test_probability(self):
  self.assertAlmostEqual(probability(0,1,60),.5)
  self.assertGreater(probability(1,1,60),.5)
 def test_replay(self):
  r=Row('a',1,2,.8,.4,.6,.02,100,100,1)
  out=replay([r],100)
  self.assertEqual(out['trades'],1)
  self.assertAlmostEqual(out['ending_balance'],102.32)
 def test_duplicate(self):
  r=Row('a',1,2,.8,.4,.6,.02,100,100,1)
  self.assertEqual(replay([r,r],100)['trades'],1)
 def test_overlap(self):
  a=Row('a',1,4,.8,.4,.6,.02,100,100,1)
  b=Row('b',2,3,.8,.4,.6,.02,100,100,1)
  self.assertEqual(replay([a,b],100)['trades'],1)
 def test_invalid(self):
  with self.assertRaises(ValueError): replay([Row('a',2,1,.8,.4,.6,.02,100,100,1)],100)
