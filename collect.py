import json
import time
from urllib.request import urlopen
from urllib.parse import urlencode

def collect(fetch, max_pages=1000):
    rows, seen, cursors = [], set(), set()
    cursor = ''
    for _ in range(max_pages):
        page = fetch({'series_ticker':'KXBTC15M','status':'settled','limit':1000, **({'cursor':cursor} if cursor else {})})
        for m in page['markets']:
            ticker=m['ticker']
            if not ticker or m['result'] not in ('yes','no'):
                raise ValueError('Invalid settlement')
            if ticker in seen: raise ValueError('Duplicate ticker')
            seen.add(ticker)
            rows.append(m)
        cursor=page.get('cursor','')
        if not cursor: return rows
        if cursor in cursors: raise ValueError('Repeated cursor')
        cursors.add(cursor)
    raise ValueError('Page limit reached; incomplete collection')

def main():
    def fetch(q):
        time.sleep(.5)
        with urlopen('https://external-api.kalshi.com/trade-api/v2/markets?'+urlencode(q),timeout=30) as response:
            return json.load(response)
    rows=collect(fetch)
    if not rows: raise ValueError('No settled markets')
    with open('settlements.json','w',encoding='utf-8') as out:
        json.dump(rows,out)
    print('Settled market records:',len(rows))
    print('Settlement metadata only; not executable historical quotes.')
if __name__=='__main__': main()
