import unittest
from king_segments import segment, learn_segments, permits
from king_value import scan

def row(i,t=60):
    return dict(ticker=str(i),observed=i*86400+t,settled=i*86400+t+480,horizon=8,outcome=1,target=dict(yes=.25,no=.77),next=dict(yes_worst=.26,no_worst=.78))

class KingSegmentsTests(unittest.TestCase):
    def test_segments_distinguish_expensive_and_cheap(self):
        self.assertNotEqual(segment(dict(price=.28,edge=.12)),segment(dict(price=.78,edge=.12)))
    def test_repeated_checkpoints_do_not_inflate_support(self):
        rs=[row(0,t) for t in range(60,120)]
        self.assertEqual(learn_segments(rs,[.6]*len(rs),.01),{})
    def test_reject_losing_segment(self):
        rs=[dict(row(i),outcome=0) for i in range(60)]
        self.assertEqual(learn_segments(rs,[.6]*60,.01),{})
    def test_learn_profitable_segment(self):
        rs=[row(i) for i in range(60)]
        result=learn_segments(rs,[.6]*60,.01)
        self.assertTrue(result)
        self.assertTrue(permits(result,dict(price=.28,edge=.30)))
    def test_disallowed_opportunity_never_enters(self):
        r=row(0)
        self.assertEqual(scan([r],[.6],None,.01,.01,False,allowed=lambda t:False)['trades'],0)
    def test_allowed_opportunity_enters(self):
        r=row(0)
        self.assertEqual(scan([r],[.6],None,.01,.01,False,allowed=lambda t:True)['trades'],1)
