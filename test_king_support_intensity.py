import unittest
class SupportIntensityTest(unittest.TestCase):
    def test_reads_only_causal_volume_and_dispersion(self):
        from king_support_intensity import intensity
        f=[0.]*24;f[18]=6.;f[21]=.04;f[17]=-.7
        self.assertEqual(intensity(f),{'volume60':6.,'dispersion60':.04})
    def test_reject_negative_dispersion(self):
        from king_support_intensity import intensity
        f=[0.]*24;f[21]=-.001
        with self.assertRaises(ValueError):intensity(f)
