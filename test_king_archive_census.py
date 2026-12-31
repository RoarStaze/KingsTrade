import unittest
from datetime import datetime,timezone

class ArchiveCensusTest(unittest.TestCase):
    def test_duplicate_alias_or_close_rejected(self):
        from king_archive_census import register
        by_id={};by_close={}
        register(by_id,by_close,'X',900)
        for ticker,close in [('X',1800),('Y',900),('X',900)]:
            with self.assertRaises(ValueError):
                register(by_id,by_close,ticker,close)
        self.assertEqual(by_id,{'X':900})
    def test_gap_calendar_counts_expected_slots(self):
        from king_archive_census import calendar
        t=int(datetime(2026,2,1,tzinfo=timezone.utc).timestamp())
        r=calendar({t,t+900,t+2*86400},t,t+3*86400)
        self.assertEqual(r['rounds'],3)
        self.assertEqual(r['expected_grid_slots'],288)
        self.assertEqual(r['days_observed'],2)
        self.assertEqual(r['days_missing'],1)
        self.assertEqual(r['longest_empty_run_days'],1)
    def test_print_proxy_not_book_support(self):
        from king_archive_census import evidence_counts
        e={'last':{'yes':'0.50','no':'0.49'},'post':{'yes':[['0.51','0.2'],['0.52','10']], 'no':[]}}
        o=[{'side':'yes','price':0.51},{'side':'no','price':0.5}]
        c=evidence_counts(e,o)
        self.assertEqual(c['eligible_sides'],2)
        self.assertEqual(c['sides_with_any_post_print'],1)
        self.assertEqual(c['sides_with_at_least_point1_at_proxy'],1)
        self.assertEqual(c['sides_with_at_least_one_at_proxy'],0)
        self.assertEqual(c['sides_with_at_least_ten_at_proxy'],0)
