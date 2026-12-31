import unittest,math
from king_dispersion_value import add_dispersion
class DispersionValueTest(unittest.TestCase):
    def test_unsigned_magnitude_signed_gap_interaction(self):
        a=dict(options=[dict(x=[0,0,0,0,2,0,0,0]),dict(x=[0,0,0,0,-2,0,0,0])])
        b=add_dispersion(a,.001)
        self.assertEqual(len(b['options'][0]['x']),10)
        self.assertAlmostEqual(b['options'][0]['x'][8],math.log1p(10))
        self.assertAlmostEqual(b['options'][0]['x'][9],2*math.log1p(10))
        self.assertAlmostEqual(b['options'][1]['x'][9],-2*math.log1p(10))
        self.assertEqual(len(a['options'][0]['x']),8)
