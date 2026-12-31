import unittest
from king_corrected_gap_anchor import matched_rows,choice_features

class CorrectedGapAnchorTest(unittest.TestCase):
    def test_prior_only_shift_and_inputs(self):
        rows=[]
        for d in range(4):
            for i in range(64):
                at=d*86400+i*900
                rows.append(dict(close=at+480,at=at,options=[dict(side='yes',x=[0,0,0,0,2.,.3,0,0],won=0)]))
        p,c,s=matched_rows(rows)
        self.assertEqual(len(p),64)
        self.assertEqual(set(s.values()),{2.})
        r=rows[-1]
        self.assertEqual(choice_features(r,2.,False),[0,2.])
        self.assertEqual(choice_features(r,2.,True),[0,0.])
        r['options'][0]['won']=1
        _,_,s2=matched_rows(rows)
        self.assertEqual(s,s2)
        self.assertEqual(choice_features(r,2.,True),[0,0.])
