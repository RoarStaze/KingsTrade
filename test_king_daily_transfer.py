import unittest
from king_daily_transfer import day_split
from king_paired_walkforward import ts

class DailyTransferTests(unittest.TestCase):
 def test_prior_receipts_and_target_boundary(self):
  t=ts('2026-07-08');p=lambda close,rec:[dict(close=close,receipt=rec),dict(close=close,receipt=rec)]
  a=p(t-3600,t-1801);b=p(t-3600,t-1800);c=p(t,t+1);d=p(t+86400,t+86401)
  tr,ta=day_split([a,b,c,d],t)
  self.assertEqual(tr,[a]);self.assertEqual(ta,[c])
