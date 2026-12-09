#!/usr/bin/env python3
"""S&P 500 (Wikipedia list) and Nasdaq-100 (Nasdaq's own public list API) member tickers -- free, no key.

The company calculator shows US ownership/governance only for these members. Wikipedia is
a secondary source; the output records the page revision it came from so a wrong row can be
traced. Two requests per run.

  python3 tools/ops/build_us_index_members.py
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'New for anti' / 'public' / 'data' / 'us_index_members_v1.json'
API = 'https://en.wikipedia.org/w/api.php'
UA = 'global-trade-dashboard research client'
PAGES = {'sp500': ('List_of_S&P_500_companies', 'constituents')}
NDX = 'https://api.nasdaq.com/api/quote/list-type/nasdaq100'   # Wikipedia dropped its member table


def page(title: str) -> tuple[str, int]:
    q = urllib.parse.urlencode({'action': 'parse', 'page': title, 'prop': 'text|revid', 'format': 'json', 'formatversion': 2})
    req = urllib.request.Request(f'{API}?{q}', headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        j = json.load(r)
    return j['parse']['text'], j['parse']['revid']


def tickers(html: str, table_id: str) -> list[str]:
    """First column of the table with id=table_id (or the first sortable table holding 'Ticker'/'Symbol')."""
    m = re.search(rf'<table[^>]*id="{table_id}"[^>]*>(.*?)</table>', html, re.S)
    if not m:
        m = next((t for t in re.finditer(r'<table[^>]*wikitable[^>]*>(.*?)</table>', html, re.S)
                  if re.search(r'>\s*(Ticker|Symbol)\s*<', t.group(1))), None)
    if not m:
        return []
    body = m.group(1)
    head = re.search(r'<tr>(.*?)</tr>', body, re.S).group(1)
    cols = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<th[^>]*>(.*?)</th>', head, re.S)]
    idx = next((i for i, c in enumerate(cols) if c in ('Symbol', 'Ticker')), 0)
    out = []
    for row in re.findall(r'<tr>(.*?)</tr>', body, re.S)[1:]:
        cells = re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row, re.S)
        if len(cells) > idx:
            t = re.sub(r'<[^>]+>', '', cells[idx]).strip().upper().replace('.', '-')
            if re.fullmatch(r'[A-Z][A-Z0-9\-]{0,6}', t):
                out.append(t)
    return sorted(set(out))


def main() -> int:
    doc = {'schema': 'us_index_members/1', 'generated_at': dt.date.today().isoformat(), 'sources': {}}
    for key, (title, tid) in PAGES.items():
        html, rev = page(title)
        doc[key] = tickers(html, tid)
        doc['sources'][key] = f'https://en.wikipedia.org/w/index.php?title={urllib.parse.quote(title)}&oldid={rev}'
        print(key, len(doc[key]))
    req = urllib.request.Request(NDX, headers={'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as r:
        rows = json.load(r)['data']['data']['rows']
    doc['ndx'] = sorted({str(x['symbol']).upper().replace('.', '-') for x in rows if x.get('symbol')})
    doc['sources']['ndx'] = NDX
    print('ndx', len(doc['ndx']))
    if len(doc['sp500']) < 450 or len(doc['ndx']) < 90:
        print('member list looks wrong; not writing', file=sys.stderr)
        return 1
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
