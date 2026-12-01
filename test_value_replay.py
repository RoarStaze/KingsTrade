import unittest
from value_replay import fee,simulate
class TestValue(unittest.TestCase):
 def test_fee(self):
  self.assertEqual(fee(1,.5),.02)
  self.assertEqual(fee(100,.5),1.75)
 def test_skip(self):
  r=dict(observed=1,settled=2,p=.5,up_ask=.5,down_ask=.5,outcome=1)
  self.assertEqual(simulate([r])['trades'],0)
 def test_win(self):
  r=dict(observed=1,settled=2,p=.9,up_ask=.5,down_ask=.5,outcome=1)
  x=simulate([r])
  self.assertGreater(x['net_pnl'],0)
  self.assertGreater(x['fees'],0)
