import unittest
from king_gap_bias_diagnostic import offset,evaluation
class GapBiasTest(unittest.TestCase):
    def test_prior_window_and_label_independence(self):
        rows=[dict(day=d*86400,gap=2.,raw_quote=.5) for d in range(3) for _ in range(64)]
        rows+= [dict(day=3*86400,gap=100.,raw_quote=.5)]*100
        self.assertEqual(offset(rows,3*86400),(2.,192,3))
        self.assertEqual(offset(rows,11*86400),(None,0,0))
        r=[dict(v,yes=0,close=i) for i,v in enumerate(rows)]
        s=[dict(v,yes=1) for v in r]
        a,_=evaluation(r);b,_=evaluation(s)
        self.assertEqual([q['corrected_gap'] for q in a],[q['corrected_gap'] for q in b])
