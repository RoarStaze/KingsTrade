import unittest
from training import evaluate
class TestTraining(unittest.TestCase):
 def test_future_excluded(self):
  rows=[(0,10,0.8,1),(1,20,0.8,0),(11,30,0.8,1)]
  self.assertEqual(evaluate(rows,1)[0]['training_count'],1)
 def test_invalid(self):
  with self.assertRaises(ValueError): evaluate([(2,1,.5,1)],1)
 def test_no_history(self):
  self.assertEqual(evaluate([(0,10,.5,1)],1),[])
