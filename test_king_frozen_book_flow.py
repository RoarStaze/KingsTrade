import unittest
from king_frozen_book_flow import validate_book,append_source
class FrozenBookFlowTest(unittest.TestCase):
    def test_book_bounds(self):
        self.assertEqual(validate_book([.2,-.5,.8,1.9]),[.2,-.5,.8,1.9])
        with self.assertRaises(ValueError):validate_book([1.1,0,0,0])
        with self.assertRaises(ValueError):validate_book([0,0,0,2.01])
    def test_signed_source_features(self):
        row=dict(options=[dict(side='yes',x=[0.]*8),dict(side='no',x=[0.]*8)])
        a=append_source(row,[.1,-.2,.3,.4],[.1,.2,.3,.4,.5,.6])
        self.assertEqual(len(a['options'][0]['x']),18)
        self.assertEqual(a['options'][0]['x'][8:],[.1,-.2,.3,.4,.1,.2,.3,.4,.5,.6])
        self.assertEqual(a['options'][1]['x'][8:],[-.1,.2,-.3,-.4,-.1,-.2,-.3,-.4,-.5,-.6])
        self.assertEqual(len(row['options'][0]['x']),8)
