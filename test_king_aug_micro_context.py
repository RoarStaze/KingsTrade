import unittest
from king_aug_micro_context import AUG_DAYS,eligible_single

class AugMicroTest(unittest.TestCase):
    def test_causal_boundary(self):
        self.assertEqual((AUG_DAYS[0],AUG_DAYS[-1],len(AUG_DAYS)),('2026-07-31','2026-08-22',23))
        self.assertTrue(eligible_single(dict(close=1000,receipt=1100),3000))
        self.assertFalse(eligible_single(dict(close=1000,receipt=1200),3000))
        self.assertFalse(eligible_single(dict(close=3000,receipt=3100),3000))
