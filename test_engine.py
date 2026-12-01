import unittest
from engine import choose
class TestEngine(unittest.TestCase):
 def test_value(self):
  self.assertEqual(choose(.65,.50,.50,.02,100,100,100).side,'UP')
 def test_skip(self):
  self.assertIsNone(choose(.50,.50,.50,.02,100,100,100))
 def test_down(self):
  self.assertEqual(choose(.35,.50,.50,.02,100,100,100).side,'DOWN')
 def test_cap(self):
  self.assertLessEqual(choose(.80,.40,.60,.02,100,100,100).cost,2)
 def test_liquidity(self):
  self.assertIsNone(choose(.80,.40,.60,.02,100,0,0))
 def test_invalid(self):
  with self.assertRaises(ValueError): choose(float('nan'),.5,.5,.02,100,100,100)
