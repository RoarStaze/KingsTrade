import unittest
from king_frontier_evidence_gate import qualify
class FrontierEvidenceGateTest(unittest.TestCase):
    def test_two_prior_blocks_and_receipt_guard(self):
        r=[dict(receipt=d*86400+100,block=str(d//10),day=d,edge=.04,supported=1,won=1,net=.01,unit=.1,qty=.1,expected=.004,spent=.09) for d in range(20) for _ in range(2)]
        self.assertTrue(qualify(r,21*86400,'three_to_5c')['qualified'])
        self.assertFalse(qualify(r,10*86400,'three_to_5c')['qualified'])
        a=[dict(v,receipt=21*86400) for v in r]
        self.assertEqual(qualify(r+a,21*86400,'three_to_5c'),qualify(r,21*86400,'three_to_5c'))
