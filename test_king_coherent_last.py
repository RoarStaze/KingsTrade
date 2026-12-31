import unittest,math
class CoherentLastTest(unittest.TestCase):
    def test_normalizes_pre_fee_both_sides(self):
        from king_coherent_last import paired_prior
        out=paired_prior([dict(side='yes',price=.61),dict(side='no',price=.51)])
        self.assertAlmostEqual(out['yes'],math.log(.6/.5))
        self.assertAlmostEqual(out['no'],-out['yes'])
    def test_single_side_preserves_last_prior(self):
        from king_coherent_last import paired_prior
        self.assertAlmostEqual(paired_prior([dict(side='no',price=.21)])['no'],math.log(.2/.8))
    def test_duplicate_side_fails_closed(self):
        from king_coherent_last import paired_prior
        with self.assertRaises(ValueError):paired_prior([dict(side='yes',price=.51),dict(side='yes',price=.41)])
    def test_resized_single_side_retains_original_other_price(self):
        from king_coherent_last import transform,index_priors
        original=[dict(close=1,options=[dict(side='yes',price=.61),dict(side='no',price=.51)])]
        rows=[dict(close=1,options=[dict(side='yes',price=.61,x=[0.,1.],supported=1,won=0)])]
        out=transform(rows,index_priors(original))
        self.assertAlmostEqual(out[0]['options'][0]['x'][0],math.log(.6/.5))
        self.assertEqual(out[0]['options'][0]['x'][1:], [1.])
        self.assertEqual(rows[0]['options'][0]['x'][0],0.)
