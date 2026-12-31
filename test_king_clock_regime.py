import unittest,math
from datetime import datetime,timezone
class ClockRegimeTest(unittest.TestCase):
    def test_dayphase_at_decision_utc_not_settlement(self):
        from king_clock_regime import clock_features
        t=datetime(2026,7,11,6,tzinfo=timezone.utc).timestamp()
        v=clock_features(dict(at=t,close=t+480))
        self.assertAlmostEqual(v[0],1.)
        self.assertAlmostEqual(v[1],0.)
        self.assertEqual(v[2],1.)
    def test_weekday_is_utc(self):
        from king_clock_regime import clock_features
        t=datetime(2026,7,13,0,tzinfo=timezone.utc).timestamp()
        self.assertEqual(clock_features(dict(at=t,close=t+480))[2],0.)
    def test_reject_clock_mismatch(self):
        from king_clock_regime import clock_features
        with self.assertRaises(ValueError):clock_features(dict(at=100,close=200))
