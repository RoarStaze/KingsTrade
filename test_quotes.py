import unittest
from quotes import select
class Tests(unittest.TestCase):
 def test_future(self):
  def c(t): return {'end_period_ts':t,'yes_bid':{'close_dollars':'.4'},'yes_ask':{'close_dollars':'.45'}}
  self.assertEqual(select([c(60),c(120)],120)['quote_ts'],60)
 def test_stale(self):
  self.assertIsNone(select([],120))
 def test_crossed(self):
  self.assertIsNone(select([{'end_period_ts':60,'yes_bid':{'close_dollars':'.8'},'yes_ask':{'close_dollars':'.4'}}],120))
