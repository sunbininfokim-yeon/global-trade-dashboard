#!/usr/bin/env python3
"""US counterpart of build_kfa_pecr_snapshots.py: engine snapshots from SEC.

For each US filer it fetches SEC companyfacts (one file, no key) and the
submissions record (SIC code, fiscal-year end), then:

  * runs the PE/CR engine's own SEC path (build_pe_cr.build, source=SEC) with
    the filer's real fiscal-period layout (52/53-week years included);
  * converts the 10-K facts to the row shape of the investor / financial
    modules (dart_kfa/sec_rows.py) and runs investor_metrics (growth, ROIC,
    DuPont, accruals, Altman, Piotroski, dividends + buy-backs, EV bridge),
    financial_kpis for banks / insurers / brokers / card lenders;
  * adds the US-only items: RPO backlog, diluted-vs-basic share gap, SBC, R&D;
  * stores the FY / LTM denominators for the browser's market multiples.

Output: New for anti/public/data/kfa_pecr/us_<TICKER>_v1.json and index entries
keyed us_<TICKER> (industry kit from the SIC code). companyfacts carries no
dimensional facts, so segments / operating figures come from the original 10-K,
for selected companies only (--detail).

Universe: Naver's NASDAQ / NYSE 시가총액 ranking (no key), mapped to CIKs with
SEC's company_tickers.json. Filers without US-GAAP 10-K facts (20-F foreign
issuers such as TSMC) are skipped.

SEC asks automated clients to identify themselves; the User-Agent comes from
$SEC_USER_AGENT, with a generic default.

Usage:
    python3 tools/ops/build_kfa_sec_snapshots.py [TICKER ...] [--universe NASDAQ:100,NYSE:100]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / 'New for anti' / 'scripts' / 'dart'
OUT_DIR = ROOT / 'New for anti' / 'public' / 'data' / 'kfa_pecr'
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(Path(__file__).resolve().parent))

BUILDER_VERSION = '2026-12-25.us5'   # us5: 주당 배당금, 고른 회사의 10-K 원본 부문·운영 지표. us4: industry_kpi (산업별 핵심). us3: investor_metrics.history (카드 연도별 추이)
UA = os.environ.get('SEC_USER_AGENT') or 'global-trade-dashboard research client'
NAVER_US = 'https://api.stock.naver.com/stock/exchange/{market}/marketValue?page={page}&pageSize=100'
DEFAULT = ['AAPL', 'MSFT', 'NVDA', 'AMZN', 'GOOGL', 'META', 'TSLA', 'JPM', 'BAC', 'WMT', 'COST', 'LLY', 'JNJ',
           'XOM', 'BA', 'CAT', 'KO', 'NFLX', 'INTC', 'AMD']


def fetch(url: str, cache: Path | None = None, ua: str = UA) -> bytes:
    if cache and cache.exists() and cache.stat().st_size:
        return cache.read_bytes()
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': ua, 'Accept': 'application/json'})
            with urllib.request.urlopen(req, timeout=60) as res:
                data = res.read()
            time.sleep(0.6)           # SEC fair-access: ≤ 2 requests/second (SEC cap is 10)
            if cache:
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_bytes(data)
            return data
        except Exception as exc:      # noqa: BLE001 -- retried, then raised
            last = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f'{url}: {last}')


def universe(spec: str) -> list[tuple[str, str]]:
    """'NASDAQ:100,NYSE:100' -> [(ticker, reuters code)] by 시가총액."""
    out = []
    for part in filter(None, spec.split(',')):
        market, _, n = part.partition(':')
        want, page, got = int(n or 100), 1, []
        while len(got) < want and page <= 40:
            rows = json.loads(fetch(NAVER_US.format(market=market.upper(), page=page),
                                    ua='Mozilla/5.0 (compatible; global-trade-dashboard/1.0)')).get('stocks') or []
            if not rows:
                break
            got += [((r.get('symbolCode') or '').replace(' ', '-').replace('.', '-'), r.get('reutersCode'))
                    for r in rows if r.get('stockEndType') == 'stock' and r.get('symbolCode')]
            page += 1
        out += got[:want]
    return out


def reuters_for(ticker: str, exchange: str | None) -> str:
    return f'{ticker}.O' if (exchange or '').upper().startswith('NASDAQ') else ticker.replace('-', '')


def us_monthly(reuters: str) -> dict:
    """{'YYYYMM': close} from Naver's US monthly chart (no key)."""
    base = reuters.split('.')[0]
    end = dt.date.today().strftime('%Y%m%d') + '0000'
    for code in dict.fromkeys([reuters, f'{base}.K', base, f'{base}.O']):
        try:
            rows = json.loads(fetch(f'https://api.stock.naver.com/chart/foreign/item/{code}/month?startDateTime=202201010000&endDateTime={end}',
                                    ua='Mozilla/5.0 (compatible; global-trade-dashboard/1.0)'))
        except Exception:      # noqa: BLE001 -- try the next Reuters suffix
            continue
        if rows:
            return {str(r['localDate'])[:6]: float(r['closePrice']) for r in rows if r.get('closePrice')}
    return {}


def merge_predecessor(facts: dict, cik10: str, cache: Path) -> tuple[dict, list[str]]:
    """A holding-company reorganisation (ExxonMobil, 2026) moves the ticker to a
    new registrant whose companyfacts carry only the filings since; the 10-K
    history stays under the old CIK. The new filer's facts cite those earlier
    filings by accession number (0000034088-26-...), so the predecessor is
    found from the accession prefixes and its facts are merged in, newest
    filing winning on duplicates."""
    gaap = (facts.get('facts') or {}).get('us-gaap') or {}
    prefixes = {str(p.get('accn') or '')[:10] for c in gaap.values() for pts in (c.get('units') or {}).values() for p in pts}
    prefixes = sorted(x for x in prefixes if x.isdigit() and x != cik10)
    merged_from = []
    for old in prefixes[:2]:
        try:
            prior = json.loads(fetch(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{old}.json', cache / f'facts_{old}.json'))
        except Exception:      # noqa: BLE001 -- an accession prefix can be a filing agent, not a filer
            continue
        pg = (prior.get('facts') or {}).get('us-gaap') or {}
        if not pg:
            continue
        for concept, body in pg.items():
            dest = gaap.setdefault(concept, {'units': {}})
            for unit, pts in (body.get('units') or {}).items():
                have = {(q.get('accn'), q.get('start'), q.get('end'), q.get('val')) for q in dest['units'].get(unit, [])}
                dest['units'].setdefault(unit, []).extend(
                    q for q in pts if (q.get('accn'), q.get('start'), q.get('end'), q.get('val')) not in have)
        merged_from.append(old)
    return facts, merged_from


def annual_filing(ciks: list[str], fye: str, cache: Path) -> dict | None:
    """회계연도 말이 fye 인 10-K 의 폴더 주소와 파일 이름 (정정본 10-K/A 는 쓰지 않는다)."""
    for cik in ciks:
        subm = json.loads(fetch(f'https://data.sec.gov/submissions/CIK{cik}.json', cache / f'subm_{cik}.json'))
        pages = [subm['filings']['recent']]
        for extra in [None, *(subm['filings'].get('files') or [])[:2]]:
            r = pages[0] if extra is None else json.loads(fetch(f"https://data.sec.gov/submissions/{extra['name']}", cache / extra['name']))
            i = next((i for i, f in enumerate(r['form']) if f == '10-K' and r['reportDate'][i] == fye), None)
            if i is not None:
                acc = r['accessionNumber'][i]
                return {'accession': acc, 'document': r['primaryDocument'][i],
                        'base': f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}"}
    return None


def filing_detail(ciks: list[str], fye: str, sic, cache: Path) -> dict:
    """10-K 원본에서 부문·제품·지역·고객(segments)과 운영 지표(operating)를 읽는다. companyfacts 에는 없는 값이다."""
    from dart_kfa.sec_industry import profile  # noqa: E402
    from dart_kfa.sec_operating import PROFILES, sec_operating  # noqa: E402
    from dart_kfa.sec_segments import labels_from_linkbase, sec_segments  # noqa: E402
    filing = annual_filing(ciks, fye, cache)
    if not filing:
        return {'segments': None, 'segments_input': 'no_10k_for_fiscal_year', 'operating_metrics': None}
    acc, base = filing['accession'], filing['base']
    names = [f['name'] for f in json.loads(fetch(f'{base}/index.json', cache / f'{acc}_index.json'))['directory']['item']]
    pick = lambda *ends: next((n for e in ends for n in names if n.endswith(e)), None)  # noqa: E731
    url = f"{base}/{filing['document']}"
    seg = None
    if pick('_htm.xml'):
        lab = pick('_lab.xml', '.xsd')      # 라벨을 스키마 안에 넣는 회사도 있다 (Microsoft)
        labels = labels_from_linkbase(fetch(f'{base}/{lab}', cache / f'{acc}_{lab}').decode('utf-8', 'ignore')) if lab else {}
        seg = sec_segments(fetch(f"{base}/{pick('_htm.xml')}", cache / f'{acc}_htm.xml'), fiscal_year_end=fye, labels=labels,
                           accession=acc, source_url=url)
    pid, operating = profile(sic)[0], None
    if pid in PROFILES:
        operating = sec_operating(fetch(url, cache / f'{acc}.htm').decode('utf-8', 'ignore'), pid, int(fye[:4]))
        if operating:
            operating.update(receipt=acc, url=url)
    return {'segments': seg, 'segments_input': 'sec_10k_instance' if seg else 'not_tagged_in_10k', 'operating_metrics': operating}


def add_detail(snap: dict, cache: Path, wanted: bool, old: dict | None) -> None:
    """원본 10-K 는 크기가 커서 고른 회사(--detail 또는 이미 붙어 있는 회사)만 읽는다. 실패하면 같은 회계연도의 이전 값을 지키고 알린다."""
    keys = ('segments', 'segments_input', 'operating_metrics')
    had = bool(old and (old.get('segments') or old.get('operating_metrics')))
    if not (wanted or had):
        snap.update(segments=None, segments_input='not_selected', operating_metrics=None)
        return
    same = had and old.get('fiscal_year_end') == snap['fiscal_year_end']
    try:
        snap.update(filing_detail([snap['cik'], *(snap.get('predecessor_ciks') or [])], snap['fiscal_year_end'], snap['sic'], cache))
    except Exception as exc:  # noqa: BLE001 -- the financial snapshot still publishes
        print(f"  detail {snap['ticker']}: {type(exc).__name__}: {exc}"[:300], file=sys.stderr)
        snap.update({k: old.get(k) for k in keys} if same else {'segments': None, 'segments_input': 'fetch_failed', 'operating_metrics': None})


def build_one(ticker: str, cik: str, reuters: str | None, cache: Path, today: dt.date) -> dict:
    from build_pe_cr import build  # noqa: E402
    from dart_kfa.financial_kpis import financial_kpis  # noqa: E402
    from dart_kfa.investor_metrics import investor_metrics  # noqa: E402
    from dart_kfa import sec_rows  # noqa: E402
    from dart_kfa.sec_industry import sec_industry  # noqa: E402

    cik10 = cik.zfill(10)
    facts = json.loads(fetch(f'https://data.sec.gov/api/xbrl/companyfacts/CIK{cik10}.json', cache / f'facts_{cik10}.json'))
    subm = json.loads(fetch(f'https://data.sec.gov/submissions/CIK{cik10}.json', cache / f'subm_{cik10}.json'))
    if not ((facts.get('facts') or {}).get('us-gaap')):
        raise RuntimeError('no us-gaap facts (foreign private issuer?)')
    ends = sec_rows.fiscal_year_ends(facts)
    predecessors = []
    if not ends or ends[-1] < (today - dt.timedelta(days=550)).isoformat():
        facts, predecessors = merge_predecessor(facts, cik10, cache)
        ends = sec_rows.fiscal_year_ends(facts)
    if not ends or ends[-1] < (today - dt.timedelta(days=550)).isoformat():
        raise RuntimeError('no recent 10-K')
    fye = ends[-1]
    fy = int(fye[:4])
    sic = subm.get('sic')
    kit = sec_rows.kit_for_sic(sic)
    fin_kind = sec_rows.financial_kind_for_sic(sic)
    financial = kit == 'financial'
    name = subm.get('name') or facts.get('entityName')
    exchange = (subm.get('exchanges') or [None])[0]
    reuters = reuters or reuters_for(ticker, exchange)

    payload = {'source': 'SEC', 'entity_id': cik10, 'companyfacts': facts, 'fiscal_year_end': fye,
               'report_periods': sec_rows.report_periods(facts, fye), 'fs_div': 'CFS', 'currency': 'USD',
               'corp': {'corp_name': name, 'industry_kit': kit, 'sic': sic}}
    if financial:
        payload['entity_policy'] = {'is_financial_entity': True}
    result = build(payload, 'annual')

    fy_reports = sec_rows.annual_rows(facts, ends)
    rows = fy_reports.get(fy) or []
    def row(aid):
        r = next((x for x in rows if x['account_id'] == aid), None)
        return float(r['thstrm_amount']) if r and r.get('thstrm_amount') not in (None, '') else None
    revenue = row('ifrs-full_Revenue')
    extras = sec_rows.us_extras(facts, fye, revenue)
    debt = sum(v for v in (row('ifrs-full_ShorttermBorrowings'), row('ifrs-full_CurrentPortionOfLongtermBorrowings'),
                           row('ifrs-full_LongtermBorrowings')) if v is not None)
    leases = sum(v for v in (row('ifrs-full_CurrentLeaseLiabilities'), row('ifrs-full_NoncurrentLeaseLiabilities')) if v is not None)
    cash = row('ifrs-full_CashAndCashEquivalents')
    op = row('dart_OperatingIncomeLoss')
    da = row('ifrs-full_AdjustmentsForDepreciationAndAmortisationExpense')
    if da is None:   # Microsoft tags depreciation and intangible amortization separately
        parts = [sec_rows._value(facts, [c], fye, True)[0] for c in ('Depreciation', 'AmortizationOfIntangibleAssets')]
        da = sum(p for p in parts if p is not None) if parts[0] is not None else None
    cfo = row('ifrs-full_CashFlowsFromUsedInOperatingActivities')
    capex = sum(v for v in (row('ifrs-full_PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities'),
                            row('ifrs-full_PurchaseOfIntangibleAssetsClassifiedAsInvestingActivities')) if v is not None)
    ebitda = op + da if op is not None and da is not None and not financial else None
    net_debt = debt + leases - cash if cash is not None and not financial else None
    bases = {'fy': {'period_end': fye, 'receipt': f'SEC-10K-{fye}', 'revenue': revenue, 'operating_income': op,
                    'net_income_parent': row('ifrs-full_ProfitLossAttributableToOwnersOfParent'),
                    'net_income': row('ifrs-full_ProfitLoss'),
                    'parent_equity': row('ifrs-full_EquityAttributableToOwnersOfParent'), 'equity': row('ifrs-full_Equity'),
                    'ebitda': ebitda, 'ebitda_card': 'sec_op_plus_da' if ebitda is not None else None,
                    'net_debt': net_debt, 'net_debt_card': 'sec_debt_plus_operating_leases_minus_cash' if net_debt is not None else None,
                    'fcf': cfo - capex if cfo is not None else None, 'fcf_card': 'sec_cfo_minus_capex', 'cfo': cfo, 'cfo_card': 'sec'}}
    l = sec_rows.ltm(facts, fye)
    if l:
        bases['ltm'] = l
    investor = investor_metrics(fy_reports, fiscal_year=fy, financial=financial, dilution=extras.get('dilution'),
                                issued_common=(extras.get('dilution') or {}).get('issued_common'),
                                lease_in_net_debt=True, ebitda=ebitda, ebitda_card='sec_op_plus_da',
                                kit=result.get('industry'))
    if investor.get('shareholder') is not None:
        investor['shareholder']['dividends'] = sec_rows.us_dividends(facts, ends)
    quarterly = None
    try:
        from dart_kfa.quarterly import series  # noqa: E402
        quarterly = series(sec_rows.sec_points(facts), closes=us_monthly(reuters), shares=sec_rows.shares_outstanding(facts))
        quarterly['shares'] = {'common': sec_rows.shares_outstanding(facts), 'preferred': None}
    except Exception as exc:  # noqa: BLE001 -- the snapshot still publishes
        print(f'  quarterly {ticker}: {type(exc).__name__}: {exc}', file=sys.stderr)
    fin = None
    if fin_kind:
        fin = financial_kpis(rows, kind=fin_kind)
        if fin:
            fin['fiscal_year'] = fy
    return {
        'schema': 'kfa_pecr_snapshot/1', 'source': 'SEC', 'currency': 'USD', 'market': 'US',
        'generated_at': today.isoformat(), 'builder_version': BUILDER_VERSION,
        'engine': 'New for anti/scripts/dart/build_pe_cr.py (source=SEC)',
        'engine_commit': subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'],
                                        capture_output=True, text=True).stdout.strip() or None,
        'corp_code': f'us_{ticker}', 'cik': cik10, 'ticker': ticker, 'stock_code': reuters, 'entity': name,
        'sic': sic, 'sic_description': subm.get('sicDescription'), 'exchange': exchange,
        'predecessor_ciks': predecessors or None,
        'fiscal_year': fy, 'fiscal_year_end': fye, 'fs_div': 'CFS',
        'receipts': {'FY': f'SEC-10K-{fye}'}, 'latest_filing': (subm.get('filings', {}).get('recent', {}).get('accessionNumber') or [None])[0],
        'market_input': 'naver_us_daily', 'pe_cr': result, 'valuation_bases': bases, 'investor_metrics': investor,
        'industry_kpi': sec_industry(facts, sic, fye),
        'order_backlog': extras.get('backlog'), 'note_items': extras.get('note_items'), 'financial_kpis': fin,
        'segments': None, 'segments_input': 'not_selected', 'operating_metrics': None, 'quarterly': quarterly,
    }


def refresh_industry(cache: Path, today: dt.date, detail: set[str] = frozenset(), only: set[str] | None = None) -> int:
    """이미 있는 us_ 스냅샷의 산업 지표·주당 배당금과, 고른 회사의 10-K 원본 값만 다시 쓴다. CIK 가 스냅샷에 있어 data.sec.gov 의 companyfacts 만 부른다."""
    from dart_kfa import sec_rows  # noqa: E402
    from dart_kfa.sec_industry import sec_industry  # noqa: E402
    done = 0
    for path in sorted(OUT_DIR.glob('us_*_v1.json')):
        snap = json.loads(path.read_text())
        if only is not None and snap['ticker'] not in only:
            continue
        facts = json.loads(fetch(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{snap['cik']}.json", cache / f"facts_{snap['cik']}.json"))
        if snap.get('predecessor_ciks'):
            facts, _ = merge_predecessor(facts, snap['cik'], cache)
        ends = sec_rows.fiscal_year_ends(facts)
        snap['industry_kpi'] = sec_industry(facts, snap.get('sic'), ends[-1]) if ends else None
        if snap['industry_kpi']:
            snap['industry_kpi']['generated_at'] = today.isoformat()
        sh = (snap.get('investor_metrics') or {}).get('shareholder')
        if sh is not None and ends:
            sh['dividends'] = sec_rows.us_dividends(facts, [e for e in ends if e <= snap['fiscal_year_end']])
        add_detail(snap, cache, snap['ticker'] in detail, json.loads(json.dumps(snap)))
        path.write_text(json.dumps(snap, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n')
        done += bool(snap['industry_kpi'])
        print(f"{path.stem}: {(snap['industry_kpi'] or {}).get('core')}", file=sys.stderr)
    print(f'{done} industry frames', file=sys.stderr)
    return 0


def main() -> int:
    from build_kfa_pecr_snapshots import slim  # noqa: E402 -- also compacts card inputs to parts
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('tickers', nargs='*')
    ap.add_argument('--universe', default='', help="e.g. 'NASDAQ:150,NYSE:150'")
    ap.add_argument('--cache', type=Path, default=Path(os.environ.get('TMPDIR', '/tmp')) / 'kfa_sec_cache')
    ap.add_argument('--skip-fresh', action='store_true', help='skip when the newest SEC filing is unchanged')
    ap.add_argument('--industry-only', action='store_true', help='refresh industry_kpi of the existing us_ snapshots (data.sec.gov only)')
    ap.add_argument('--detail', default='', help='tickers (comma separated) whose original 10-K is read for segments and operating figures; '
                                                 'companies that already have them are kept up to date without this')
    args = ap.parse_args()
    detail = {t.strip().upper() for t in args.detail.split(',') if t.strip()}
    today = dt.date.today()
    if args.industry_only:
        return refresh_industry(args.cache, today, detail, {t.upper() for t in args.tickers} or None)
    tickers = json.loads(fetch('https://www.sec.gov/files/company_tickers.json', args.cache / 'company_tickers.json'))
    cik_by = {v['ticker'].upper(): str(v['cik_str']) for v in tickers.values()}
    targets = [(t.upper(), None) for t in (args.tickers or ([] if args.universe else DEFAULT))]
    if args.universe:
        targets += universe(args.universe)
        # 순위 밖으로 밀렸거나 따로 추가한 회사(FCX, BTU)도 새 공시가 나오면 갱신한다
        targets += [(p.name[3:-8], None) for p in sorted(OUT_DIR.glob('us_*_v1.json'))]
    seen, built, failed, skipped = set(), {}, {}, 0
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for ticker, reuters in targets:
        t = ticker.upper()
        if t in seen:
            continue
        seen.add(t)
        cik = cik_by.get(t) or cik_by.get(t.replace('-', '.'))
        if not cik:
            failed[t] = 'no CIK'
            continue
        path = OUT_DIR / f'us_{t}_v1.json'
        try:
            if args.skip_fresh and path.exists():
                old = json.loads(path.read_text())
                subm = json.loads(fetch(f'https://data.sec.gov/submissions/CIK{cik.zfill(10)}.json'))
                newest = (subm.get('filings', {}).get('recent', {}).get('accessionNumber') or [None])[0]
                if old.get('builder_version') == BUILDER_VERSION and newest == old.get('latest_filing'):
                    skipped += 1
                    continue
            old = json.loads(path.read_text()) if path.exists() else None
            snap = slim(build_one(t, cik, reuters, args.cache, today))
            add_detail(snap, args.cache, t in detail, old)
        except Exception as exc:  # noqa: BLE001 -- one filer must not stop the batch
            failed[t] = f'{type(exc).__name__}: {exc}'[:200]
            print(f'FAIL {t}: {failed[t]}', file=sys.stderr)
            continue
        path.write_text(json.dumps(snap, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n')
        built[f'us_{t}'] = {'entity': snap['entity'], 'stock_code': snap['stock_code'], 'ticker': t, 'market': 'US',
                            'fiscal_year': snap['fiscal_year'], 'fs_div': 'CFS', 'industry': snap['pe_cr'].get('industry'),
                            'financial': snap['pe_cr'].get('industry') == 'financial', 'currency': 'USD'}
        print(f'ok   {t} {snap["entity"]} FY{snap["fiscal_year"]} {snap["pe_cr"].get("industry")} sic={snap["sic"]}', file=sys.stderr)
    idx_path = OUT_DIR / 'index_v1.json'
    doc = json.loads(idx_path.read_text()) if idx_path.exists() else {'index': {}}
    doc['index'].update(built)
    doc.update(schema='kfa_pecr_index/1', generated_at=today.isoformat(), count=len(doc['index']),
               index=dict(sorted(doc['index'].items())))
    idx_path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + '\n')
    print(f'{len(built)} written, {skipped} fresh, {len(failed)} failed', file=sys.stderr)
    return 0 if built or skipped or not failed else 1


if __name__ == '__main__':
    sys.exit(main())
