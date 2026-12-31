import unittest
from king_broad_anchor import canonical_scores

class BroadAnchorTest(unittest.TestCase):
    def test_one_market_complement_and_neutral_tie(self):
        def opt(side,won,p,sign):
            return dict(side=side,won=won,unconditional=p,x=[sign,0,0,0,0,.2,0,0])
        a=opt('yes',1,.8,1);b=opt('no',0,.2,-1)
        s=canonical_scores([dict(close=1,options=[a,b]),dict(close=2,options=[opt('no',1,.5,-1)])])
        self.assertEqual(s['count'],2)
        self.assertAlmostEqual(s['accuracy'],.75)
        self.assertAlmostEqual(s['brier'],(.04+.25)/2)
        self.assertEqual(s,canonical_scores([dict(close=1,options=[b,a]),dict(close=2,options=[opt('no',1,.5,-1)])]))
