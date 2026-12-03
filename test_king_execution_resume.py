import gzip,json,tempfile,unittest
from pathlib import Path
from king_execution import ResumeWindows

def record(ticker='a',part='fit',t=1000):
    return dict(part=part,ticker=ticker,observed=t,seconds=[],trades=[])

def key(r):
    return (r['part'],r['ticker'],r['observed'])

class ResumeTests(unittest.TestCase):
    def write(self,path,rows,truncate=False):
        raw=''.join(json.dumps(r)+'\n' for r in rows).encode()
        data=gzip.compress(raw)
        path.write_bytes(data[:-8] if truncate else data)
    def test_truncated_gzip_preserves_complete_rows(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'partial.gz'; a,b=record(),record('b',t=2000)
            self.write(p,[a,b],True)
            with ResumeWindows(p,[key(a),key(b)]) as cache:
                self.assertEqual(cache.take(key(a)),a)
                self.assertEqual(cache.take(key(b)),b)
                cache.finish()
    def test_missing_record_is_refetched_without_losing_later_cache(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'partial.gz'; a,b=record(),record('b',t=2000)
            self.write(p,[b])
            with ResumeWindows(p,[key(a),key(b)]) as cache:
                self.assertIsNone(cache.take(key(a)))
                self.assertEqual(cache.take(key(b)),b)
                cache.finish()
    def test_reject_foreign_record(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'partial.gz'; a=record()
            self.write(p,[record('unknown')])
            with self.assertRaises(ValueError):
                with ResumeWindows(p,[key(a)]) as cache:
                    cache.take(key(a))
    def test_reject_duplicate_cache_record(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'partial.gz'; a=record()
            self.write(p,[a,a])
            with self.assertRaises(ValueError):
                with ResumeWindows(p,[key(a)]) as cache:
                    cache.take(key(a))
                    cache.finish()
    def test_missing_optional_resume_starts_clean(self):
        a=record()
        with ResumeWindows(None,[key(a)]) as cache:
            self.assertIsNone(cache.take(key(a)))
            cache.finish()
