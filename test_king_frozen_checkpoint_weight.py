import unittest
class FrozenCheckpointTest(unittest.TestCase):
    def test_matches_prior_frozen_block_geometry(self):
        from king_frozen_checkpoint_weight import BLOCKS
        self.assertEqual(len(BLOCKS),3)
        self.assertEqual(BLOCKS[0][0],'2026-07-08')
        self.assertEqual(BLOCKS[-1][1],'2026-07-21')
