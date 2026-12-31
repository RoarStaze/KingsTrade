import unittest
from king_prior_calendar import verify_prior

class PriorCalendarTests(unittest.TestCase):
 def test_old_fields_match(self):
  verify_prior({'scope':'test','result':1},{'scope':'test','result':1,'authorizes_orders':False})
  with self.assertRaises(ValueError):verify_prior({'result':1},{'result':2})
  with self.assertRaises(ValueError):verify_prior({'result':1},{})
