import unittest
from king_price_calibration import segment,fit_segments,apply,calibration_points

class SegmentCalibrationTests(unittest.TestCase):
    def test_fixed_boundary(self):
        self.assertEqual(segment(.2999),'cheap');self.assertEqual(segment(.3),'other')
        with self.assertRaises(ValueError):segment(1.)
    def test_sparse_local_falls_back(self):
        points=[dict(close=(i%4)*86400,p=.8,won=i%2,price=.2 if i<110 else .6) for i in range(120)]
        f=fit_segments(points)
        self.assertIsNotNone(f);self.assertIsNone(f['groups']['other']['local'])
        self.assertEqual(f['groups']['other']['shift'],f['global'])
        r=[dict(options=[dict(p=.8,price=.2,s=.5),dict(p=.6,price=.6,s=.8)])]
        a=apply(r,f)
        self.assertTrue(all(x['p']<=y['p'] for x,y in zip(a[0]['options'],r[0]['options'])))
        self.assertEqual([x['s'] for x in a[0]['options']],[.5,.8])
    def test_support_is_not_used_to_choose(self):
        a=dict(side='yes',p=.8,s=.9,cost=.5,price=.49,supported=False,won=1)
        b=dict(side='no',p=.8,s=.8,cost=.5,price=.49,supported=True,won=0)
        self.assertEqual(calibration_points([dict(close=1,options=[a,b])]),[])
