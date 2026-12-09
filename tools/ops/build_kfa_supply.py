#!/usr/bin/env python3
"""공급망 (고객사·공급사) 스냅샷: New for anti/public/data/kfa_pecr/supply_v1.json.

1. OpenDART list.json 으로 최근 15개월 사업보고서(A001) 접수 목록을 90일 창씩 훑는다
   (corp_code 없이 시장 전체; 유가·코스닥 상장사).
2. 회사마다 가장 최근 사업보고서 본문(document.xml)의 'II. 사업의 내용'에서 매출처·매입처를 읽어
   (dart_kfa/supply_chain.py) DART 고유번호 목록의 회사 이름과 맞춘다.
3. 이미 읽은 접수번호는 다시 받지 않는다 — 매일 돌면 새로 낸 사업보고서만 읽는다.

문서는 수 MB 라 디스크에 캐시하지 않고 읽은 결과만 남긴다.

Usage (key from the environment only):
    DART_API_KEY=... python3 tools/ops/build_kfa_supply.py [--max-minutes 30] [--max-docs 400]
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'New for anti' / 'scripts' / 'dart'))
sys.path.insert(0, str(ROOT / 'tools' / 'ops'))
from build_kfa_pecr_snapshots import API, Dart, BudgetExhausted  # noqa: E402
from dart_kfa.supply_chain import PARSER, name_index, relations  # noqa: E402

OUT = ROOT / 'New for anti' / 'public' / 'data' / 'kfa_pecr' / 'supply_v1.json'
LOOKBACK_DAYS = 455
# OpenDART 이용 규정: 키당 하루 20,000건, 짧은 시간에 몰아 부르면 일시 차단. 같은 키를 매일 도는 다른
# 작업도 쓰므로 이 작업은 문서 사이 0.6초 이상 쉬고(분당 100건 이하) 하루 상한(--max-docs)을 둔다.
DOC_PAUSE = 0.6


def corp_list(dart: Dart):
    blob = dart.get_bytes('corpCode.xml')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        s = z.read(z.namelist()[0]).decode('utf-8')
    return [(a, b, c.strip()) for a, b, c in re.findall(
        r'<corp_code>(\d+)</corp_code>\s*<corp_name>([^<]*)</corp_name>.*?<stock_code>([^<]*)</stock_code>', s, re.S)]


def annual_filings(dart: Dart, today: dt.date) -> dict[str, dict]:
    """corp_code -> newest 사업보고서 {receipt, date, name, stock} (유가 Y · 코스닥 K)."""
    best: dict[str, dict] = {}
    end = today
    start_all = today - dt.timedelta(days=LOOKBACK_DAYS)
    while end > start_all:
        start = max(start_all, end - dt.timedelta(days=89))
        for cls in ('Y', 'K'):
            page = 1
            while True:
                r = dart.get('list.json', bgn_de=start.strftime('%Y%m%d'), end_de=end.strftime('%Y%m%d'),
                             pblntf_detail_ty='A001', corp_cls=cls, page_no=page, page_count=100)
                for x in r.get('list') or []:
                    if '사업보고서' not in (x.get('report_nm') or ''):
                        continue
                    cur = best.get(x['corp_code'])
                    if cur is None or x['rcept_no'] > cur['receipt']:
                        best[x['corp_code']] = {'receipt': x['rcept_no'], 'date': x['rcept_dt'],
                                                'name': x['corp_name'], 'stock': x.get('stock_code') or None}
                if page >= int(r.get('total_page') or 1):
                    break
                page += 1
        end = start - dt.timedelta(days=1)
    return best


def main_doc(key: str, receipt: str) -> str | None:
    q = urllib.parse.urlencode({'crtfc_key': key, 'rcept_no': receipt})
    for attempt in range(3):
        try:
            req = urllib.request.Request(f'{API}/document.xml?{q}', headers={'User-Agent': 'global-trade-dashboard/1.0'})
            with urllib.request.urlopen(req, timeout=120) as res:
                data = res.read()
        except Exception as exc:  # noqa: BLE001
            print(f'  retry document {receipt}: {str(exc).replace(key, "<key>")}', file=sys.stderr)
            time.sleep(3 * (attempt + 1))
            continue
        if data[:2] != b'PK':
            if b'020' in data[:200]:
                raise BudgetExhausted('OpenDART 020')
            return None
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            main = f'{receipt}.xml' if f'{receipt}.xml' in names else max(names, key=lambda n: z.getinfo(n).file_size)
            return z.read(main).decode('utf-8', errors='ignore')
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache', type=Path, default=Path(os.environ.get('TMPDIR', '/tmp')) / 'kfa_pecr_cache')
    ap.add_argument('--max-minutes', type=float, default=None)
    ap.add_argument('--max-docs', type=int, default=300, help='documents per run (daily budget share)')
    ap.add_argument('--pause', type=float, default=DOC_PAUSE, help='seconds between documents (at least 0.6)')
    ap.add_argument('--only', default='', help='comma-separated corp_codes (test)')
    args = ap.parse_args()
    key = os.environ.get('DART_API_KEY', '').strip()
    if not key:
        print('DART_API_KEY is not set', file=sys.stderr)
        return 2
    today = dt.date.today()
    deadline = time.monotonic() + args.max_minutes * 60 if args.max_minutes else None
    dart = Dart(key, args.cache)
    prev = json.loads(OUT.read_text()).get('companies', {}) if OUT.exists() else {}
    idx = name_index(corp_list(dart))
    filings = annual_filings(dart, today)
    only = {c.strip() for c in args.only.split(',') if c.strip()}
    # 큰 회사 먼저: 엔진 스냅샷이 있는 회사(시가총액 상위·기업집단 계열) → 나머지는 최근 공시 순
    big = {p.name.split('_')[0] for p in OUT.parent.glob('*_v1.json')}
    newest_first = sorted(filings.items(), key=lambda kv: kv[1]['date'], reverse=True)
    todo = [c for c, f in sorted(newest_first, key=lambda kv: kv[0] not in big)
            if (not only or c in only) and ((prev.get(c) or {}).get('receipt') != f['receipt']
                                               or (prev.get(c) or {}).get('parser') != PARSER)]
    print(f'{len(filings)} annual reports, {len(todo)} to read')
    companies = dict(prev)
    done = 0

    def save():
        OUT.write_text(json.dumps({
            'schema': 'kfa_supply/1', 'generated_at': today.isoformat(), 'count': len(companies),
            'source': '각 회사 사업보고서 II. 사업의 내용의 주요 매출처·매입처 (문장과 표). DART 고유번호 목록의 회사 이름과 맞는 것만',
            'companies': dict(sorted(companies.items())),
        }, ensure_ascii=False, separators=(',', ':')) + '\n')

    try:
        for corp in todo:
            if (deadline and time.monotonic() > deadline) or (args.max_docs and done >= args.max_docs):
                break
            f = filings[corp]
            t0 = time.monotonic()
            doc = main_doc(key, f['receipt'])
            time.sleep(max(0.0, max(DOC_PAUSE, args.pause) - (time.monotonic() - t0)) + 0.1)
            done += 1
            if not doc:
                companies[corp] = {**f, 'customers': [], 'suppliers': [], 'status': 'no_document', 'parser': PARSER}
                continue
            rel = relations(doc, idx, corp)
            companies[corp] = {**f, **rel, 'parser': PARSER}
            if done % 50 == 0:
                save()
                print(f'  {done}/{len(todo)}', flush=True)
    except BudgetExhausted as exc:
        print(f'stopped: {exc}', file=sys.stderr)
    save()
    links = sum(len(c.get('customers') or []) + len(c.get('suppliers') or []) for c in companies.values())
    print(f'read {done}, companies {len(companies)}, named links {links}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
