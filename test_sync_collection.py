import unittest
import io
from urllib.error import HTTPError
from sync_collection import batches, retrieve

class CollectionTests(unittest.TestCase):
    def test_gap_split(self):
        rows=[dict(ticker='a',observed=100),dict(ticker='b',observed=1000),dict(ticker='c',observed=200000)]
        self.assertEqual([len(b) for b in batches(rows)],[2,1])

    def test_400_isolates_market(self):
        rows=[dict(ticker='a',observed=100),dict(ticker='b',observed=1000)]
        def fetch(url):
            if 'b' in url.split('market_tickers=')[1].split('&')[0]:
                raise HTTPError(url,400,'bad',{},io.BytesIO(b'bad ticker'))
            return {'markets':[{'market_ticker':'a','candlesticks':[]}]}
        good,bad=retrieve(rows,fetch,lambda c,t:{'test':t},pause=lambda _:None)
        self.assertEqual(good,{('a',100):{'test':100}})
        self.assertIn(('b',1000),bad)

    def test_unrelated_http_error_propagates(self):
        def fetch(url):
            raise HTTPError(url,403,'forbidden',{},io.BytesIO(b'forbidden'))
        with self.assertRaises(HTTPError):
            retrieve([dict(ticker='a',observed=100)],fetch,lambda c,t:{},pause=lambda _:None)
