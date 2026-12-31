import unittest
from king_reverse_replication import qualify_block,disjoint_target
class ReverseReplicationTest(unittest.TestCase):
    def test_qualification_and_overlap(self):
        self.assertFalse(qualify_block(199,4))
        self.assertFalse(qualify_block(200,3))
        self.assertTrue(qualify_block(200,4))
        disjoint_target([dict(close=1,receipt=2)],[dict(close=3,receipt=4)])
        with self.assertRaises(ValueError):disjoint_target([dict(close=1,receipt=2)],[dict(close=1,receipt=3)])
