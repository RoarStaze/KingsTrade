import unittest
from king_paired_joint_state import label, decode, fit_joint

class JointStateTests(unittest.TestCase):
    def test_state_labels(self):
        self.assertEqual(label({'supported':False,'won':1}),0)
        self.assertEqual(label({'supported':True,'won':0}),1)
        self.assertEqual(label({'supported':True,'won':1}),2)
    def test_conditional_probability(self):
        s,p=decode([.2,.3,.5])
        self.assertAlmostEqual(s,.8);self.assertAlmostEqual(p,.625)
        self.assertEqual(decode([1.,0.,0.]),(0.,0.))
        for q in ([.5,.5,.5],[.5,-.1,.6],[float('nan'),0.,1.]):
            with self.assertRaises(ValueError):decode(q)
    def test_abstains_when_support_state_underrepresented(self):
        self.assertIsNone(fit_joint([{'options':[{'x':[0.]*8,'supported':True,'won':1}]}]*60))
