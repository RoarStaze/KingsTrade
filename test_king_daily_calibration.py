import unittest
from king_daily_calibration import prior_points,day_offset
from king_paired_walkforward import ts

class DailyCalibrationTests(unittest.TestCase):
 def test_receipt_embargo(self):
  t=ts('2026-07-14')
  a=dict(side='yes',p=.8,s=.9,cost=.5,supported=True,won=1)
  r=[dict(close=t-3600,receipt=t-1801,options=[a]),dict(close=t-3600,receipt=t-1800,options=[a]),dict(close=t,receipt=t+1,options=[a])]
  self.assertEqual(len(prior_points(r,t)),1)
 def test_five_days_minimum(self):
  points=[dict(close=(i%4)*86400,p=.8,won=i%2) for i in range(120)]
  self.assertIsNone(day_offset(points))
