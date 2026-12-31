import unittest
class FrozenEconomicWeightTest(unittest.TestCase):
    def test_fixed_blocks_cover_same_days_without_overlap(self):
        from king_frozen_economic_weight import blocks
        self.assertEqual(blocks(),(('2026-07-08','2026-07-12'),('2026-07-12','2026-07-16'),('2026-07-16','2026-07-21')))
