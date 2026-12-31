import unittest
from king_quote_path_anchor import quote_path

class QuotePathTest(unittest.TestCase):
    def test_only_own_quote_and_earlier_quote(self):
        a=dict(close=900,receipt=910,at=420,options=[dict(side='no',x=[-1,0,0,0,-2,.3,0,0])])
        b=dict(close=900,receipt=910,at=660,options=[dict(side='no',x=[-3,0,0,0,-4,.3,0,0])])
        self.assertEqual(quote_path(a,b),[3,2])
        a['options'][0]['x'][4]=10
        a['options'][0]['won']=1
        self.assertEqual(quote_path(a,b),[3,2])
        with self.assertRaises(ValueError):quote_path(dict(a,at=661),b)
