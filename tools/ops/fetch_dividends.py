#!/usr/bin/env python3
"""배당 계산기의 회차별 배당(분배금) 내역.

  core  → dividends_v1.json        기업가치 계산기 회사와 첫 우선주(kfa_market_v1.json), 포트폴리오 목록의 주식·ETF
  kr    → dividends_kr_v1.json     core 에 없는 코스피·코스닥 종목 전부 (ETF·리츠·인프라펀드 포함, ETF 는 검색용 이름도)
                                   주식·리츠는 네이버의 최근 12개월 주당 배당금(ttm)도 담는다: Yahoo 는 빠진 회차가 있다
  world → dividends_world_v1.json  미국·일본·홍콩에 상장된 ETF 와 리츠 (리츠는 검색용 한글 이름도)

  모두  → dividend_history/<첫 글자>.json  최근 10년 지급 내역(p)과 자료 시작일(f, 10년이 안 될 때만)
                                   화면이 '산 날부터 받은 배당'을 셀 때 그 종목의 파일 하나만 받는다

실행: fetch_dividends.py core kr world  (인자가 없으면 core)
Yahoo chart 의 events=div: 키가 필요 없고 과거 금액에 주식 분할이 반영돼 있다. 날짜는 거래소 현지 배당락일.
실패한 종목은 앞서 받은 값을 그대로 두고, 5% 넘게 실패하거나 종목 목록 하나라도 못 받으면 1 로 끝난다.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / 'New for anti' / 'public' / 'data'
OUT = {'core': DATA / 'dividends_v1.json', 'kr': DATA / 'dividends_kr_v1.json', 'world': DATA / 'dividends_world_v1.json'}
HISTORY = DATA / 'dividend_history'
HISTORY_YEARS = 10
TTM_DAYS = 120           # 네이버는 연말 배당락 뒤 결산 배당이 정해질 때까지 배당금을 비운다. 그동안 마지막 값을 쓴다
KEEP_DAYS = 400          # 묶음 파일에는 최근 12개월 남짓만 남긴다
API = 'https://{host}.finance.yahoo.com/v8/finance/chart/{symbol}?range=10y&interval=1wk&events=div'     # 1mo 는 주배당 ETF 의 지급분을 거의 다 빠뜨린다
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
    row = {'currency': r['meta'].get('currency'),
            'payments': [[dt.datetime.fromtimestamp(t + shift, dt.timezone.utc).date().isoformat(), round(a, 6)] for t, a in pays]}
    first = r['meta'].get('firstTradeDate')
    if first and first > time.time() - HISTORY_YEARS * 365.25 * 86400:
        row['first'] = dt.datetime.fromtimestamp(first + shift, dt.timezone.utc).date().isoformat()
    if first and first > time.time() - KEEP_DAYS * 86400:      # Yahoo 자료가 1년이 안 되면(최근 상장 등) 12개월 합계가 1년치가 아니다
        row['since'] = dt.datetime.fromtimestamp(first + shift, dt.timezone.utc).date().isoformat()
    return row


# --- 종목 목록 ---------------------------------------------------------------
def get(url: str) -> bytes:
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={**HEADERS, 'Accept': '*/*'}), timeout=30) as res:
                return res.read()
        except Exception:                 # noqa: BLE001
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def naver_pages(url: str, size: int) -> list[dict]:
    page = lambda n: json.loads(get(f'{url}?page={n}&pageSize={size}'))
    first = page(1)
    rows = list(first['stocks'])
    for n in range(2, (first['totalCount'] + size - 1) // size + 1):
        rows += page(n)['stocks']
    return rows


def kr_rows(stocks: list[dict], suffix: str) -> dict[str, str | None]:
    """ETN 은 분배금이 없는 채무증권이라 뺀다. 주식 이름은 화면이 이미 갖고 있다."""
    return {x['itemCode'] + suffix: x['stockName'] if x['stockEndType'] == 'etf' else None
            for x in stocks if x['stockEndType'] in ('etf', 'stock')}


def naver_ttm(code: str) -> float | None:
    infos = json.loads(get(f'https://m.stock.naver.com/api/stock/{code}/integration')).get('totalInfos') or []
    text = next((str(i.get('value') or '') for i in infos if i.get('code') == 'dividend'), '')
    hit = re.fullmatch(r'([\d,]+(?:\.\d+)?)원', text.strip())
    return float(hit[1].replace(',', '')) if hit else None


REIT_REF: dict[str, float] = {}      # 해외 리츠의 네이버 연간 배당금: Yahoo 에 빠진 회차가 있는지 화면이 견준다


def reit_rows(stocks: list[dict]) -> dict[str, str | None]:
    out = {}
    for x in stocks:
        if 'REIT' not in ((x.get('industryCodeType') or {}).get('industryGroupKor') or ''):
            continue
        code, nation = x['symbolCode'], x['nationType']
        if nation == 'USA' and re.fullmatch(r'[A-Z]{1,5}([.-][A-Z])?', code):
            symbol = code.replace('.', '-')
        elif nation == 'JPN':
            symbol = f'{code}.T'
        elif nation == 'HKG':
            symbol = f'{int(code):04d}.HK'
        else:
            continue
        out[symbol] = x['stockName']
        ref = re.fullmatch(r'\d+(\.\d+)?', str(x.get('dividend') or '').replace(',', ''))
        if ref and float(ref[0]) > 0:
            REIT_REF[symbol] = float(ref[0])
    return out


def us_etfs(text: str) -> dict[str, None]:
    rows = [line.split('|') for line in text.splitlines()[1:]]
    return {r[1].replace('.', '-'): None for r in rows if len(r) > 7 and r[5] == 'Y' and r[7] == 'N'}


def sheet(body: bytes) -> list[tuple]:
    import openpyxl                       # world 묶음에서만 필요하다
    ws = openpyxl.load_workbook(io.BytesIO(body), read_only=True, data_only=True).worksheets[0]
    ws.reset_dimensions()
    return list(ws.iter_rows(values_only=True))


def jp_funds(rows: list[tuple]) -> dict[str, None]:
    return {f'{r[1]}.T': None for r in rows if len(r) > 3 and re.match(r'ETF|REIT', str(r[3]))}


def hk_funds(rows: list[tuple]) -> dict[str, None]:
    kinds = ('Exchange Traded Products', 'Real Estate Investment Trusts')
    return {f'{int(r[0]):04d}.HK': None for r in rows if len(r) > 2 and r[2] in kinds and str(r[0]).isdigit()}


NAVER = 'https://m.stock.naver.com/api/stocks/marketValue/'
NAVER_WORLD = 'https://api.stock.naver.com/stock/exchange/{}/marketValue'
SOURCES = {
    'kr': {
        'KOSPI': lambda: kr_rows(naver_pages(NAVER + 'KOSPI', 100), '.KS'),
        'KOSDAQ': lambda: kr_rows(naver_pages(NAVER + 'KOSDAQ', 100), '.KQ'),
    },
    'world': {
        **{f'REIT {ex}': (lambda ex=ex: reit_rows(naver_pages(NAVER_WORLD.format(ex), 60)))
           for ex in ('NYSE', 'NASDAQ', 'AMEX', 'TOKYO', 'HONG_KONG')},
        'US ETF': lambda: us_etfs(get('https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt').decode()),
        'JP ETF': lambda: jp_funds(sheet(get('https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xlsx'))),
        'HK ETF': lambda: hk_funds(sheet(get('https://www.hkex.com.hk/eng/services/trading/securities/securitieslists/ListOfSecurities.xlsx'))),
    },
}


def universe(group: str, prev: dict) -> tuple[dict[str, str | None], bool]:
    """{Yahoo 기호: 이름}. 목록을 못 받으면 앞서 받은 종목으로 채운다."""
    out, ok = {}, True

    def one(item):
        name, load = item
        try:
            rows = load()
            if not rows:
                raise RuntimeError('empty list')
            return name, rows, None
        except Exception as exc:          # noqa: BLE001
            return name, {}, exc

    with ThreadPoolExecutor(4) as pool:
        for name, rows, exc in pool.map(one, SOURCES[group].items()):
            print(f'  {name}: {len(rows)}' if not exc else f'  LIST FAILED {name}: {exc}')
            ok = ok and not exc
            for symbol, label in rows.items():
                out[symbol] = out.get(symbol) or label
    if not ok:
        for symbol, row in prev.items():
            out.setdefault(symbol, row.get('name'))
    return out, ok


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


def read(name: str) -> dict:
    return json.loads(next(p for p in DATA.rglob(name)).read_text())


def core_symbols() -> list[str]:
    listed = [x for name in ('instruments_v1.json', 'aliases_ko_v1.json') for x in read(name).get('instruments') or []]
    return yahoo_symbols(read('kfa_market_v1.json')['quotes'], listed)


def shard(symbol: str) -> str:
    return symbol[0].upper()


def save_history(found: dict[str, dict]) -> None:
    """이번에 받은 종목만 바꿔 넣는다. 다른 묶음의 종목과 실패한 종목은 그대로 남는다."""
    HISTORY.mkdir(exist_ok=True)
    for name in sorted({shard(s) for s in found}):
        path = HISTORY / f'{name}.json'
        rows = json.loads(path.read_text()) if path.exists() else {}
        for symbol, row in found.items():
            if shard(symbol) == name:
                if row['p']:
                    rows[symbol] = row
                else:
                    rows.pop(symbol, None)
        body = ',\n'.join(f'{json.dumps(k)}:{json.dumps(v, separators=(",", ":"))}' for k, v in sorted(rows.items()))
        path.write_text(f'{{\n{body}\n}}\n')


def core_ttm() -> dict[str, float | None]:
    """국내 회사의 네이버 12개월 배당금. fetch_kfa_market.py 가 이미 받아 둔 값이다."""
    out = {}
    for q in read('kfa_market_v1.json')['quotes'].values():
        if q.get('currency') != 'USD':
            for line in (q, q.get('preferred')):
                if line:
                    ref = (line.get('naver_reference') or {}).get('dividend') or {}
                    out[line['code'] + ('.KQ' if line.get('exchange') == 'KOSDAQ' else '.KS')] = ref.get('value')
    return out


def keep_ttm(row: dict, value: float | None, prev: dict, prev_day: str, today: dt.date | None = None) -> None:
    if value is not None:
        row['ttm'] = value
    elif 'ttm' in prev:
        on = prev.get('ttm_on') or prev_day
        if on and ((today or dt.date.today()) - dt.date.fromisoformat(on)).days <= TTM_DAYS:
            row['ttm'], row['ttm_on'] = prev['ttm'], on


def run(group: str) -> bool:
    out = OUT[group]
    before = json.loads(out.read_text()) if out.exists() else {}
    prev, prev_day = before.get('symbols', {}), str(before.get('generated_at') or '')[:10]
    known = core_ttm() if group == 'core' else {}
    core, ok = core_symbols(), True
    if group == 'core':
        names = dict.fromkeys(core)
    else:
        names, ok = universe(group, prev)
        for symbol in core:
            names.pop(symbol, None)
    cut = (dt.date.today() - dt.timedelta(KEEP_DAYS)).isoformat()
    rows, failed, history = {}, [], {}

    def one(symbol):
        try:
            row = fetch(symbol)
            if row and (symbol in known or (group == 'kr' and not names[symbol])):
                keep_ttm(row, known[symbol] if symbol in known else naver_ttm(symbol[:6]), prev.get(symbol) or {}, prev_day)
            return symbol, row, None
        except Exception as exc:          # noqa: BLE001
            return symbol, prev.get(symbol), exc

    with ThreadPoolExecutor(6) as pool:
        for symbol, row, exc in pool.map(one, names):
            if exc:
                failed.append(symbol)
                print(f'FAILED {exc}', file=sys.stderr)
            if row and not exc:
                first = row.pop('first', None)
                history[symbol] = {'p': row['payments'], **({'f': first} if first else {})}
            if row:
                if symbol in REIT_REF:
                    row['ref'] = REIT_REF[symbol]
                row['payments'] = [p for p in row['payments'] if p[0] >= cut]
                rows[symbol] = {'name': names[symbol], **row} if names[symbol] else row
    print(f'{group}: {len(names)} symbols, {len(rows)} written, {len(failed)} failed')
    if not rows:
        return False
    save_history(history)
    doc = {'schema': 'dividends/1', 'generated_at': dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'),
           'source': 'Yahoo Finance chart events=div (split-adjusted, ex-dividend dates)'}
    body = ',\n'.join(f'{json.dumps(k)}:{json.dumps(v, ensure_ascii=False, separators=(",", ":"))}' for k, v in sorted(rows.items()))
    head = json.dumps(doc, ensure_ascii=False)[:-1]
    out.write_text(f'{head}, "symbols": {{\n{body}\n}}}}\n')
    return ok and len(failed) <= 0.05 * len(names)


def main(groups: list[str]) -> int:
    return 0 if all([run(g) for g in groups or ['core']]) else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
