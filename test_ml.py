import unittest
from ml import split,vector
class TestML(unittest.TestCase):
 def test_split(self):
  a,b,c=split([(i,i+2,[.5],i%2) for i in range(1000)])
  self.assertLess(max(r[1] for r in a),min(r[0] for r in b))
  self.assertLess(max(r[1] for r in b),min(r[0] for r in c))
 def test_future(self):
  p={i*60:100+i%3 for i in range(40)}
  a=vector(p,1800,100)
  p[1800]=99999
  self.assertEqual(a,vector(p,1800,100))
