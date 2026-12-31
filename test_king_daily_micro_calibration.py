import unittest
from king_daily_micro_calibration import apply_context
class MicroCalibrationTest(unittest.TestCase):
    def test_no_prior_does_not_qualify(self):
        rows=[{'close':3600.,'receipt':3601.,'at':3360.,'options':[]}]
        cov,pred=apply_context({'base':rows,'external':rows})
        self.assertFalse(any(v['qualified'] for v in cov.values()))
        self.assertTrue(all(not r for r in pred.values()))
