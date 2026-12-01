import unittest
from collect import collect
class TestCollect(unittest.TestCase):
 def test_pages(self):
  pages=iter([{'markets':[{'ticker':'A','result':'yes'}],'cursor':'next'},{'markets':[{'ticker':'B','result':'no'}],'cursor':''}])
  self.assertEqual(len(collect(lambda q:next(pages))),2)
 def test_invalid(self):
  with self.assertRaises(ValueError): collect(lambda q:{'markets':[{'ticker':'A','result':''}]})
 def test_cursor(self):
  with self.assertRaises(ValueError): collect(lambda q:{'markets':[],'cursor':'same'})
