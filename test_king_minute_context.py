import unittest
from datetime import datetime,timezone
from king_minute_context import valid_context_rows
from king_leverage_context import context_feature

class MinuteContextTests(unittest.TestCase):
    def test_off_minute_is_excluded_not_rounded(self):
        exact=datetime(2026,7,4,12,tzinfo=timezone.utc)
        late=exact.replace(second=1)
        good,bad=valid_context_rows([{'time':exact},{'time':late}],'2026-07-04')
        self.assertEqual(good,[{'time':exact}]);self.assertEqual(bad,1)
    def test_missing_context_minute_is_not_imputed(self):
        ctx={t:dict(mid_px=100.,oracle_px=100.,open_interest=1.) for t in range(600,901,60)}
        self.assertIsNotNone(context_feature(ctx,1020))
        del ctx[720];self.assertIsNone(context_feature(ctx,1020))
