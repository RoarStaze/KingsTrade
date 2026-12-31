import unittest
from decimal import Decimal
from king_octnov_quote_stress import quote_options,stress
class QuoteStressTest(unittest.TestCase):
    def test_adverse_cost_and_assumption(self):
        r=dict(bid=Decimal('.40'),ask=Decimal('.45'),yes=1,close=900,at=420,receipt=901,raw=.9)
        a=quote_options(r,.9,'centicent',0);b=quote_options(r,.9,'centicent',1)
        self.assertEqual([x['price'] for x in a],[.45,.6])
        self.assertEqual([x['price'] for x in b],[.46,.61])
        self.assertTrue(all('supported' not in x and x['s']==1 for x in a))
        self.assertEqual(stress([r],'raw','centicent',0)['assumed_acquisitions'],1)
