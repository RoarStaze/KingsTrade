import unittest
from king_disagreement_calibration import adjust,points,fit_offset
class DisagreementCalibrationTest(unittest.TestCase):
    def test_lower_only_disagreement_and_receipt(self):
        t=15000
        a=dict(side='yes',p=.8,s=.8,cost=.4,x=[0.0],supported=True,won=1)
        r=dict(close=t-3000,receipt=t-1801,options=[a])
        out=adjust([r],(0.,-.2))[0]['options'][0]
        self.assertLess(out['p'],.8)
        self.assertEqual(adjust([r],(0.,0.))[0]['options'][0]['p'],.8)
        self.assertEqual(len(points([r],t)),1)
        self.assertEqual(points([dict(r,receipt=t-1800)],t),[])
        self.assertIsNone(fit_offset(points([r],t)))
        with self.assertRaises(ValueError):adjust([r],(.1,0))
