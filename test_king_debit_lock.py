import unittest
from king_debit_lock import pack_binary,predict_packed,canonical,validate_calendar

class LockTests(unittest.TestCase):
    def test_pack_constant_and_probability(self):
        self.assertEqual(predict_packed(pack_binary(.37),[0.]*8),.37)
        with self.assertRaises(ValueError):pack_binary(1.1)
        with self.assertRaises(ValueError):predict_packed(pack_binary(.37),[0.]*7)
    def test_future_protection(self):
        with self.assertRaises(ValueError):validate_calendar('2026-12-04','2026-12-10','2026-12-12')
        with self.assertRaises(ValueError):validate_calendar('2027-01-25','2027-01-30','2027-01-30')
        validate_calendar('2027-01-25','2027-01-30','2027-02-01')
    def test_canonical_stable(self):
        self.assertEqual(canonical({'b':1,'a':2}),canonical({'a':2,'b':1}))
