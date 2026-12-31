import unittest,math
from king_unconditional_anchor import model_features, anchor_predict
class UnconditionalAnchorTest(unittest.TestCase):
    def test_cost_removed_and_orientation(self):
        row=dict(close=1,options=[dict(side='no',x=[-1,-2,-3,-4,-2,.3,5,6],won=0)])
        x,y=model_features(row,8,.001,True)
        self.assertEqual(y,1)
        self.assertEqual(x[:7],[1,2,3,4,2,5,6])
        self.assertAlmostEqual(x[7],math.log1p(10))
        self.assertAlmostEqual(x[8],2*math.log1p(10))
        self.assertAlmostEqual(anchor_predict(x,None),1/(1+math.exp(-1)))

    def test_fixed_market_coefficient_and_training_guard(self):
        from king_unconditional_anchor import fit_anchor
        self.assertIsNone(fit_anchor([[0,1]]*39,[0]*20+[1]*19))
        self.assertIsNone(fit_anchor([[0,1]]*40,[0]*36+[1]*4))
        x=[[0,0]]*20+[[0,1]]*20
        y=[0]*20+[1]*20
        model=fit_anchor(x,y)
        self.assertIsNotNone(model)
        import scipy.special
        a=scipy.special.logit(anchor_predict([-.5,1],model))
        b=scipy.special.logit(anchor_predict([1.5,1],model))
        self.assertAlmostEqual(b-a,2.)
        self.assertGreater(anchor_predict([0,1],model),anchor_predict([0,0],model))

    def test_prediction_independent_of_evaluation_labels(self):
        from king_unconditional_anchor import predict_model
        r=dict(close=1,options=[dict(side='yes',x=[1,2,3,4,2,.3,5,6],won=1)])
        alternate=dict(r,options=[dict(r['options'][0],won=0)])
        a,ya=predict_model([r],[r],8,{1:0},None,False,.7,.2)
        b,yb=predict_model([alternate],[alternate],8,{1:0},None,False,.7,.2)
        self.assertEqual(a[0]['options'][0]['p'],b[0]['options'][0]['p'])
        self.assertEqual(a[0]['options'][0]['s'],b[0]['options'][0]['s'])
        self.assertNotEqual(ya[0]['yes'],yb[0]['yes'])
