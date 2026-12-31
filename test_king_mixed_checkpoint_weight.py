import unittest
class MixedCheckpointWeightTest(unittest.TestCase):
    def test_pair_match_rejects_close_mismatch(self):
        from king_mixed_checkpoint_weight import matched_pairs
        with self.assertRaises(ValueError):matched_pairs([{'close':1}],[{'close':2}])
        with self.assertRaises(ValueError):matched_pairs([{'close':1}],[])
