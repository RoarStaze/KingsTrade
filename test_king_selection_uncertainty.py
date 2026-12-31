import unittest
import numpy as np
from king_selection_uncertainty import resample,analyze

class SelectionUncertaintyTest(unittest.TestCase):
    def test_dependence_preserved_duplicate(self):
        x=np.array([[0,0],[2,2],[-1,-1]],dtype=np.int64)
        idx=resample(3,3,50,215)
        self.assertTrue(np.all(x[idx].sum(axis=1)[:,0]==x[idx].sum(axis=1)[:,1]))
    def test_identical_candidate_no_penalty(self):
        a=analyze(np.array([[1],[0],[-1],[2]]),1,500)
        b=analyze(np.array([[1,1],[0,0],[-1,-1],[2,2]]),1,500)
        self.assertEqual(a['joint_tail'],b['joint_tail'])
        self.assertEqual(a['naive_tail'],a['joint_tail'])
    def test_joint_tail_not_smaller(self):
        r=analyze(np.array([[1,5],[-1,-4],[2,1],[1,0]]),3,1000)
        self.assertGreaterEqual(r['joint_tail'],r['naive_tail'])
