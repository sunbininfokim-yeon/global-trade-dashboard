#!/usr/bin/env python3
"""배당 계산기의 회차별 배당 내역. `New for anti/public/data/dividends_v1.json` 을 쓴다.

대상: 기업가치 계산기 회사와 첫 우선주(kfa_market_v1.json), 포트폴리오 목록의 주식·ETF(instruments_v1, aliases_ko_v1).
Yahoo chart 의 events=div: 키가 필요 없고 과거 금액에 주식 분할이 반영돼 있다. 날짜는 거래소 현지 배당락일.
실패한 종목은 앞서 받은 값을 그대로 두고, 5% 넘게 실패하면 1 로 끝난다.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / 'New for anti' / 'public' / 'data'
OUT = DATA / 'dividends_v1.json'
API = 'https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}?range=3y&interval=1mo&events=div'
HEADERS = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'}


def yahoo_symbols(quotes: dict, listed: list[dict]) -> list[str]:
    out = []
    for q in quotes.values():
        if q.get('currency') == 'USD':
            out.append(q['corp_code'].removeprefix('us_'))
        else:
            for line in (q, q.get('preferred')):
                if line:
                    out.append(line['code'] + ('.KQ' if line.get('exchange') == 'KOSDAQ' else '.KS'))
    for x in listed:
        symbol = x.get('yahoo') or x.get('symbol')
        if symbol and x.get('asset_class', 'equity') in ('equity', 'etf') and '=' not in symbol and not symbol.startswith('^'):
            out.append(symbol)
    return list(dict.fromkeys(out))


def parse(body: dict) -> dict:
    r = body['chart']['result'][0]
    shift = r['meta'].get('gmtoffset') or 0
    pays = sorted((d['date'], d['amount']) for d in ((r.get('events') or {}).get('dividends') or {}).values() if d.get('amount'))
    return {'currency': r['meta'].get('currency'),
            'payments': [[dt.datetime.fromtimestamp(t + shift, dt.timezone.utc).date().isoformat(), round(a, 6)] for t, a in pays]}


def fetch(symbol: str) -> dict | None:
    """None 은 Yahoo 에 없는 종목, 그 밖의 실패는 예외."""
    last = None
    for attempt, host in enumerate(('query1', 'query2', 'query1')):
        try:
            url = API.format(host=host, symbol=urllib.parse.quote(symbol))
            with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=20) as res:
                return parse(json.loads(res.read()))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            last = exc
        except Exception as exc:          # noqa: BLE001 -- 다시 시도하고, 끝까지 안 되면 알린다
            last = exc
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f'{symbol}: {last}')


def main() -> int:
    read = lambda name: json.loads(next(p for p in DATA.rglob(name)).read_text())
    listed = [x for name in ('instruments_v1.json', 'aliases_ko_v1.json') for x in read(name).get('instruments') or []]
    symbols = yahoo_symbols(read('kfa_market_v1.json')['quotes'], listed)
    prev = json.loads(OUT.read_text())['symbols'] if OUT.exists() else {}
    rows, failed = {}, []

    def one(symbol):
        try:
            return symbol, fetch(symbol), None
        except Exception as exc:          # noqa: BLE001
            return symbol, prev.get(symbol), exc

    with ThreadPoolExecutor(4) as pool:
        for symbol, row, exc in pool.map(one, symbols):
            if exc:
                failed.append(symbol)
                print(f'FAILED {exc}', file=sys.stderr)
            if row:
                rows[symbol] = row
    print(f'{len(symbols)} symbols, {len(rows)} written, {len(failed)} failed')
    if not rows:
        return 1
    doc = {'schema': 'dividends/1', 'generated_at': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'source': 'Yahoo Finance chart events=div (split-adjusted, ex-dividend dates)', 'symbols': dict(sorted(rows.items()))}
    body = ',\n'.join(f'{json.dumps(k)}:{json.dumps(v, separators=(",", ":"))}' for k, v in doc.pop('symbols').items())
    head = json.dumps(doc, ensure_ascii=False)[:-1]
    OUT.write_text(f'{head}, "symbols": {{\n{body}\n}}}}\n')
    return 1 if len(failed) > 0.05 * len(symbols) else 0


if __name__ == '__main__':
    sys.exit(main())
