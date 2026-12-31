import unittest
from king_paired_calibration import positive_supported,correction,adjusted

class CalibrationTests(unittest.TestCase):
    def test_pick_uses_predicted_value_before_support(self):
        a=dict(side='yes',p=.8,s=.9,cost=.5,supported=False,won=1)
        b=dict(side='no',p=.8,s=.8,cost=.5,supported=True,won=0)
        self.assertEqual(positive_supported([dict(close=1,options=[a,b])]),[])
        self.assertEqual(positive_supported([dict(close=1,options=[dict(a,supported=True),b])]),[dict(close=1,p=.8,won=1)])
    def test_only_downward_correction_and_no_sparse_fit(self):
        self.assertIsNone(correction([dict(close=1,p=.8,won=1)]*100))
        r=[dict(close=(i%4)*86400,p=.8,won=i%2) for i in range(120)]
        self.assertLess(correction(r),0)
        r=[dict(close=(i%4)*86400,p=.3,won=i%2) for i in range(120)]
        self.assertEqual(correction(r),0.)
    def test_adjustment_never_increases_probability_or_changes_support(self):
        a=dict(p=.001,s=.8,won=1,supported=True)
        x=adjusted([dict(options=[a])],-.1)[0]['options'][0]
        self.assertLess(x['p'],a['p']);self.assertEqual(x['s'],.8)
