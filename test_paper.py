import unittest
from paper import book, candidate, on_time, settle

class PaperTests(unittest.TestCase):
    def test_book(self):
        q=book({'orderbook_fp':{'yes_dollars':[['0.40','8.00']], 'no_dollars':[['0.50','3.50']]}})
        self.assertEqual(q,{'yes':(.5,3),'no':(.6,8)})
    def test_crossed(self):
        self.assertIsNone(book({'orderbook_fp':{'yes_dollars':[['.7','8']], 'no_dollars':[['.5','3']]}}))
    def test_depth_and_fee(self):
        c=candidate(.9,{'yes':(.5,3),'no':(.6,8)},2000)
        self.assertEqual(c['quantity'],3)
        self.assertAlmostEqual(c['cost'],1.59)
    def test_skip(self):
        self.assertIsNone(candidate(.5,{'yes':(.5,3),'no':(.6,8)},2000))
    def test_clock(self):
        self.assertTrue(on_time(100,108,109))
        self.assertFalse(on_time(100,99,101))
        self.assertFalse(on_time(100,108,116))
        self.assertFalse(on_time(100,100,106))
    def test_settlement(self):
        self.assertAlmostEqual(settle({'side':'yes','quantity':3,'cost':1.59},'yes'),1.41)
        self.assertAlmostEqual(settle({'side':'yes','quantity':3,'cost':1.59},'no'),-1.59)
        self.assertRaises(ValueError,settle,None,'')
