import unittest
from datetime import datetime,timezone
from king_depth_context import parse_snapshot, book_index, book_feature

def snapshot(t,coin='BTC'):
    b=[dict(px=str(100-i*.1),sz='2',n=1) for i in range(20)]
    a=[dict(px=str(101+i*.1),sz='1',n=1) for i in range(20)]
    return dict(time=datetime.fromtimestamp(t,timezone.utc).isoformat(),ver_num=1,
        raw=dict(channel='l2Book',data=dict(coin=coin,time=int((t-.5)*1000),levels=[b,a])))

class BookContextTests(unittest.TestCase):
    def test_parse_signed_depth_features(self):
        h=datetime(2026,9,25,12,tzinfo=timezone.utc);t=h.timestamp()+5
        r=parse_snapshot(snapshot(t),h)
        self.assertAlmostEqual(r[0],t)
        for v in r[2:]:self.assertAlmostEqual(v,1/3)
    def test_invalid_book_or_future_event(self):
        h=datetime(2026,9,25,12,tzinfo=timezone.utc);t=h.timestamp()+5
        r=snapshot(t);r['raw']['data']['levels'][1][0]['px']='99'
        with self.assertRaises(ValueError):parse_snapshot(r,h)
        r=snapshot(t);r['raw']['data']['time']=int((t+1)*1000)
        with self.assertRaises(ValueError):parse_snapshot(r,h)
        with self.assertRaises(ValueError):parse_snapshot(snapshot(t,'ETH'),h)
    def test_feature_uses_strict_lag_and_previous_minute(self):
        at=1790337600;cut=at-62
        prior=(cut-61,cut-61.4,.1,.2,.3)
        current=(cut-1,cut-1.4,.3,.4,.5)
        future=(cut,cut-.4,.9,.9,.9)
        a=book_feature(book_index([prior,current,future]),at)
        self.assertAlmostEqual(a[0],.3)
        self.assertAlmostEqual(a[1],.4)
        self.assertAlmostEqual(a[2],.5)
        self.assertAlmostEqual(a[3],.2)
    def test_stale_book_or_missing_prior_is_unknown(self):
        at=1790337600;cut=at-62
        self.assertIsNone(book_feature(book_index([(cut-31,cut-31.4,.1,.2,.3),(cut-61,cut-61.4,.2,.3,.4)]),at))
        self.assertIsNone(book_feature(book_index([(cut-1,cut-1.4,.1,.2,.3)]),at))
    def test_duplicate_receipt_rejected(self):
        r=(1790337520,1790337519.5,.1,.2,.3)
        with self.assertRaises(ValueError):book_index([r,r])

    def test_brier_comparison_weights_markets_not_checkpoints(self):
        from king_depth_context import paired_brier
        rs=[dict(close=1790337600,y=1,obs=[dict(p=.2),dict(p=.2)]),
            dict(close=1790338500,y=0,obs=[dict(p=.3)])]
        r=paired_brier(rs,lambda o:o['p'],lambda o:.5)
        self.assertAlmostEqual(r['mean'],((.25-.64)+(.25-.09))/2)
        self.assertIsNone(r['low'])

    def test_earlier_calendar_and_boundary_embargo(self):
        from king_depth_context import EARLIER_BLOCKS, expected_hours, partition
        self.assertEqual(len(expected_hours()),627)
        hours=expected_hours(EARLIER_BLOCKS)
        self.assertEqual(len(hours),625)
        self.assertEqual(len(set(hours)),625)
        cut=datetime(2026,10,7,tzinfo=timezone.utc).timestamp()
        close=cut-1800
        self.assertEqual(partition(close,cut-901,EARLIER_BLOCKS),'train')
        self.assertIsNone(partition(close,cut-900,EARLIER_BLOCKS))
        self.assertEqual(partition(cut,cut+1,EARLIER_BLOCKS),'validation')

    def test_positive_edge_diagnostic_counts_first_and_missing(self):
        from king_depth_context import positive_diagnostic
        rs=[dict(ticker='a',close=1790337600,y=1,obs=[
            dict(at=1790337120,p=.8,ask=.5,no=.51,future=None),
            dict(at=1790337180,p=.95,ask=.4,no=.61,future=dict(best_yes=.4,worst_yes=.4,best_no=.6,worst_no=.7))])]
        r=positive_diagnostic(rs,lambda o:o['p'])
        self.assertEqual(r['all']['n'],1)
        self.assertEqual(r['all']['wins'],1)
        self.assertEqual(r['missing'],1)
        self.assertEqual(r['best']['n'],0)
