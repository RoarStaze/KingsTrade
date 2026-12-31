import unittest
from king_checkpoint_trajectory import deltas,expand
class CheckpointTrajectoryTest(unittest.TestCase):
    def test_causal_prior_sign_and_no_earlier_label(self):
        early=dict(close=900,receipt=910,at=420,options=[dict(side='no',x=[-1,0,0,0,-2,.3,0,0])])
        late=dict(close=900,receipt=910,at=660,options=[dict(side='no',x=[-3,0,0,0,-4,.3,0,0])])
        self.assertEqual(deltas(early,late),[2,2])
        self.assertEqual(expand(early,late)['options'][0]['x'][-2:],[-2,-2])
        self.assertEqual(len(late['options'][0]['x']),8)
        with self.assertRaises(ValueError):deltas(dict(early,at=700),late)
