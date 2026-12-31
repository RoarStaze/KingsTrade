import unittest
from king_coinflip_diagnostic import band,paired_bootstrap

class CoinflipDiagnosticTest(unittest.TestCase):
    def test_symmetric_boundaries(self):
        for p,k in [(0.5,'near_coinflip'),(.45,'near_coinflip'),(.55,'near_coinflip'),(.65,'moderate'),(.349,'strong'),(.8,'strong'),(.801,'extreme')]:
            self.assertEqual(band(p),k)
            self.assertEqual(band(1-p),k)
    def test_paired_day_bootstrap_identical_and_perfect(self):
        y=[0,1]*8;day=[i//2 for i in range(16)];raw=[.5]*16
        a=paired_bootstrap(y,raw,raw,day)
        self.assertEqual(a['accuracy_interval'],[0.,0.])
        self.assertEqual(a['brier_interval'],[0.,0.])
        p=paired_bootstrap(y,y,raw,day)
        self.assertEqual(p['accuracy_interval'],[.5,.5])
        self.assertEqual(p['brier_interval'],[-.25,-.25])
        self.assertIsNone(paired_bootstrap(y[:2],raw[:2],raw[:2],day[:2])['accuracy_interval'])
