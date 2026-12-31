import unittest,math
from king_hourly_context import context_features

class HourlyContextTests(unittest.TestCase):
    def test_two_hour_event_buffer_and_no_future(self):
        ix={5*3600:(100.,100.),6*3600:(102.,98.),7*3600:(103.,99.),8*3600:(104.,110.)}
        a=context_features(ix,10*3600+60)
        self.assertAlmostEqual(a[0],math.log(104/103))
        self.assertAlmostEqual(a[1],math.log(104/100))
        self.assertEqual(a,context_features(dict(ix,**{})|{9*3600:(999.,999.)},10*3600+60))
    def test_missing_hour_is_not_substituted(self):
        self.assertIsNone(context_features({5*3600:(100.,100.),7*3600:(103.,99.),8*3600:(104.,110.)},10*3600))
