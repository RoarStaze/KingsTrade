import unittest
from stress import audit, run
class TestStress(unittest.TestCase):
 def test_future(self):
  with self.assertRaises(ValueError): audit([dict(observed=1,quote_ts=2,up_ask=.5,down_ask=.5)],[])
 def test_no_fill(self):
  r=dict(observed=60,settled=120,p=.95,up_ask=.4,down_ask=.6,outcome=1)
  self.assertEqual(run([r],.01,0,10,1)['trades'],0)
 def test_cap(self):
  r=dict(observed=60,settled=120,p=.95,up_ask=.4,down_ask=.6,outcome=1)
  self.assertLess(run([r],.01,1,1,1)['net_pnl'],1)
