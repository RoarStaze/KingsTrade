import unittest
from king_debit_joint_state import truncate, fit_predict_joint
class DebitJointStateTest(unittest.TestCase):
    def test_truncate_preserves_support_and_original(self):
        r=dict(close=1,options=[dict(x=list(range(14)),side='yes',supported=True,won=0)])
        a=truncate([r],8)
        self.assertEqual(a[0]['options'][0]['x'],list(range(8)))
        self.assertEqual(r['options'][0]['x'],list(range(14)))
        self.assertTrue(a[0]['options'][0]['supported'])
        with self.assertRaises(ValueError):truncate([r],15)
    def test_insufficient_state_returns_none(self):
        rows=[dict(close=i,options=[dict(x=[.1]*8,side='yes',supported=True,won=0)]) for i in range(100)]
        self.assertIsNone(fit_predict_joint(rows,rows,8))
