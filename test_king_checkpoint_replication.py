import unittest
import test_king_checkpoint_replay as fixture
from king_checkpoint_replay import replay, replay_single

class CheckpointReplicationTest(unittest.TestCase):
    def pair(self): return fixture.CheckpointReplayTest().pair()
    def test_single_reuses_exact_paired_480_rules(self):
        pair=self.pair(); paired=replay([pair],{'480':[.8],'240':[.9]},(0,))
        self.assertEqual(replay_single([pair[0]],[.8]),paired)

    def test_reject_wrong_horizon_and_duplicate(self):
        pair=self.pair()
        with self.assertRaises(ValueError): replay_single([pair[1]],[.8])
        with self.assertRaises(ValueError): replay_single([pair[0],pair[0]],[.8,.8])

    def test_reject_mismatched_prediction_count(self):
        with self.assertRaises(ValueError): replay_single([self.pair()[0]],[])
