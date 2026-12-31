import unittest
from king_value_frontier import band,maximum,metrics
class ValueFrontierTest(unittest.TestCase):
    def test_fixed_boundaries_one_side_and_no_support_net(self):
        self.assertEqual([band(x) for x in (-.1,0,.01,.03,.05,.051)],['nonpositive','nonpositive','up_to_1c','one_to_3c','three_to_5c','above_5c'])
        a=dict(side='yes',s=.9,p=.8,cost=.4,qty=.2,debit=.08,won=1,supported=False)
        b=dict(side='no',s=.8,p=.6,cost=.4,qty=.2,debit=.08,won=0,supported=True)
        r=maximum([dict(at=0,options=[a,b])]);self.assertEqual(len(r),1);self.assertEqual(r[0]['net'],0)
        self.assertEqual(metrics(r)['supported_prints'],0)
