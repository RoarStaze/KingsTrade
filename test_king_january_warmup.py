import unittest
class JanuaryWarmupTest(unittest.TestCase):
    def test_training_receipt_embargo_is_strict(self):
        from king_january_warmup import earlier
        a=10000.
        r=[dict(close=8000.,receipt=8199.,options=[{}]),dict(close=8000.,receipt=8200.,options=[{}]),
           dict(close=9000.,receipt=9900.,options=[{}]),dict(close=10000.,receipt=10001.,options=[{}]),
           dict(close=8000.,receipt=8199.,options=[])]
        self.assertEqual(earlier(r,a),[r[0]])
    def test_duplicate_close_or_ticker_rejected(self):
        from king_january_warmup import register
        ids={};times={}
        register(ids,times,'A',900.)
        with self.assertRaises(ValueError):register(ids,times,'B',900.)
        with self.assertRaises(ValueError):register(ids,times,'A',1800.)
        self.assertEqual(ids,{'A':900.})
    def test_fixed_target_not_used_for_fit(self):
        from king_january_warmup import target
        rows=[dict(close=v) for v in (99,100,199,200)]
        self.assertEqual(target(rows,100,200),rows[1:3])
