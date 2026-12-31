import unittest
from king_quote_conditioned import feature

class QuoteConditionedTests(unittest.TestCase):
    def setUp(self):
        self.r=dict(observed=1000,settled=1485,outcome=1,x=[.6,.001,.0001,.0002,.0003,.0003,0.,.0002])
        self.o=dict(h=4,at=1240,p=.6,ask=.61,no=.41,x=[.4,0,.03,0],future={'worst_yes':.62,'worst_no':.5})
    def test_future_quote_is_support_only(self):
        a=feature(self.r,self.o,240)
        b=feature(self.r,dict(self.o,future={'worst_yes':.9,'worst_no':.42}),240)
        self.assertEqual([o['x'] for o in a['options']],[o['x'] for o in b['options']])
        self.assertEqual([o['supported'] for o in a['options']],[True,False])
        self.assertEqual([o['supported'] for o in b['options']],[False,True])
    def test_missing_support_not_treated_as_false(self):
        self.assertIsNone(feature(self.r,dict(self.o,future=None),240))
    def test_480_uses_no_current_btc_vector(self):
        r=dict(self.r,x=[float('nan')]*8)
        a=feature(r,dict(self.o,h=8,at=1000),480)
        self.assertEqual(len(a['options'][0]['x']),5)
        with self.assertRaises(ValueError):feature(r,self.o,240)
    def test_wrong_clock_rejected(self):
        with self.assertRaises(ValueError):feature(self.r,dict(self.o,at=1220),240)
