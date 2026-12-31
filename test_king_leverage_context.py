import math,unittest
from datetime import datetime,timezone
from king_leverage_context import context_feature, add_rows

class LeverageContextTests(unittest.TestCase):
    def rows(self):
        at=1790294400 # UTC minute, pre-protection
        records=[dict(time=datetime.fromtimestamp(at-420+i*60,timezone.utc),coin='BTC',
                      mid_px=100+i,oracle_px=100,open_interest=10+i) for i in range(6)]
        return at,records
    def test_signed_open_interest_and_basis(self):
        at,records=self.rows();ctx={}
        add_rows(ctx,records,records[0]['time'].date())
        a=context_feature(ctx,at)
        self.assertAlmostEqual(a[0],math.log(105/100))
        self.assertAlmostEqual(a[1],math.log(105/100))
        self.assertAlmostEqual(a[2],math.log(15/10))
    def test_future_context_cannot_change_feature(self):
        at,records=self.rows();ctx={}
        add_rows(ctx,records,records[0]['time'].date())
        a=context_feature(ctx,at)
        ctx[at-60]=dict(mid_px=900,oracle_px=100,open_interest=1000)
        ctx[at]=dict(mid_px=900,oracle_px=100,open_interest=1000)
        self.assertEqual(context_feature(ctx,at),a)
    def test_gap_is_unknown_not_zero(self):
        at,records=self.rows();ctx={}
        add_rows(ctx,records,records[0]['time'].date())
        del ctx[at-240]
        self.assertIsNone(context_feature(ctx,at))
    def test_bad_time_and_duplicate_fail_closed(self):
        _,records=self.rows()
        with self.assertRaises(ValueError):add_rows({},records+records[:1],records[0]['time'].date())
        with self.assertRaises(ValueError):add_rows({},records,datetime(2026,12,3,tzinfo=timezone.utc).date())
    def test_invalid_value_leaves_gap(self):
        at,records=self.rows();ctx={}
        records[3]['open_interest']=0
        add_rows(ctx,records,records[0]['time'].date())
        self.assertIsNone(context_feature(ctx,at))
