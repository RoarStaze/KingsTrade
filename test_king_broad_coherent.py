import unittest,math
class BroadCoherentTest(unittest.TestCase):
    def test_two_sides_before_fee_resizing(self):
        from king_broad_coherent import design
        x=[.4,0,0,0,.2,.5,0,0]
        r=dict(options=[dict(side='yes',price=.61,x=x),dict(side='no',price=.51,x=[-.4,0,0,0,-.2,.5,0,0])])
        v=design(r)
        self.assertAlmostEqual(v[0],math.log(.6/.5))
        self.assertAlmostEqual(v[1],.4-v[0])
        self.assertEqual(v[2],.2)
    def test_single_no_converts_to_yes(self):
        from king_broad_coherent import design
        v=design(dict(options=[dict(side='no',price=.21,x=[-.4,0,0,0,-.2,.3,0,0])]))
        self.assertAlmostEqual(v[0],math.log(.8/.2))
        self.assertAlmostEqual(v[1],.4-v[0])
    def test_label_not_in_forecast_features(self):
        from king_broad_coherent import design
        r=dict(options=[dict(side='yes',price=.61,x=[.4,0,0,0,.2,.5,0,0],won=1,supported=True)])
        old=design(r);r['options'][0].update(won=0,supported=False)
        self.assertEqual(old,design(r))
