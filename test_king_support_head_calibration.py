import unittest
from king_support_head_calibration import fit_shift,shift_probability,predict
class SupportHeadCalibrationTest(unittest.TestCase):
    def test_receipt_guard_and_signed_shift(self):
        r=[]
        for y in (0,1):
            for i in range(1200):
                r.append(dict(won=y,p=.8 if y==0 else .2,supported=int(i%2==0),weight=1.,receipt=(i//150)*86400))
        q,detail=fit_shift(r,10*86400)
        self.assertLess(q[0],0);self.assertGreater(q[1],0)
        self.assertLess(shift_probability(.8,q[0]),.8)
        self.assertGreater(shift_probability(.2,q[1]),.2)
        later=[dict(v,receipt=10*86400) for v in r]
        self.assertEqual(fit_shift(r+later,10*86400)[0],q)
        self.assertIsNone(fit_shift(r,4*86400)[0])
    def test_target_label_does_not_change_predictions(self):
        r=dict(close=900,receipt=901,options=[dict(side='yes',x=[.1,0,0,0,0,.3,0,0],won=1,supported=True)])
        a,_=predict([r],.6,.4,{0:-.1,1:.1})
        r['options'][0]['won']=0
        b,_=predict([r],.6,.4,{0:-.1,1:.1})
        for query in ('s','p','unconditional'):self.assertEqual(a[0]['options'][0][query],b[0]['options'][0][query])
