import math,unittest
from datetime import datetime,timezone,timedelta
from types import SimpleNamespace
from king_depth_context import book_index, expected_hours, run
from king_fresh_depth import AUGUST_BLOCKS, fresh_book_feature, fresh_design, partition, positive_diagnostic

class FreshDepthTests(unittest.TestCase):
    def test_book_cut_before_all_pretrade_prints(self):
        at=1785580800;cut=at-17
        a=(cut-1,cut-1.2,.1,.2,.3);b=(cut-61,cut-61.2,.2,.3,.4)
        future=(cut,cut-.2,.9,.9,.9)
        f=fresh_book_feature(book_index([a,b,future]),at)
        self.assertEqual(f[:3],[.1,.2,.3]);self.assertAlmostEqual(f[3],-.1)

    def test_fresh_design_validates_normalized_anchor(self):
        row=dict(p=.6,market=[0.]*5,full=[0.]*28)
        row['full'][5]=math.log(.6/.4);row['full'][6]=.1
        row['full'][7]=.2;row['full'][10]=-.03;row['full'][12]=2.
        self.assertAlmostEqual(fresh_design(row,.5)[0],row['full'][5])
        self.assertEqual(len(fresh_design(row,.5)),4)
        row['full'][12]=5.01
        with self.assertRaises(ValueError):fresh_design(row,.5)

    def test_embargo_and_protected_market(self):
        cut=datetime(2026,8,13,tzinfo=timezone.utc);c=cut-timedelta(hours=1)
        self.assertEqual(partition(c,cut-timedelta(seconds=1801)),'train')
        self.assertIsNone(partition(c,cut-timedelta(seconds=1800)))
        with self.assertRaises(ValueError):partition(c,datetime(2026,12,3,tzinfo=timezone.utc))

    def test_book_archive_calendar_is_not_fit_calendar(self):
        self.assertEqual(len(expected_hours(AUGUST_BLOCKS)),721)
        with self.assertRaises(ValueError):run(None,None,None,None,AUGUST_BLOCKS)

    def test_print_support_is_side_and_quantity_specific(self):
        c=datetime(2026,8,3,tzinfo=timezone.utc)
        r=SimpleNamespace(close=c,y=1)
        ev={'last':{'yes':'.42','no':'.58'},'post':{'yes':[['.42','9']],'no':[['.57','50']]}}
        xs=[dict(row=r,evidence=ev,obs=[dict(p=.8)])]
        a=positive_diagnostic(xs,lambda o:o['p'])
        self.assertEqual(a['all']['n'],1)
        self.assertEqual(a['supported']['n'],0)
        ev['post']['yes'][0][1]='10'
        a=positive_diagnostic(xs,lambda o:o['p'])
        self.assertEqual(a['supported']['n'],1)
        self.assertEqual(a['supported']['wins'],1)
