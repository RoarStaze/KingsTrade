import copy,math,unittest
from datetime import datetime,timedelta,timezone
from king_paired_depth import JULY_PAIRED_BLOCKS,partition,decode_pair,horizon_design
from king_depth_context import expected_hours,run

def fixture():
    c=datetime(2026,7,5,12,tzinfo=timezone.utc)
    def item(h):
        f=[0.]*28;f[5]=math.log(.6/.4);f[6]=.1;f[7]=.2;f[10]=-.03;f[12]=2.
        r=dict(ticker='synthetic',close=c.isoformat(),checkpoint=(c-timedelta(seconds=h)).isoformat(),
            receipt=(c+timedelta(seconds=1)).isoformat(),y=1,p=.6,bid='.40',ask='.60',market=[0.]*5,full=f)
        return dict(row=r,stale=.5,evidence=dict(last={'yes':'.42'},post={'yes':[['.42','10']],'no':[]}))
    return [item(480),item(240)]

class PairedDepthTests(unittest.TestCase):
    def test_pair_identity_and_horizon(self):
        x=decode_pair(fixture())
        self.assertEqual(len(x),2)
        for field,val in [('y',0),('ticker','other'),('checkpoint',x[0]['row'].checkpoint.isoformat())]:
            a=fixture();a[1]['row'][field]=val
            with self.assertRaises(ValueError):decode_pair(a)
    def test_signed_horizon_feature(self):
        raw=fixture()[0]
        a=horizon_design(raw,480);b=horizon_design(raw,240)
        self.assertEqual(a[:4],b[:4]);self.assertAlmostEqual(a[4],-b[4])
        with self.assertRaises(ValueError):horizon_design(raw,120)
    def test_partition_embargo(self):
        cut=datetime(2026,7,11,tzinfo=timezone.utc);c=cut-timedelta(hours=1)
        self.assertEqual(partition(c,cut-timedelta(seconds=1801)),'train')
        self.assertIsNone(partition(c,cut-timedelta(seconds=1800)))
        self.assertEqual(partition(cut,cut+timedelta(seconds=1)),'validation')
    def test_archive_calendar_cannot_be_general_lagged_fit(self):
        self.assertEqual(len(expected_hours(JULY_PAIRED_BLOCKS)),481)
        with self.assertRaises(ValueError):run(None,None,None,None,JULY_PAIRED_BLOCKS)
