import unittest
import numpy as np

class SideAsymmetryTest(unittest.TestCase):
    def test_only_side_feature_is_changed(self):
        from king_side_asymmetry import features
        a=dict(x=[.2,1,2,3,4,5,6,7],side='yes',won=0,supported=False)
        b=dict(a,side='no',won=1,supported=True)
        self.assertEqual(features(a)[:-1],features(b)[:-1])
        self.assertEqual(features(a)[-1],1.)
        self.assertEqual(features(b)[-1],-1.)
    def test_invalid_side_rejected(self):
        from king_side_asymmetry import features
        with self.assertRaises(ValueError):
            features(dict(x=[0.]*8,side='other'))
    def test_signed_residual_uses_original_offset(self):
        from king_side_asymmetry import predict
        from sklearn.preprocessing import StandardScaler
        sc=StandardScaler().fit([[0.]*7,[1.]*7])
        b=np.zeros(9);b[-1]=.5
        x=[0.]*8
        self.assertGreater(predict(dict(x=x,side='yes'),(sc,b)),.5)
        self.assertLess(predict(dict(x=x,side='no'),(sc,b)),.5)
