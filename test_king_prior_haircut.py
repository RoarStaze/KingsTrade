import unittest
from king_prior_haircut import fit_haircut,apply

class HaircutTests(unittest.TestCase):
    def test_five_prior_days_required(self):
        pts=[dict(close=(i%4)*86400,p=.8,won=i%2) for i in range(120)]
        self.assertIsNone(fit_haircut(pts))
        pts=[dict(close=(i%5)*86400,p=.8,won=i%2) for i in range(120)]
        self.assertGreater(fit_haircut(pts)['haircut'],0.)
    def test_never_increase(self):
        a=[dict(options=[dict(p=.02,s=.9),dict(p=.8,s=.7)])]
        b=apply(a,.05)
        self.assertEqual(b[0]['options'][0]['p'],0.)
        self.assertAlmostEqual(b[0]['options'][1]['p'],.75)
        self.assertEqual(b[0]['options'][1]['s'],.7)
        with self.assertRaises(ValueError):apply(a,-.1)
