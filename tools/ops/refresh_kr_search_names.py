#!/usr/bin/env python3
"""Add each listed company's current market name to the calculator's search
index (New for anti/public/data/dart_corp_codes_v1.json).

The index keys KRX codes to [corp_code, DART name]. DART names lag brand
renames -- 005610 is still "삼립" there while the market trades it as
"SPC삼립", so a search for "SPC" found nothing. This appends the Naver
listing name as a third field when it differs; the calculator shows it and
still matches the DART name. Codes listed since the index was built need a
DART corp code and are only counted here. No key."""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / 'New for anti' / 'public' / 'data' / 'dart_corp_codes_v1.json'
RANK = 'https://m.stock.naver.com/api/stocks/marketValue/{market}?page={page}&pageSize=100'


def naver_names() -> dict:
    names = {}
    for market in ('KOSPI', 'KOSDAQ'):
        for page in range(1, 60):
            req = urllib.request.Request(RANK.format(market=market, page=page),
                                         headers={'User-Agent': 'Mozilla/5.0 (compatible; global-trade-dashboard/1.0)'})
            with urllib.request.urlopen(req, timeout=30) as res:
                rows = json.loads(res.read()).get('stocks') or []
            if not rows:
                break
            for r in rows:
                if r.get('stockEndType') == 'stock' and r.get('itemCode'):
                    names[r['itemCode']] = r.get('stockName')
            time.sleep(0.2)
    return names


def norm(s: str) -> str:
    return re.sub(r'\(주\)|㈜|주식회사|\s', '', s or '').lower()


def main() -> int:
    doc = json.loads(INDEX.read_text())
    names = naver_names()
    if len(names) < 1500:
        print(f'only {len(names)} Naver names -- not touching the index', file=sys.stderr)
        return 1
    changed = added = 0
    for code, row in doc['index'].items():
        market = names.get(code)
        if market and norm(market) != norm(row[1]):
            if len(row) < 3 or row[2] != market:
                doc['index'][code] = [row[0], row[1], market]
                changed += 1
        elif len(row) > 2 and (not market or norm(market) == norm(row[1])):
            doc['index'][code] = row[:2]
    missing = [c for c in names if c not in doc['index']]
    doc['market_names'] = {'source': 'Naver 종목명', 'updated': time.strftime('%Y-%m-%d'),
                           'note': 'row[2] = current market name when it differs from the DART name'}
    INDEX.write_text(json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'{changed} names updated; {len(missing)} Naver listings not in the index (need a DART corp code)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
