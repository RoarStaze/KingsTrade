import unittest
from prices import feature
class Tests(unittest.TestCase):
 def test_future(self):
  p={i*60:100+i%3 for i in range(40)}
  a=feature(p,1800,100,480)
  p[1800]=99999
  self.assertEqual(a,feature(p,1800,100,480))
 def test_gap(self):
  self.assertIsNone(feature({},1800,100,480))
