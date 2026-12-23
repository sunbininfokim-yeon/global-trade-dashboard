#!/usr/bin/env python3
"""Run Codex's PE/CR engine on live OpenDART filings and publish the results.

The engine (New for anti/scripts/dart/build_pe_cr.py, dart_kfa/pe_cr*.py) is
offline-only: it takes saved OpenDART responses and returns `pe_cr` cards.
Its own handoff (docs/PE_CR_ENGINE.md, "사용과 Claude 인수인계") says the
Worker must not re-implement the formulas but serve the engine's output.
This script is that bridge for now: fetch -> engine -> static JSON under
New for anti/public/data/kfa_pecr/<corp_code>_v1.json, which the calculator
reads alongside the live /api/dart-financials response.

Per company it fetches (key from the environment only, never written):
  company.json                    induty_code -> engine's industry kit
  fnlttSinglAcntAll FY/Q1/H1/Q3   latest fiscal year, CFS or OFS (one basis)
  fnlttSinglAcntAll FY            two prior years, for opening balances
  cprndNrdmpBlce / entrprsBilScritsNrdmpBlce / srtpdPsndbtNrdmpBlce
                                  회사채 / CP / 단기사채 미상환 잔액 (FY report)

The 미상환 잔액 responses carry no unit. The engine's tests assume 백만원,
which is the usual layout but not guaranteed, so the unit is chosen by
cross-checking the corporate-bond total against the balance-sheet bond
balance (BS ifrs-full_BondsIssued / dart_Bonds...). If no scale lands within
a 3x band, funding is left out for that company rather than guessed.

Raw responses are cached under --cache (default: a scratch dir) so a rerun
does not spend API quota; nothing raw is published.

Usage:
    DART_API_KEY=... python3 tools/ops/build_kfa_pecr_snapshots.py [corp_code ...]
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
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / 'New for anti' / 'scripts' / 'dart'
OUT_DIR = ROOT / 'New for anti' / 'public' / 'data' / 'kfa_pecr'
API = 'https://opendart.fss.or.kr/api'
PAUSE = 0.15

# Validation set named in docs/PE_CR_ENGINE.md "배포 전 필수": 제조, 반도체,
# 조선/건설, 해운, 금융 -- plus 유통·IT·방산 and the unlisted filers the user
# asked about. (corp_code, KRX code or None, label for logs)
DEFAULT_TARGETS = [
    ('00126380', '005930', '삼성전자'),        # 제조/전자
    ('00164779', '000660', 'SK하이닉스'),      # 반도체
    ('00164830', '009540', 'HD한국조선해양'),  # 조선
    ('00111704', '042660', '한화오션'),        # 조선
    ('00126478', '010140', '삼성중공업'),      # 조선
    ('00164478', '000720', '현대건설'),        # 건설
    ('00120438', None, '롯데건설'),            # 건설, 비상장
    ('00164645', '011200', 'HMM'),             # 해운
    ('00122737', '028670', '팬오션'),          # 해운
    ('00872984', '139480', '이마트'),          # 유통
    ('00266961', '035420', 'NAVER'),           # IT
    ('00159616', '034020', '두산에너빌리티'),  # 기계
    ('00819268', None, '연합자산관리'),        # 금융: NPL
    ('00416593', None, '대신에프앤아이'),      # 금융: NPL
    ('00688996', '105560', 'KB금융'),          # 금융: 은행지주 (Basel)
    ('00382199', '055550', '신한지주'),        # 금융: 은행지주 (Basel)
    ('00168933', None, 'DB생명보험'),          # 보험 (K-ICS), 비상장
    ('00126256', '032830', '삼성생명'),        # 보험 (K-ICS)
    ('00159102', '005830', 'DB손해보험'),      # 보험 (K-ICS)
    ('00296290', '039490', '키움증권'),        # 증권 (NCR)
    ('00222374', None, '현대카드'),            # 카드 (조정자기자본비율), 비상장
    ('00208514', None, '현대캐피탈'),          # 캐피탈 (조정자기자본비율), 비상장
]

FUNDING_ENDPOINTS = {
    'corporate_bond': 'cprndNrdmpBlce',
    'commercial_paper': 'entrprsBilScritsNrdmpBlce',
    'short_term_bond': 'srtpdPsndbtNrdmpBlce',
}
FUNDING_LABEL = {'corporate_bond': '회사채', 'commercial_paper': '기업어음(CP)', 'short_term_bond': '단기사채'}
REPRT = {'FY': '11011', 'Q1': '11013', 'H1': '11012', 'Q3': '11014'}


class BudgetExhausted(RuntimeError):
    """OpenDART daily quota (20,000 calls per key) or this run's --max-calls."""


class DartMaintenance(BudgetExhausted):
    """OpenDART status 800 (시스템 점검): every later call would come back empty
    and overwrite good snapshots with degraded ones, so the run stops."""


def _maintenance(data: bytes) -> bool:
    return b'<status>800</status>' in data[:400] or b'"status":"800"' in data[:400].replace(b' ', b'')


class Dart:
    def __init__(self, key: str, cache: Path, max_calls: int | None = None):
        import threading
        self.key, self.cache, self.max_calls, self.calls = key, cache, max_calls, 0
        self._lock = threading.Lock()
        cache.mkdir(parents=True, exist_ok=True)

    def _spend(self):
        with self._lock:
            if self.max_calls is not None and self.calls >= self.max_calls:
                raise BudgetExhausted(f'--max-calls {self.max_calls} reached')
            self.calls += 1

    def get_bytes(self, path: str, **params) -> bytes | None:
        """Binary endpoint (fnlttXbrl.xml zip), cached; None on an API error body."""
        name = path.replace('.xml', '') + '_' + '_'.join(f'{k}={v}' for k, v in sorted(params.items())) + '.bin'
        hit = self.cache / name
        if hit.exists():
            data = hit.read_bytes()
            return data or None
        q = urllib.parse.urlencode({'crtfc_key': self.key, **params})
        for attempt in range(3):
            self._spend()
            try:
                req = urllib.request.Request(f'{API}/{path}?{q}', headers={'User-Agent': 'global-trade-dashboard/1.0'})
                with urllib.request.urlopen(req, timeout=90) as res:
                    data = res.read()
            except Exception as exc:
                print(f'  retry {path}: {str(exc).replace(self.key, "<key>")}', file=sys.stderr)
                time.sleep(3 * (attempt + 1))
                continue
            time.sleep(PAUSE)
            if _maintenance(data):
                raise DartMaintenance(f'OpenDART 800 maintenance on {path}')
            ok = data[:2] == b'PK'           # a zip; errors come back as a small XML/JSON body
            hit.write_bytes(data if ok else b'')
            return data if ok else None
        return None

    def get(self, path: str, **params) -> dict:
        name = path.replace('.json', '') + '_' + '_'.join(f'{k}={v}' for k, v in sorted(params.items())) + '.json'
        hit = self.cache / name
        if hit.exists():
            return json.loads(hit.read_text())
        q = urllib.parse.urlencode({'crtfc_key': self.key, **params})
        for attempt in range(4):
            self._spend()
            try:
                req = urllib.request.Request(f'{API}/{path}?{q}', headers={'User-Agent': 'global-trade-dashboard/1.0'})
                with urllib.request.urlopen(req, timeout=40) as res:
                    data = json.loads(res.read())
            except Exception as exc:
                print(f'  retry {path}: {str(exc).replace(self.key, "<key>")}', file=sys.stderr)
                time.sleep(2 * (attempt + 1))
                continue
            if data.get('status') == '800':
                raise DartMaintenance(f'OpenDART 800 maintenance on {path}')
            if data.get('status') == '020':
                if attempt >= 1:
                    raise BudgetExhausted('OpenDART 020: daily request limit')
                time.sleep(5 * (attempt + 1))
                continue
            time.sleep(PAUSE)
            if data.get('status') in ('000', '013'):
                hit.write_text(json.dumps(data, ensure_ascii=False))
            return data
        raise RuntimeError(f'{path} {params} failed')


def report(dart: Dart, corp: str, year: int, bucket: str, fs_div: str) -> dict:
    resp = dart.get('fnlttSinglAcntAll.json', corp_code=corp, bsns_year=str(year), reprt_code=REPRT[bucket], fs_div=fs_div)
    return {'request': {'corp_code': corp, 'bsns_year': str(year), 'reprt_code': REPRT[bucket], 'fs_div': fs_div},
            'response': {'status': resp.get('status'), 'list': resp.get('list', [])}}


def pick_basis(dart: Dart, corp: str, today: dt.date) -> tuple[int, str]:
    """Latest fiscal year with an annual report, and the one CFS/OFS basis."""
    for year in (today.year - 1, today.year - 2):
        for fs in ('CFS', 'OFS'):
            if report(dart, corp, year, 'FY', fs)['response']['status'] == '000':
                return year, fs
    raise RuntimeError('no annual report in the last two years')


def num(v) -> float | None:
    s = str(v or '').replace(',', '').strip()
    try:
        return float(s)
    except ValueError:
        return None


BOND_IDS = ('ifrs-full_BondsIssued', 'dart_BondsIssued', 'dart_ShortTermBonds', 'dart_LongTermBonds',
            'ifrs-full_CurrentPortionOfBondsIssued', 'dart_CurrentPortionOfBonds',
            'ifrs-full_NoncurrentPortionOfNoncurrentBondsIssued', 'ifrs-full_CurrentPortionOfNoncurrentBondsIssued')
# Where a filer carries its bonds instead -- 연합자산관리 designates them at
# FVTPL (6.14조 FVTPL liabilities vs 3.5조 회사채 + 1.64조 CP + 0.25조 단기사채).
# SK하이닉스·이마트 fold bonds into 차입금 lines with no separate 사채 row.
DEBT_FALLBACK_IDS = ('ifrs-full_FinancialLiabilitiesAtFairValueThroughProfitOrLoss', 'ifrs-full_Borrowings',
                     'ifrs-full_OtherBorrowings', 'ifrs-full_ShorttermBorrowings', 'ifrs-full_LongtermBorrowings',
                     'ifrs-full_CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings',
                     'ifrs-full_NoncurrentPortionOfNoncurrentLoansReceived')


def bs_bonds(fy_rows: list) -> tuple[float | None, str]:
    """Balance-sheet comparator for the unit cross-check, and what it was."""
    def total(ids, by_name=False):
        acc, seen = 0.0, False
        for r in fy_rows:
            if r.get('sj_div') != 'BS':
                continue
            aid, nm = r.get('account_id', ''), (r.get('account_nm') or '').strip()
            if aid in ids or (by_name and re.fullmatch(r'(유동성)?사채', nm)):
                v = num(r.get('thstrm_amount'))
                if v:
                    acc += abs(v)
                    seen = True
        return acc if seen else None
    bonds = total(BOND_IDS, by_name=True)
    if bonds:
        return bonds, 'BS 사채'
    other = total(DEBT_FALLBACK_IDS)
    if other:
        return other, 'BS 차입성 부채 합계(사채 별도 계정 없음)'
    # Last resort (HD한국조선해양, 롯데건설 file borrowings under extension
    # tags): bonds cannot exceed total liabilities.
    liab = total(('ifrs-full_Liabilities',))
    return (liab, 'BS 부채총계(차입 계정 미표준)') if liab else (None, '')


def total_row(rows: list) -> dict | None:
    # Live responses label it "미상환잔액" (no space); the engine's default
    # selector and its fixtures use "미상환 잔액". Match either, then pass the
    # label actually seen as row_selector.
    hits = [r for r in rows if (r.get('remndr_exprtn1') or '').replace(' ', '') == '미상환잔액'
            and (r.get('remndr_exprtn2') or '').strip() == '합계']
    return hits[0] if len(hits) == 1 else None


def funding_packet(dart: Dart, corp: str, year: int, fy_rows: list, fs: str) -> tuple[dict | None, str]:
    raw = {k: dart.get(f'{ep}.json', corp_code=corp, bsns_year=str(year), reprt_code=REPRT['FY'])
           for k, ep in FUNDING_ENDPOINTS.items()}
    if all(r.get('status') != '000' for r in raw.values()):
        return None, 'no_instrument_disclosure'
    bond = total_row(raw['corporate_bond'].get('list', [])) if raw['corporate_bond'].get('status') == '000' else None
    bs, bs_basis = bs_bonds(fy_rows)
    scale = None
    if bond and bs:
        sm = num(bond.get('sm'))
        if sm:
            # Candidate units are 1000x apart, so a loose band picks exactly
            # one. Upper 3x, not 1x: the BS 사채 tag often holds only the
            # non-current part (현대건설 1.54조 outstanding vs 1.15조 tagged,
            # 삼성전자 143억 vs 71억), the current portion sitting in a
            # combined 유동성장기부채 line. Lower 0.001 for filers whose
            # comparator is a much wider total.
            fits = [s for s in (1, 1_000, 1_000_000) if 0.001 <= (sm * s) / bs <= 3]
            if fits:
                scale = max(fits)
    if scale is None:
        return None, 'unit_not_cross_checked:' + ('no_bs_debt' if not bs else 'no_bond_total' if not bond else 'out_of_band')
    packets = {}
    as_of, receipt = None, None
    for k, r in raw.items():
        if r.get('status') != '000' or not r.get('list'):
            continue
        tot = total_row(r['list'])
        if tot is None:
            continue
        row0 = tot
        as_of = as_of or row0.get('stlm_dt')
        receipt = receipt or row0.get('rcept_no')
        packets[k] = {
            'endpoint': FUNDING_ENDPOINTS[k], 'as_of': row0.get('stlm_dt'), 'receipt': row0.get('rcept_no'),
            'scope': 'issuer_only', 'currency': 'KRW', 'scale': scale,
            'scope_evidence': f'OpenDART {FUNDING_ENDPOINTS[k]} / {FUNDING_LABEL[k]} 미상환잔액 / 합계; '
                              f'단위는 회사채 합계({num(bond.get("sm")):,.0f})를 {bs_basis}({bs:,.0f})와 대조해 {scale:,}원으로 판정(자동)',
            'row_selector': {'remndr_exprtn1': tot.get('remndr_exprtn1'), 'remndr_exprtn2': '합계'},
            # "-" in a bucket of a table whose 합계 is a number is an empty
            # bucket; a "-" 합계 is left unconfirmed (engine -> unavailable).
            'dash_means_zero': num(tot.get('sm')) is not None,
            'response': {'status': r['status'], 'list': r['list']},
        }
    if not packets:
        return None, 'no_instrument_rows'
    return ({'schema_version': 'kfa-funding-disclosure/1', 'entity_id': corp, 'as_of': as_of,
             'fs_div': fs, 'currency': 'KRW', 'scale': 1, 'dart_instruments': packets},
            f'scale={scale}')


def yahoo_close(code: str, day: str, cache: Path) -> float | None:
    """Close on exactly `day` (KST trading date) for code.KS / code.KQ."""
    hit = cache / f'yahoo_{code}_{day}.json'
    if hit.exists():
        return json.loads(hit.read_text()).get('close')
    d = dt.date.fromisoformat(day)
    p1 = int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp()) - 86400
    close = None
    for suffix in ('.KS', '.KQ'):
        url = (f'https://query1.finance.yahoo.com/v8/finance/chart/{code}{suffix}'
               f'?period1={p1}&period2={p1 + 3 * 86400}&interval=1d')
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=30) as res:
                result = (json.loads(res.read()).get('chart') or {}).get('result') or []
        except Exception:
            continue
        if not result:
            continue
        stamps = result[0].get('timestamp') or []
        closes = ((result[0].get('indicators') or {}).get('quote') or [{}])[0].get('close') or []
        kst = dt.timezone(dt.timedelta(hours=9))
        for t, c in zip(stamps, closes):
            if c and dt.datetime.fromtimestamp(t, kst).date().isoformat() == day:
                close = float(c)
        if close:
            break
        time.sleep(0.3)
    hit.write_text(json.dumps({'close': close}))
    return close


COMMON_LABELS = {'보통주', '보통주식'}
NON_CLASS_LABELS = {'합계', '총계', '계', '비고'}


def _se(r) -> str:
    return (r.get('se') or '').replace(' ', '')


def share_rows(dart: Dart, corp: str, today: dt.date) -> tuple[list, str | None]:
    """Newest stockTotqySttus that actually carries a common-share row.

    Some Q3 filings come back with only 합계 "-" / 비고 (한화오션, 팬오션
    FY2026 Q3), so walk back until one has the table."""
    for year, code in ((today.year, '11014'), (today.year, '11012'), (today.year, '11013'), (today.year - 1, '11011')):
        r = dart.get('stockTotqySttus.json', corp_code=corp, bsns_year=str(year), reprt_code=code)
        rows = r.get('list') or []
        if r.get('status') == '000' and any(_se(x) in COMMON_LABELS and num(x.get('distb_stock_co')) for x in rows):
            return rows, rows[0].get('rcept_no')
    return [], None


def market_packet(dart: Dart, corp: str, stock: str, fy_receipt: str, today: dt.date) -> tuple[dict | None, str]:
    """Point-in-time market input in the engine's `market` contract.

    The share count and the price are taken on the *same* day -- the latest
    periodic report's settlement date -- so the engine's 120-day /
    corporate-action rule is met by construction rather than by asserting a
    check nobody ran. The quote is therefore up to one quarter old; its date
    travels with the card (market_date).
    """
    rows, receipt = share_rows(dart, corp, today)
    if not rows:
        return None, 'no_share_count_report'
    commons = [r for r in rows if _se(r) in COMMON_LABELS]
    if len(commons) != 1:
        return None, 'no_single_common_share_row'
    common = commons[0]
    # Every other share class (우선주, 종류주식 ...) with outstanding shares.
    others = [r for r in rows if _se(r) not in COMMON_LABELS | NON_CLASS_LABELS and num(r.get('distb_stock_co'))]
    as_of = common.get('stlm_dt')
    shares = num(common.get('distb_stock_co'))
    if not as_of or not shares:
        return None, 'common_share_count_missing'
    price = yahoo_close(stock, as_of, dart.cache)
    if not price:
        return None, f'no_close_on_{as_of}'
    src = f'https://dart.fss.or.kr/dsaf001/main.do?rcpNo={receipt}'
    cls = {'id': f'{stock}:common', 'price': price, 'price_date': as_of, 'price_source': 'Yahoo Finance chart API daily close',
           'shares_out': int(shares), 'shares_date': as_of, 'shares_source': src, 'currency': 'KRW',
           'share_basis': 'outstanding_excluding_treasury'}
    market = {'is_listed': True, 'entity_id': corp, 'currency': 'KRW', 'as_of': as_of,
              'fundamentals_available_date': f'{fy_receipt[:4]}-{fy_receipt[4:6]}-{fy_receipt[6:8]}',
              'coverage': 'all_ordinary_share_classes', 'classes': [cls]}
    note = f'as_of={as_of} common={int(shares)}@{price:,.0f}'
    if not others:
        # 주식의 총수 현황 shows no other class outstanding (absent, "-" or 0).
        market['preferred_equity'] = {'value': 0, 'as_of': as_of, 'currency': 'KRW', 'source': src,
                                      'basis': 'verified_no_preferred_outstanding'}
    elif len(others) > 1 or _se(others[0]) != '우선주':
        note += ' other_share_classes_unpriced'   # 종류주식 etc.: leave EV unavailable
    else:
        pref_shares = num(others[0].get('distb_stock_co'))
        pcode = stock[:-1] + '5'   # KRX convention for the first preferred line (005930 -> 005935)
        pprice = yahoo_close(pcode, as_of, dart.cache)
        if pprice:
            market['preferred_coverage'] = 'all_preferred_share_classes'
            market['preferred_classes'] = [{**cls, 'id': f'{pcode}:preferred', 'price': pprice, 'shares_out': int(pref_shares)}]
            note += f' preferred={int(pref_shares)}@{pprice:,.0f}'
        else:
            note += ' preferred_unpriced'
    return market, note


# --- Valuation denominators ----------------------------------------------------
# The market multiples are 시가총액 ÷ 분모. The engine snapshot keeps the
# denominators; tools/ops/fetch_kfa_market.py keeps the daily 시가총액; the
# calculator divides. Flows come as FY and as LTM (trailing four quarters from
# the newest later report: FY + 당기 누적 − 전기 동기 누적, all three from
# filings of the same basis); balances as of the newest report.
VB_FLOWS = {
    'net_income_parent': ['ifrs-full_ProfitLossAttributableToOwnersOfParent'],
    'net_income': ['ifrs-full_ProfitLoss'],
    'revenue': ['ifrs-full_Revenue'],
    'operating_income': ['dart_OperatingIncomeLoss'],
}
VB_BALANCES = {
    'parent_equity': ['ifrs-full_EquityAttributableToOwnersOfParent'],
    'equity': ['ifrs-full_Equity'],
}


def _vb_row(rows: list, ids: list, sjs: tuple) -> dict | None:
    for sj in sjs:
        for r in rows:
            if r.get('sj_div') == sj and r.get('account_id') in ids:
                return r
    return None


def valuation_bases(dart: Dart, corp: str, year: int, fs: str, fy_rows: list, cards: dict) -> dict:
    out = {'fy': {'period_end': f'{year}-12-31', 'receipt': fy_rows[0].get('rcept_no') if fy_rows else None}}
    for key, ids in VB_FLOWS.items():
        r = _vb_row(fy_rows, ids, ('IS', 'CIS'))
        out['fy'][key] = num(r.get('thstrm_amount')) if r else None
    for key, ids in VB_BALANCES.items():
        r = _vb_row(fy_rows, ids, ('BS',))
        out['fy'][key] = num(r.get('thstrm_amount')) if r else None
    # Engine cards that already are FY denominators (strict first, else reported basis).
    def card(*keys):
        for k in keys:
            v = (cards.get(k) or {}).get('value')
            if v is not None:
                return v, k
        return None, None
    for name, keys in {'ebitda': ('ebitda', 'ebitda_cf'), 'net_debt': ('net_debt', 'net_debt_reported'),
                       'fcf': ('fcf',), 'cfo': ('cfo',)}.items():
        v, k = card(*keys)
        out['fy'][name] = v
        out['fy'][name + '_card'] = k
    # LTM from the newest later report.
    for bucket, label in (('Q3', '09-30'), ('H1', '06-30'), ('Q1', '03-31')):
        r = report(dart, corp, year + 1, bucket, fs)
        rows = r['response']['list'] if r['response']['status'] == '000' else []
        if not rows:
            continue
        ltm = {'period_end': f'{year + 1}-{label}', 'report': bucket, 'receipt': rows[0].get('rcept_no')}
        for key, ids in VB_FLOWS.items():
            row = _vb_row(rows, ids, ('IS', 'CIS'))
            fy = out['fy'].get(key)
            cur = num(row.get('thstrm_add_amount') or row.get('thstrm_amount')) if row else None
            prior = num(row.get('frmtrm_add_amount') or row.get('frmtrm_q_amount')) if row else None
            ltm[key] = fy + cur - prior if None not in (fy, cur, prior) else None
        for key, ids in VB_BALANCES.items():
            row = _vb_row(rows, ids, ('BS',))
            ltm[key] = num(row.get('thstrm_amount')) if row else None
        if any(ltm.get(k) is not None for k in VB_FLOWS):
            out['ltm'] = ltm
            break
    return out


REPORT_NAME = re.compile(r'(사업보고서|반기보고서|분기보고서)\s*\((\d{4})\.(\d{2})\)')
REPORT_KIND = {('사업보고서', '12'): 'FY', ('반기보고서', '06'): 'H1', ('분기보고서', '03'): 'Q1', ('분기보고서', '09'): 'Q3'}
MONTH_END = {'03': '03-31', '06': '06-30', '09': '09-30', '12': '12-31'}


def periodic_reports(dart: Dart, corp: str, year: int) -> list[dict]:
    """The FY `year` 사업보고서 and every later 분기/반기보고서, newest first.
    `receipts` lists every filing of that report, newest first: a [기재정정]
    filing may carry only the corrected sections (KB금융 FY2025's 2026-06
    correction has no BIS table), so callers fall back to older receipts."""
    lst = dart.get('list.json', corp_code=corp, bgn_de=f'{year + 1}0101', pblntf_ty='A', page_count=100)
    best = {}
    for row in lst.get('list') or []:
        m = REPORT_NAME.search(row.get('report_nm') or '')
        if not m:
            continue
        kind = REPORT_KIND.get((m.group(1), m.group(3)))
        period_end = f'{m.group(2)}-{MONTH_END[m.group(3)]}'
        if not kind or (kind == 'FY' and int(m.group(2)) != year) or period_end < f'{year}-12-31':
            continue
        key = (kind, period_end)
        best.setdefault(key, {'kind': kind, 'period_end': period_end, 'receipts': []})['receipts'].append(row['rcept_no'])
    for r in best.values():
        r['receipts'].sort(reverse=True)
    return sorted(best.values(), key=lambda r: r['period_end'], reverse=True)


def report_body(dart: Dart, receipt: str, *, attachments: bool = False) -> str | None:
    """The filing's main document; with attachments=True also the attached
    documents (감사보고서·연결감사보고서), where some filers put the notes."""
    blob = dart.get_bytes('document.xml', rcept_no=receipt)
    if not blob:
        return None
    import io
    import zipfile
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        name = f'{receipt}.xml'
        if name not in z.namelist():
            return None
        doc = z.read(name).decode('utf-8', errors='ignore')
        if attachments:
            for other in sorted(n for n in z.namelist() if n != name and n.endswith('.xml')):
                doc += '\n' + z.read(other).decode('utf-8', errors='ignore')
        return doc


def subsidiaries_packet(dart: Dart, year: int, fy_rows: list, result: dict) -> tuple[dict | None, str]:
    """자회사별 실적 (dart_kfa/subsidiaries.py) from the FY 사업보고서 notes."""
    from dart_kfa.investor_metrics import _num, _pick  # noqa: E402
    from dart_kfa.entities import entities  # noqa: E402
    from dart_kfa.subsidiaries import group_from_report  # noqa: E402
    receipt = fy_rows[0].get('rcept_no') if fy_rows else None
    if not receipt:
        return None, 'no_fy_receipt'
    doc = report_body(dart, receipt, attachments=True)
    if not doc:
        return None, 'no_report_body'
    row, _ = _pick(fy_rows, 'IS', ['ifrs-full_Revenue'], ['매출액', '영업수익', '수익(매출액)'])
    # content-recognised 종속기업 + 관계기업 tables (dart_kfa/entities.py)
    found = entities(doc, period_end=f'{year}-12-31', receipt=receipt,
                     consolidated_revenue=_num(row.get('thstrm_amount')) if row else None)
    out = assoc = None
    if found:
        base = {k: v for k, v in found.items() if k != 'rows'}
        subs = [r for r in found['rows'] if r['kind'] == 'subsidiary']
        others = [r for r in found['rows'] if r['kind'] == 'associate']
        out = {**base, 'rows': subs} if subs else None
        assoc = {**base, 'rows': others} if others else None
    group = group_from_report(doc)
    if group:
        group['receipt'] = receipt
    note = f"{len(out['rows']) if out else 0}_subsidiaries,{len(assoc['rows']) if assoc else 0}_associates" if found \
        else 'table_not_found'
    return {'subsidiaries': out, 'associates': assoc, 'group': group}, note + (f",group={group['name']}" if group else '')


def _latest_periodic_list(dart: Dart, endpoint: str, corp: str, today: dt.date) -> list:
    """Newest periodic report that carries the table: Q3 → H1 → Q1 of this
    year, then last year's 사업보고서 (a 9월 분기보고서 has this year's AGM result)."""
    for year, code in ((today.year, '11014'), (today.year, '11012'), (today.year, '11013'),
                       (today.year - 1, '11011'), (today.year - 1, '11014')):
        r = dart.get(endpoint, corp_code=corp, bsns_year=str(year), reprt_code=code)
        # 분기보고서가 표를 '-' 로만 채워 내는 회사가 있다 (교보증권 2026 3분기 최대주주 현황):
        # 이름이 하나라도 있는 보고서까지 거슬러 올라간다
        rows = [x for x in (r.get('list') or []) if (x.get('nm') or '-').strip() not in ('-', '', '계', '합계')]
        if r.get('status') == '000' and rows:
            return r['list']
    return []


def governance_packet(dart: Dart, corp: str, today: dt.date, fy_rows: list, depth: int = 0,
                      total_assets: float | None = None, majorstock: dict | None = None,
                      fy_receipt: str | None = None) -> tuple[dict | None, str]:
    """지분·이사 (dart_kfa/ownership.py): 5% 대량보유자(보유목적·특별관계자·담보),
    최대주주·특수관계인 (최대주주가 법인이면 그 법인의 최대주주까지 2단계),
    등기이사 임기, 주총 후보 추천인, 시뮬레이터 블록."""
    from dart_kfa.investor_metrics import _num, _pick  # noqa: E402
    from dart_kfa.ownership import control_group, five_pct_table, governance, major_holders  # noqa: E402
    ms = majorstock if majorstock is not None else dart.get('majorstock.json', corp_code=corp)
    holders = major_holders(ms.get('list') or [])
    # A filed report never changes: reuse what the last snapshot parsed for the same 접수번호 and
    # download only new reports. Keeps the daily run near 6 calls a company instead of ~15-20.
    prev = {}
    try:
        prev = (json.loads((OUT_DIR / f'{corp}_v1.json').read_text(encoding='utf-8')).get('governance') or {})
    except (OSError, ValueError):
        pass
    from dart_kfa.ownership import PARSER_VERSION  # noqa: E402
    if prev.get('parser') != PARSER_VERSION:
        prev = {}                                     # parsed by an older reader: read the filings again
    known = {h['receipt']: {'purpose': h.get('purpose'), 'holders': h.get('related') or [], 'contracts': h.get('contracts') or []}
             for h in prev.get('major_holders') or [] if h.get('receipt') and ('related' in h) and (h.get('related') or h.get('purpose'))}
    docs = {}
    for h in holders[:8]:
        if h.get('receipt') in known:
            continue
        blob = report_body(dart, h['receipt'], attachments=True) if h.get('receipt') else None
        if blob:
            docs[h['receipt']] = blob
    hyslr = _latest_periodic_list(dart, 'hyslrSttus.json', corp, today)
    exctv = _latest_periodic_list(dart, 'exctvSttus.json', corp, today)
    rows, _ = share_rows(dart, corp, today)
    common = next((x for x in rows if _se(x) in COMMON_LABELS), {})
    issued, treasury = num(common.get('istc_totqy')), num(common.get('tesstk_co'))
    voting = issued - (treasury or 0) if issued else None
    lst = dart.get('list.json', corp_code=corp, bgn_de=(today - dt.timedelta(days=400)).strftime('%Y%m%d'),
                   end_de=today.strftime('%Y%m%d'), pblntf_ty='E', page_count=100)
    agms = [x for x in lst.get('list') or [] if '소집공고' in (x.get('report_nm') or '')]
    agm = max(agms, key=lambda x: x['rcept_no']) if agms else None
    same_agm = bool(agm) and (prev.get('agm') or {}).get('receipt') == agm['rcept_no'] and prev.get('nominations')
    agm_doc = report_body(dart, agm['rcept_no'], attachments=True) if agm and not same_agm else None
    assets_row, _ = _pick(fy_rows, 'BS', ['ifrs-full_Assets'], ['자산총계'])
    parents = []
    ctrl = control_group(hyslr)
    if ctrl and depth == 0:
        # 최대주주가 법인(상장사)이면 그 회사의 최대주주로 한 단계 올라간다 (대한항공 → 한진칼 → 조원태)
        by_name = corp_index_by_name(dart)
        key = re.sub(r'\s|㈜|\(주\)|주식회사', '', ctrl['largest'])
        parent = by_name.get(key)
        if parent and parent != corp:
            up = control_group(_latest_periodic_list(dart, 'hyslrSttus.json', parent, today))
            if up:
                parents.append({'corp_code': parent, 'name': ctrl['largest'], 'largest': up['largest'],
                                'total': up['total'], 'members': up['members'][:10]})
    out = governance(majorstock=ms.get('list') or [], bulk_docs=docs, hyslr=hyslr, exctv=exctv, agm_doc=agm_doc,
                     agm={'receipt': agm['rcept_no'], 'title': agm['report_nm'].strip(), 'date': agm['rcept_dt']} if agm else None,
                     voting_shares=voting, treasury=treasury,
                     total_assets=_num(assets_row.get('thstrm_amount')) if assets_row else total_assets,
                     parents=parents, today=today, known_reports=known,
                     known_nominations=prev.get('nominations') if same_agm else None)
    # 사업보고서 '5% 이상 주주' 표: 비상장사의 재무적투자자·전략적 주주는 여기에만 나온다.
    # 같은 사업보고서면 지난 스냅샷 값을 다시 쓴다 (문서 한 건이 수 MB).
    five = prev.get('five_pct') if fy_receipt and (prev.get('five_pct') or {}).get('receipt') == fy_receipt else None
    if five is None and fy_receipt:
        body = report_body(dart, fy_receipt)
        five = {'receipt': fy_receipt, **(five_pct_table(body) or {'holders': []})} if body else None
    if five:
        out['five_pct'] = five
    return out, f"holders={len(out['major_holders'])},directors={len(out['directors'])},nominees={len(out['nominations'])}" + (
        f",parent={parents[0]['name']}" if parents else '')


def governance_refresh(dart: Dart, corp: str, old: dict, today: dt.date) -> bool:
    """A snapshot skipped as fresh (no new 정기보고서) still gets new 5% reports: one majorstock
    call, and only when the set of current reports changed is 지분·이사 rebuilt (~6 calls, the
    unchanged report bodies come from the old snapshot). Without this a 경영권 분쟁 company's
    지분 tab would wait up to a quarter for its next 분기보고서."""
    from dart_kfa.ownership import PARSER_VERSION, major_holders  # noqa: E402
    g = old.get('governance')
    if not g:
        return False
    ms = dart.get('majorstock.json', corp_code=corp)
    now = sorted(h['receipt'] or '' for h in major_holders(ms.get('list') or []))
    if now == sorted(h.get('receipt') or '' for h in g.get('major_holders') or []) and g.get('parser') == PARSER_VERSION:
        return False
    new, note = governance_packet(dart, corp, today, [], total_assets=g.get('total_assets'), majorstock=ms,
                                  fy_receipt=(old.get('receipts') or {}).get('FY'))
    old['governance'], old['governance_input'] = new, note + ',refresh=majorstock'
    return True


_NAME_INDEX: dict | None = None


def corp_index_by_name(dart: Dart) -> dict:
    """Listed companies by bare name (corpCode.xml), for the 최대주주 → 그 회사 step."""
    global _NAME_INDEX
    if _NAME_INDEX is None:
        import io
        import xml.etree.ElementTree as ET
        import zipfile
        blob = dart.get_bytes('corpCode.xml')
        idx = {}
        if blob:
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                root = ET.fromstring(z.read(z.namelist()[0]))
            for e in root.iter('list'):
                if (e.findtext('stock_code') or '').strip():
                    idx[re.sub(r'\s|㈜|\(주\)|주식회사', '', e.findtext('corp_name') or '')] = e.findtext('corp_code')
        _NAME_INDEX = idx
    return _NAME_INDEX


def regulatory_series(dart: Dart, corp: str, year: int, company: dict, fs: str):
    """K-ICS / Basel / NCR / 조정자기자본비율 from the report bodies."""
    from dart_kfa.entity_policy import classify_entity  # noqa: E402
    from dart_kfa.regulatory_capital import regulatory_from_reports, regulatory_kind  # noqa: E402
    name = company.get('corp_name') or ''
    policy = classify_entity({'corp_code': corp, 'induty_code': company.get('induty_code'), 'corp_name': name})
    kind, subtype = regulatory_kind(policy.get('entity_class'), name)
    if not kind:
        return None, 'not_regulated_capital_filer'
    from dart_kfa.regulatory_capital import extract  # noqa: E402
    reports = []
    for r in periodic_reports(dart, corp, year):
        for receipt in r['receipts']:
            doc = report_body(dart, receipt)
            if doc and extract(doc, kind, period_end=r['period_end'], receipt=receipt, subtype=subtype):
                reports.append({'kind': r['kind'], 'period_end': r['period_end'], 'receipt': receipt, 'doc': doc})
                break
    if not reports:
        return None, f'{kind}:no_report_body'
    res = regulatory_from_reports(reports, kind=kind, subtype=subtype)
    if not res:
        return None, f'{kind}:table_not_found'
    return res, f'{kind}:{len(res["series"])}_periods'


def liquidity_packet(dart: Dart, year: int, fs: str, fy_rows: list, filings: dict, result: dict,
                     bases: dict) -> tuple[dict | None, str]:
    """1년 내 만기 차입금(유형별), 만기 구간표, 넓힌 CCC·순차입금, PF 보증 만기
    (dart_kfa/liquidity.py). The newest quarter's balance sheet is shown next to the year end."""
    from dart_kfa.liquidity import ccc_wide, debt_matrix, flag_partial, maturity_ladders, net_debt_wide, refinancing, total_debt  # noqa: E402
    from dart_kfa.xbrl_notes import instance_from_zip, parse_instance  # noqa: E402
    if result.get('industry') == 'financial':
        return None, 'not_applicable:financial'
    ebitda = (bases.get('fy') or {}).get('ebitda')
    out = {'fy': refinancing(fy_rows, ebitda), 'net_debt_wide': net_debt_wide(fy_rows), 'ccc_wide': ccc_wide(fy_rows),
           'period_end': f'{year}-12-31'}
    if out['fy']:
        out['fy']['period_end'] = f'{year}-12-31'
    for bucket, label in (('Q3', '09-30'), ('H1', '06-30'), ('Q1', '03-31')):
        r = report(dart, dart_corp(fy_rows), year + 1, bucket, fs)
        rows = r['response']['list'] if r['response']['status'] == '000' else []
        latest = refinancing(rows, None) if rows else None
        if latest:
            out['latest'] = {**latest, 'period_end': f'{year + 1}-{label}', 'report': bucket}
            out['latest_rows'] = rows
            break
    receipt = fy_rows[0].get('rcept_no') if fy_rows else None
    blob = dart.get_bytes('fnlttXbrl.xml', rcept_no=receipt, reprt_code=REPRT['FY']) if receipt else None
    if blob:
        ctx, facts = parse_instance(instance_from_zip(blob))
        ladders = maturity_ladders(ctx, facts, fs_div=fs, instant=f'{year}-12-31')
        gross, parts = total_debt(fy_rows)
        lease = sum(p['value'] for p in parts if p['key'].startswith('lease')) or None
        out['ladders'] = flag_partial(ladders, borrowings_bs=(gross - (lease or 0)) if gross else None, lease_bs=lease) or None
    out['matrix'] = debt_matrix(fy_rows, out.get('ladders'))
    if out['matrix']:
        out['matrix']['period_end'] = f'{year}-12-31'
    if out.get('latest_rows'):
        m = debt_matrix(out.pop('latest_rows'))
        if m:
            out['matrix_latest'] = {**m, 'period_end': out['latest']['period_end']}
    out.pop('latest_rows', None)
    found = [k for k in ('fy', 'latest', 'net_debt_wide', 'ccc_wide', 'ladders', 'matrix') if out.get(k)]
    return (out if found else None), ','.join(found) or 'none'


def dart_corp(rows: list) -> str:
    return (rows[0].get('corp_code') if rows else None) or ''


def notes_packet(dart: Dart, year: int, fs: str, fy_rows: list) -> tuple[dict | None, str]:
    """연구개발비·자산화, 주식보상, 재고평가손실, 충당부채 종류별 (dart_kfa/note_items.py)."""
    from dart_kfa.note_items import note_items  # noqa: E402
    from dart_kfa.segments import labels_from_zip  # noqa: E402
    from dart_kfa.xbrl_notes import instance_from_zip  # noqa: E402
    receipt = fy_rows[0].get('rcept_no') if fy_rows else None
    blob = dart.get_bytes('fnlttXbrl.xml', rcept_no=receipt, reprt_code=REPRT['FY']) if receipt else None
    if not blob:
        return None, 'no_xbrl'
    revenue = next((num(r.get('thstrm_amount')) for sj in ('IS', 'CIS') for r in fy_rows
                    if r.get('sj_div') == sj and r.get('account_id') == 'ifrs-full_Revenue'), None)
    res = note_items(instance_from_zip(blob), fs_div=fs, fiscal_year_end=f'{year}-12-31',
                     labels=labels_from_zip(blob), revenue=revenue)
    res['receipt'] = receipt
    found = [k for k in ('rd_expensed', 'rd_capitalised', 'sbc', 'inventory_writedown') if (res.get(k) or {}).get('value') is not None]
    if res.get('provisions'):
        found.append('provisions')
    return (res if found else None), ','.join(found) or 'none'


def segments_packet(dart: Dart, year: int, fs: str, fy_rows: list, prior: list | None = None) -> tuple[dict | None, str]:
    """사업부문 / 제품 / 지역 breakdowns from the FY XBRL (dart_kfa/segments.py), plus a
    multi-year segment history from the two earlier FY reports' XBRL."""
    from dart_kfa.segments import labels_from_zip, segment_breakdowns, segment_history  # noqa: E402
    from dart_kfa.xbrl_notes import instance_from_zip  # noqa: E402
    receipt = fy_rows[0].get('rcept_no') if fy_rows else None
    blob = dart.get_bytes('fnlttXbrl.xml', rcept_no=receipt, reprt_code=REPRT['FY']) if receipt else None
    if not blob:
        return None, 'no_xbrl'
    face = next((num(r.get('thstrm_amount')) for sj in ('IS', 'CIS') for r in fy_rows
                 if r.get('sj_div') == sj and r.get('account_id') == 'ifrs-full_Revenue'), None)
    res = segment_breakdowns(instance_from_zip(blob), fs_div=fs, fiscal_year_end=f'{year}-12-31',
                             labels=labels_from_zip(blob), face_revenue=face)
    res['receipt'] = receipt
    earlier = []
    for p in prior or []:
        rows = p['filings']['FY']['response']['list']
        rc = rows[0].get('rcept_no') if rows else None
        b = dart.get_bytes('fnlttXbrl.xml', rcept_no=rc, reprt_code=REPRT['FY']) if rc else None
        if not b:
            continue
        fy_p = p['fiscal_year_end']
        face_p = next((num(r.get('thstrm_amount')) for sj in ('IS', 'CIS') for r in rows
                       if r.get('sj_div') == sj and r.get('account_id') == 'ifrs-full_Revenue'), None)
        try:
            earlier.append(segment_breakdowns(instance_from_zip(b), fs_div=fs, fiscal_year_end=fy_p,
                                              labels=labels_from_zip(b), face_revenue=face_p))
        except Exception as exc:  # noqa: BLE001 -- history is optional
            print(f'  segments FY{fy_p[:4]}: {exc}', file=sys.stderr)
    hist = segment_history(res, earlier)
    if hist:
        res['history'] = hist
    kinds = ','.join(f"{b['kind']}{'' if b['reconciles'] else '?'}" for b in res['breakdowns']) or 'none'
    return (res if res['breakdowns'] else None), kinds


def financial_packet(dart: Dart, corp: str, year: int, company: dict, fy_rows: list) -> tuple[dict | None, str]:
    """업권 지표 (dart_kfa/financial_kpis.py): face-statement ratios + reported
    asset-quality / margin tables from the newest periodic report."""
    from dart_kfa.entity_policy import classify_entity  # noqa: E402
    from dart_kfa.financial_kpis import financial_kpis, reported_ratios  # noqa: E402
    from dart_kfa.regulatory_capital import regulatory_kind  # noqa: E402
    name = company.get('corp_name') or ''
    policy = classify_entity({'corp_code': corp, 'induty_code': company.get('induty_code'), 'corp_name': name})
    kind, _ = regulatory_kind(policy.get('entity_class'), name)
    if not kind:
        return None, 'not_regulated_financial'
    doc = receipt = period_end = None
    for r in periodic_reports(dart, corp, year)[:3]:
        body = report_body(dart, r['receipts'][0])
        if body and reported_ratios(body, kind):
            doc, receipt, period_end = body, r['receipts'][0], r['period_end']
            break
    res = financial_kpis(fy_rows, kind=kind, doc=doc, receipt=receipt, period_end=period_end)
    res['fiscal_year'] = year
    return res, f"{kind}:reported={','.join(sorted(res['reported'])) or 'none'}"


def backlog_packet(dart: Dart, corp: str, year: int, bases: dict) -> tuple[dict | None, str]:
    """수주잔고 from the newest periodic report that has a parseable table."""
    from dart_kfa.order_backlog import backlog_from_report  # noqa: E402
    last = 'no_periodic_report'
    for r in periodic_reports(dart, corp, year)[:3]:
        doc = report_body(dart, r['receipts'][0])
        if not doc:
            continue
        got = backlog_from_report(doc, receipt=r['receipts'][0], period_end=r['period_end'])
        last = f"{r['kind']}:{got['status']}"
        if got['status'] == 'no_section':
            return None, last
        if got['status'] == 'parsed':
            got['report'] = r['kind']
            ltm = bases.get('ltm') or {}
            fy = bases.get('fy') or {}
            rev = ltm.get('revenue') if ltm.get('revenue') else fy.get('revenue')
            if rev and rev > 0:
                got['backlog_to_revenue'] = got['backlog'] / rev
                got['revenue_basis'] = f"LTM ~{ltm['period_end']}" if ltm.get('revenue') else f"FY{year}"
            if got.get('new_orders') is not None and got.get('delivered'):
                got['book_to_bill'] = got['new_orders'] / got['delivered']
            return got, f"{r['kind']}:{r['period_end']}"
    return None, last


def investor_packet(dart: Dart, corp: str, year: int, fs: str, fy_rows: list, prior: list,
                    result: dict, bases: dict, xbrl_packs: list) -> tuple[dict | None, str]:
    """Growth / ROIC / Z / F-score, shareholder returns, CB dilution and the EV
    bridge (dart_kfa/investor_metrics.py) from data this run already fetched
    plus three structured endpoints and the latest periodic report body."""
    from dart_kfa.investor_metrics import dilution_from_report, investor_metrics, lease_from_instance  # noqa: E402
    from dart_kfa.xbrl_notes import instance_from_zip, parse_instance  # noqa: E402
    fy_reports = {year: fy_rows}
    for p in prior:
        fy_reports[int(p['fiscal_year_end'][:4])] = p['filings']['FY']['response']['list']
    financial = result.get('industry') == 'financial'
    alot = dart.get('alotMatter.json', corp_code=corp, bsns_year=str(year), reprt_code=REPRT['FY'])
    tess = dart.get('tesstkAcqsDspsSttus.json', corp_code=corp, bsns_year=str(year), reprt_code=REPRT['FY'])
    shares = dart.get('stockTotqySttus.json', corp_code=corp, bsns_year=str(year), reprt_code=REPRT['FY'])
    issued = next((num(r.get('istc_totqy')) for r in shares.get('list') or [] if _se(r) in COMMON_LABELS), None)
    # Outstanding convertibles: newest periodic report whose body has the section.
    # Q1/Q3 reports may omit the capital section; walk back to H1 / FY.
    dilution, dil_note = None, 'no_periodic_report'
    for r in periodic_reports(dart, corp, year):
        for receipt in r['receipts'][:2]:
            doc = report_body(dart, receipt)
            if not doc:
                continue
            got = dilution_from_report(doc, receipt=receipt, period_end=r['period_end'])
            dil_note = f"{r['kind']}:{r['period_end']}:{got['status']}"
            if got['status'] != 'undetermined':
                dilution = got
                break
        if dilution:
            break
    cards = result.get('cards') or {}
    nd = cards.get('net_debt') or {}
    ndr = cards.get('net_debt_reported') or {}
    lease_in = nd.get('value') is not None or any(str(i.get('input', '')).startswith('lease_') for i in ndr.get('inputs') or [])
    xbrl_lease = xbrl_lease_basis = None
    if not lease_in and fy_rows:
        blob = dart.get_bytes('fnlttXbrl.xml', rcept_no=fy_rows[0].get('rcept_no'), reprt_code=REPRT['FY'])
        if blob:
            try:
                ctx, facts = parse_instance(instance_from_zip(blob))
                xbrl_lease, xbrl_lease_basis = lease_from_instance(ctx, facts, fs_div=fs, instant=f'{year}-12-31')
            except Exception as exc:  # noqa: BLE001 -- the bridge then shows the lease as unknown
                print(f'  xbrl lease {corp}: {type(exc).__name__}: {exc}', file=sys.stderr)
    fyb = bases.get('fy') or {}
    overrides = {}
    for pack in xbrl_packs:
        for row in (pack or {}).get('rows') or []:
            if row['key'] in ('receivables',) and row.get('period_start') is None:
                overrides.setdefault(int(row['period_end'][:4]), {})['receivables'] = row['amount'] * row.get('scale', 1)
            # D&A from the notes where the cash-flow statement is summarised
            # (고려아연, 삼성전자): feeds the mining kit's D&A ratios.
            if row['key'] in ('PPE_DEPRECIATION', 'INTANGIBLE_AMORTIZATION') and row.get('period_start'):
                y = overrides.setdefault(int(row['period_end'][:4]), {})
                y['cf_dep_amort_total'] = y.get('cf_dep_amort_total', 0) + row['amount'] * row.get('scale', 1)
    out = investor_metrics(
        fy_reports, fiscal_year=year, financial=financial,
        dividends_rows=alot.get('list') if alot.get('status') == '000' else None,
        treasury_rows=tess.get('list') if tess.get('status') == '000' else None,
        dilution=dilution, issued_common=issued, lease_in_net_debt=lease_in, xbrl_lease=xbrl_lease,
        xbrl_lease_basis=xbrl_lease_basis, ebitda=fyb.get('ebitda'), ebitda_card=fyb.get('ebitda_card'),
        balance_overrides=overrides, kit=result.get('industry'))
    out['inputs'] = {'fy_reports': sorted(fy_reports), 'dividends': alot.get('status'), 'treasury': tess.get('status'),
                     'dilution': dil_note, 'issued_common_source': 'stockTotqySttus FY istc_totqy' if issued else None}
    return out, f"years={out['years'][0] if out['years'] else '-'}..{year} dilution={dil_note}"


ISSUER_KITS = ENGINE / 'config' / 'kfa_issuer_kits.json'
TRADING_NAME = re.compile(r'인터내셔널|상사|코퍼레이션')


def issuer_kit(corp: str, company: dict) -> str | None:
    """Kit the KSIC code cannot tell: a 종합상사 is filed as 상품 중개업 (G461,
    the platform kit) or 종합 도매업. Reviewed overrides first, then the
    name rule. None leaves the engine's KSIC routing alone."""
    if ISSUER_KITS.exists():
        kit = (json.loads(ISSUER_KITS.read_text()).get('overrides') or {}).get(corp)
        if kit:
            return kit
    code = str(company.get('induty_code') or '')
    if code.startswith(('461', '467', '468')) and TRADING_NAME.search(company.get('corp_name') or ''):
        return 'trading_house'
    return None


def build_one(dart: Dart, corp: str, stock: str | None, today: dt.date) -> dict:
    company = dart.get('company.json', corp_code=corp)
    if company.get('status') != '000':
        raise RuntimeError(f'company.json {company.get("status")}')
    year, fs = pick_basis(dart, corp, today)
    filings = {b: report(dart, corp, year, b, fs) for b in ('FY', 'Q1', 'H1', 'Q3')}
    prior = []
    for y in (year - 1, year - 2):
        r = report(dart, corp, y, 'FY', fs)
        if r['response']['status'] == '000':
            prior.append({'fiscal_year_end': f'{y}-12-31', 'filings': {'FY': r}})
    fund, fund_note = funding_packet(dart, corp, year, filings['FY']['response']['list'], fs)
    payload = {
        'entity_id': corp, 'fiscal_year_end': f'{year}-12-31', 'fs_div': fs, 'currency': 'KRW',
        'corp': {'induty_code': company.get('induty_code'), 'corp_name': company.get('corp_name'),
                 'corp_cls': company.get('corp_cls'), 'stock_code': (company.get('stock_code') or '').strip() or None},
        'filings': filings, 'prior_reports': prior,
    }
    kit = issuer_kit(corp, company)
    if kit:
        payload['industry'] = kit
    if fund:
        payload['funding'] = fund
    fy_rows = filings['FY']['response']['list']
    if any(str(r.get('account_id', '')).startswith('ifrs-full_') for r in fy_rows):
        payload['corp']['accounting_basis'] = 'K-IFRS'   # statements tagged in the IFRS taxonomy
    stock = stock or payload['corp']['stock_code']
    market_note = 'unlisted'
    if stock:
        market, market_note = market_packet(dart, corp, stock, fy_rows[0].get('rcept_no') or '', today)
        if market:
            payload['market'] = market
    # Reviewed note bundles (D&A, P&L interest, ...) are the engine's only
    # source for strict EBITDA -- it deliberately does not lift D&A from the
    # cash-flow add-backs on its own. Pass every bundle that matches this
    # company, year and basis exactly.
    reviewed = [b for b in (json.loads(f.read_text()) for f in sorted((ENGINE / 'config' / 'pe_cr_reviewed').glob('*.json')))
                if b.get('source') == 'DART' and b.get('entity_id') == corp and b.get('fs_div') == fs
                and b.get('fiscal_year_end') == f'{year}-12-31']
    sys.path.insert(0, str(ENGINE))
    from build_pe_cr import build  # noqa: E402  (engine lives outside this package)
    from dart_kfa.xbrl_notes import instance_from_zip, merge_packs, note_bundle  # noqa: E402

    # Note facts (D&A, P&L interest, interest income) from each FY's original
    # XBRL. The current year's pack feeds strict EBITDA / ICR / EBIT; prior
    # years' packs feed the 3-year 이자보상배율 test in the CR screen.
    def xbrl_pack(fy: int, rows: list) -> dict | None:
        receipt = rows[0].get('rcept_no') if rows else None
        if not receipt:
            return None
        blob = dart.get_bytes('fnlttXbrl.xml', rcept_no=receipt, reprt_code=REPRT['FY'])
        if not blob:
            return None
        try:
            return note_bundle(instance_from_zip(blob), entity_id=corp, fs_div=fs,
                               fiscal_year_end=f'{fy}-12-31', receipt=receipt)
        except BudgetExhausted:
            raise
        except Exception as exc:
            print(f'  xbrl {corp} FY{fy}: {type(exc).__name__}: {exc}', file=sys.stderr)
            return None

    current_xbrl = xbrl_pack(year, filings['FY']['response']['list'])
    pack = merge_packs(reviewed[0] if reviewed else None, current_xbrl)
    if pack:
        payload['reviewed_disclosures'] = pack
    prior_packs = {}
    for p in prior:
        fy = int(p['fiscal_year_end'][:4])
        pp = xbrl_pack(fy, p['filings']['FY']['response']['list'])
        if pp:
            prior_packs[p['fiscal_year_end']] = pp
    if prior_packs:
        payload['screen_inputs'] = {'annual_reviewed_disclosures': prior_packs}
    result = build(payload, 'annual')
    regulatory, regulatory_note = regulatory_series(dart, corp, year, company, fs)
    bases = valuation_bases(dart, corp, year, fs, fy_rows, result.get('cards') or {})
    try:
        liquidity, liquidity_note = liquidity_packet(dart, year, fs, fy_rows, filings, result, bases)
    except BudgetExhausted:
        raise
    except Exception as exc:  # noqa: BLE001
        liquidity, liquidity_note = None, f'error:{type(exc).__name__}: {exc}'[:200]
    # Live EV's net debt: the name-matched figure when it finds more debt lines than
    # the engine's id-only reported basis (삼성전자 단기차입금 17.6조 has no standard id).
    wide = (liquidity or {}).get('net_debt_wide')
    fyb = bases.get('fy') or {}
    eng_gross = ((result.get('cards') or {}).get('gross_debt_reported') or {}).get('value')
    if wide and fyb.get('net_debt_card') != 'net_debt' and (eng_gross is None or wide['gross'] > eng_gross * 1.001):
        fyb['net_debt'], fyb['net_debt_card'] = wide['value'], 'net_debt_name_matched'
    fill = None
    if result.get('industry') != 'financial':
        from dart_kfa.card_fill import card_fill  # noqa: E402
        try:
            mc = ((result.get('cards') or {}).get('market_cap') or {}).get('value')
            fill = card_fill(result.get('cards') or {}, fy_rows, liquidity=liquidity, market_cap=mc,
                             ebitda=(bases.get('fy') or {}).get('ebitda')) or None
        except Exception as exc:  # noqa: BLE001
            print(f'  card_fill {corp}: {type(exc).__name__}: {exc}', file=sys.stderr)
    try:
        quarterly, quarterly_note = quarterly_packet(dart, corp, year, fs, filings, stock, today)
    except BudgetExhausted:
        raise
    except Exception as exc:  # noqa: BLE001
        quarterly, quarterly_note = None, f'error:{type(exc).__name__}: {exc}'[:200]
    try:
        notes, notes_note = notes_packet(dart, year, fs, fy_rows)
    except BudgetExhausted:
        raise
    except Exception as exc:  # noqa: BLE001
        notes, notes_note = None, f'error:{type(exc).__name__}: {exc}'[:200]
    try:
        segments, segments_note = segments_packet(dart, year, fs, fy_rows, prior)
    except BudgetExhausted:
        raise
    except Exception as exc:  # noqa: BLE001
        segments, segments_note = None, f'error:{type(exc).__name__}: {exc}'[:200]
    try:
        fin_kpis, fin_note = financial_packet(dart, corp, year, company, fy_rows)
    except BudgetExhausted:
        raise
    except Exception as exc:  # noqa: BLE001
        fin_kpis, fin_note = None, f'error:{type(exc).__name__}: {exc}'[:200]
    try:
        backlog, backlog_note = backlog_packet(dart, corp, year, bases)
    except BudgetExhausted:
        raise
    except Exception as exc:  # noqa: BLE001
        backlog, backlog_note = None, f'error:{type(exc).__name__}: {exc}'[:200]
    try:
        investor, investor_note = investor_packet(dart, corp, year, fs, fy_rows, prior, result, bases,
                                                   [current_xbrl, *prior_packs.values()])
    except BudgetExhausted:
        raise
    except Exception as exc:  # noqa: BLE001 -- the PE/CR snapshot still publishes
        investor, investor_note = None, f'error:{type(exc).__name__}: {exc}'[:200]
    try:
        subs, subs_note = subsidiaries_packet(dart, year, fy_rows, result)
    except BudgetExhausted:
        raise
    except Exception as exc:  # noqa: BLE001
        subs, subs_note = None, f'error:{type(exc).__name__}: {exc}'[:200]
    try:
        fy_list = ((filings.get('FY') or {}).get('response') or {}).get('list') or []
        gov, gov_note = governance_packet(dart, corp, today, fy_rows,
                                          fy_receipt=fy_list[0].get('rcept_no') if fy_list else None)
    except BudgetExhausted:
        raise
    except Exception as exc:  # noqa: BLE001
        gov, gov_note = None, f'error:{type(exc).__name__}: {exc}'[:200]
    receipts = {b: (r['response']['list'][0].get('rcept_no') if r['response']['list'] else None) for b, r in filings.items()}
    return {
        'schema': 'kfa_pecr_snapshot/1',
        'generated_at': today.isoformat(),
        'engine': 'New for anti/scripts/dart/build_pe_cr.py',
        'engine_commit': subprocess.run(['git', '-C', str(ROOT), 'rev-parse', '--short', 'HEAD'],
                                        capture_output=True, text=True).stdout.strip() or None,
        'corp_code': corp, 'stock_code': stock, 'entity': company.get('corp_name'),
        'induty_code': company.get('induty_code'), 'fiscal_year': year, 'fs_div': fs,
        'receipts': receipts, 'prior_years': [p['fiscal_year_end'][:4] for p in prior],
        'funding_input': fund_note,
        'market_input': market_note,
        'reviewed_disclosures': {'hand_reviewed': len(reviewed),
                                 'xbrl_note_keys': sorted(r['key'] for r in (current_xbrl or {}).get('rows', [])),
                                 'prior_years_with_xbrl_notes': sorted(prior_packs)},
        'pe_cr': result,
        'regulatory': regulatory,
        'valuation_bases': bases,
        'investor_metrics': investor,
        'segments': segments,
        'note_items': notes,
        'quarterly': quarterly,
        'liquidity': liquidity,
        'liquidity_input': liquidity_note,
        'quarterly_input': quarterly_note,
        'note_items_input': notes_note,
        'segments_input': segments_note,
        'card_fill': fill,
        'subsidiaries': (subs or {}).get('subsidiaries'),
        'associates': (subs or {}).get('associates'),
        'group': (subs or {}).get('group'),
        'subsidiaries_input': subs_note,
        'governance': gov,
        'governance_input': gov_note,
        'order_backlog': backlog,
        'order_backlog_input': backlog_note,
        'financial_kpis': fin_kpis,
        'financial_kpis_input': fin_note,
        'investor_input': investor_note,
        'regulatory_input': regulatory_note,
    }


# Bump when the snapshot's content changes, so every company is rebuilt once.
BUILDER_VERSION = '2026-12-10.1'  # 연도별 추이: 이자보상배율·현금전환주기·연구개발비 입력 추가
NAVER_RANK = 'https://m.stock.naver.com/api/stocks/marketValue/{market}?page={page}&pageSize=100'
EXTRA_TARGETS = ROOT / 'New for anti' / 'scripts' / 'dart' / 'config' / 'kfa_pecr_extra_targets.json'


def universe(spec: str) -> list[str]:
    """'KOSPI:200,KOSDAQ:150' -> the largest common stocks by 시가총액 (Naver ranking, no key)."""
    codes = []
    for part in filter(None, spec.split(',')):
        market, _, n = part.partition(':')
        want, page = int(n or 100), 1
        got = []
        while len(got) < want and page <= 40:
            req = urllib.request.Request(NAVER_RANK.format(market=market.upper(), page=page),
                                         headers={'User-Agent': 'Mozilla/5.0 (compatible; global-trade-dashboard/1.0)'})
            with urllib.request.urlopen(req, timeout=30) as res:
                rows = json.loads(res.read()).get('stocks') or []
            if not rows:
                break
            got += [r['itemCode'] for r in rows if r.get('stockEndType') == 'stock' and re.fullmatch(r'\d{5}0', r.get('itemCode') or '')]
            page += 1
            time.sleep(0.2)
        codes += got[:want]
    return codes


def corp_codes_by_stock(dart: Dart) -> dict:
    """KRX code -> DART corp_code from OpenDART corpCode.xml (one zip)."""
    import io
    import xml.etree.ElementTree as ET
    import zipfile
    blob = dart.get_bytes('corpCode.xml')
    if not blob:
        raise RuntimeError('corpCode.xml unavailable')
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        root = ET.fromstring(z.read(z.namelist()[0]))
    return {(e.findtext('stock_code') or '').strip(): e.findtext('corp_code')
            for e in root.iter('list') if (e.findtext('stock_code') or '').strip()}


def latest_periodic_receipt(dart: Dart, corp: str, today: dt.date) -> str | None:
    lst = dart.get('list.json', corp_code=corp, bgn_de=(today - dt.timedelta(days=430)).strftime('%Y%m%d'),
                   pblntf_ty='A', page_count=20)
    rows = [r for r in lst.get('list') or [] if REPORT_NAME.search(r.get('report_nm') or '')]
    return max((r['rcept_no'] for r in rows), default=None)


def compact_parts(inputs: list) -> list:
    """The card's inputs as the detail box shows them: what, how much, from which
    account / report / date. The full canonical provenance (~75 % of the file)
    is dropped; the receipts kept make the run reproducible."""
    parts = []
    for i in inputs or []:
        if not isinstance(i, dict):
            continue
        if i.get('input') == 'market_observation':
            parts.append({'input': 'market', 'market_cap': i.get('market_cap'),
                          'preferred_equity': i.get('preferred_equity'), 'as_of': i.get('as_of')})
            continue
        pv = i.get('provenance') or {}
        parts.append({k: v for k, v in {
            'input': i.get('input'), 'label': pv.get('source_account_name') or i.get('input'),
            'value': i.get('value'), 'period_end': i.get('period_end'), 'opening': i.get('opening') or None,
            'filing': pv.get('filing_id'), 'report': i.get('report_code'),
        }.items() if v is not None})
    return parts


def annual_body(dart: Dart, corp: str, today: dt.date) -> tuple[dict, str, str] | None:
    """사업보고서는 내는데 OpenDART 재무 API 에 없는 회사 (한국수력원자력·발전 5사): 본문의 (연결)재무제표 장.
    -> (보고서 정보, 원문 전체, 재무제표 장)"""
    from build_kfa_affiliates import audit_doc
    from dart_kfa.industry_kpi import sections
    lst = dart.get('list.json', corp_code=corp, bgn_de=(today - dt.timedelta(days=500)).strftime('%Y%m%d'),
                   end_de=today.strftime('%Y%m%d'), pblntf_detail_ty='A001', page_count=20)
    rows = [(x, m) for x in lst.get('list') or [] for m in [re.search(r'사업보고서\s*\((\d{4}\.\d{2})\)', x.get('report_nm') or '')] if m]
    if not rows:
        return None
    x, m = max(rows, key=lambda t: (t[1].group(1), t[0]['rcept_no']))
    doc = audit_doc(dart, x['rcept_no'])
    if not doc:
        return None
    for title, cons in ((r'^2\.연결재무제표$', True), (r'^4\.재무제표$', False)):
        part = next((doc[a:b] for a, b, t in sections(doc) if re.search(title, re.sub(r'\s', '', t))), '')
        if len(part) > 5000:  # '해당사항 없음' 한 줄짜리 장은 건너뛴다
            return ({'receipt': x['rcept_no'], 'report': f'사업보고서 ({m.group(1)})', 'consolidated': cons, 'fiscal': m.group(1)}, doc, part)
    return None


def annual_holders(dart: Dart, corp: str, year: int) -> list[dict]:
    """사업보고서 최대주주 현황 (hyslrSttus): 기말 지분율. '계' 줄은 뺀다."""
    out = {}
    for x in dart.get('hyslrSttus.json', corp_code=corp, bsns_year=str(year), reprt_code='11011').get('list') or []:
        name, rate = (x.get('nm') or '').strip(), str(x.get('trmend_posesn_stock_qota_rt') or '').replace(',', '')
        if name and not re.fullmatch(r'합?\s*계', name) and re.fullmatch(r'\d+(\.\d+)?', rate) and float(rate) > 0:
            shares = re.sub(r'\D', '', str(x.get('trmend_posesn_stock_co') or ''))
            out[name] = {'name': name, 'shares': float(shares) if shares else None, 'ratio': round(float(rate) / 100, 6), 'kind': 'holder'}
    return list(out.values())


def build_audit_only(dart: Dart, corp: str, today: dt.date) -> dict | None:
    """사업보고서·XBRL 이 없는 외감 비상장사 (하이호금속): 최신 감사보고서 본문의 재무제표.
    PE/CR 엔진 입력이 없으니 화면은 재무 요약만 그린다 (audit_only)."""
    from build_kfa_affiliates import audit_doc, compact, latest_audit  # 순환 import 를 피해 여기서
    from dart_kfa.audit_fs import audit_related, audit_shareholders, statements
    audit = latest_audit(dart, corp, today)
    annual = None if audit else annual_body(dart, corp, today)
    if annual:
        audit, doc, part = annual
        fs = statements(part)
    elif audit:
        doc = audit_doc(dart, audit['receipt'])
        fs = statements(doc) if doc else None
    else:
        return None
    if not fs or not fs['current'].get('assets'):
        return None
    info = dart.get('company.json', corp_code=corp)
    # 결산월은 보고서명('감사보고서 (2025.12)')이 정본 — 표지 날짜는 전기 날짜를 고르는 일이 있다
    import calendar
    y, m = (int(x) for x in audit['fiscal'].split('.'))
    end = f'{y}-{m:02d}-{calendar.monthrange(y, m)[1]:02d}'
    if (fs.get('period_end') or '')[:7] != end[:7]:
        fs['period_end'] = end
    return {'schema': 'kfa_pecr/1', 'audit_only': True, 'corp_code': corp, 'entity': info.get('corp_name') or corp,
            'stock_code': None, 'generated_at': today.isoformat(), 'fiscal_year': int(audit['fiscal'][:4]),
            'fs_div': 'CFS' if audit['consolidated'] else 'OFS', 'pe_cr': {'industry': None},
            'company': {k: info.get(k) for k in ('ceo_nm', 'induty_code', 'est_dt', 'adres', 'hm_url', 'acc_mt')},
            'audit': {**audit, 'gaap': fs.get('gaap'), 'period_end': fs.get('period_end')},
            'current': compact(fs['current']), 'prior': compact(fs['prior']),
            # 지분 구조: 감사보고서 주석의 주요 주주현황과 특수관계자(지배·종속·관계회사)
            'owners': {'receipt': audit['receipt'], 'shareholders': annual_holders(dart, corp, y) if annual
                       else audit_shareholders(doc, info.get('corp_name') or ''),
                       **audit_related(doc)},
            'industry_kpi': audit_industry_kpi(doc, info.get('induty_code'), fs['current'].get('revenue'), audit),
            'source': '사업보고서 본문의 재무제표 (OpenDART document.xml). OpenDART 재무 API 에 없는 회사라 XBRL 기반 지표는 없습니다.' if annual else
                      '최신 감사보고서 본문 재무제표 (OpenDART document.xml). 사업보고서를 내지 않는 회사라 XBRL·주석 기반 지표는 없습니다.'}


def audit_industry_kpi(doc: str, induty: str | None, revenue: float | None, audit: dict) -> dict | None:
    """감사보고서 주석에서 읽히는 산업 지표 (선대·용선 약정·저가법·공사손실 등). 사업의 내용 표는 없다."""
    from dart_kfa.industry_kpi import industry_kpis
    try:
        k = industry_kpis(doc, induty, revenue)
    except Exception:  # noqa: BLE001 -- 재무 요약은 지표 없이도 그린다
        return None
    if not [c for c in k.get('core', []) if c in k]:
        return None
    return {**k, 'schema': 'kfa_industry_kpi/1', 'receipt': audit.get('receipt'),
            'report': '사업보고서' if audit['report'].startswith('사업보고서') else f"{'연결' if audit.get('consolidated') else ''}감사보고서 ({audit.get('fiscal')})", 'induty': induty, 'revenue': revenue}


OPERATING_ASSETS = OUT_DIR / 'operating_assets_v1.json'
AUDIT_RECHECK_DAYS = 30  # 감사보고서는 한 해에 한 번 나온다


def power_targets() -> list[str]:
    """비상장 발전사·한전 계열 (build_kfa_operating_assets.py 가 공식 통계와 한전 공시에서 뽑은 목록, 설비용량 큰 순)."""
    try:
        return [t['corp_code'] for t in json.loads(OPERATING_ASSETS.read_text(encoding='utf-8')).get('targets') or []]
    except (OSError, ValueError):
        return []


def audit_fresh(old: dict, today: dt.date) -> bool:
    return bool(old.get('audit_only')) and (today - dt.date.fromisoformat(old['generated_at'])).days < AUDIT_RECHECK_DAYS


def slim(snap: dict) -> dict:
    for card in ((snap.get('pe_cr') or {}).get('cards') or {}).values():
        if isinstance(card, dict) and isinstance(card.get('inputs'), list):
            card['parts'] = compact_parts(card.pop('inputs'))
    return snap


def naver_monthly(code: str) -> dict:
    """{'YYYYMM': close} for ~4 years from Naver's chart feed (no key)."""
    from dart_kfa.quarterly import parse_fchart
    url = f'https://fchart.stock.naver.com/sise.nhn?symbol={code}&timeframe=month&count=48&requestType=0'
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (compatible; global-trade-dashboard/1.0)'})
    with urllib.request.urlopen(req, timeout=30) as res:
        return parse_fchart(res.read().decode('euc-kr', 'ignore'))


def quarterly_packet(dart: Dart, corp: str, year: int, fs: str, filings: dict, stock: str | None,
                     today: dt.date) -> tuple[dict | None, str]:
    """Quarter-end EV and its parts (dart_kfa/quarterly.py) from the reports this
    run already fetched, plus monthly closes for the market cap."""
    from dart_kfa.quarterly import dart_points, series  # noqa: E402
    rows = lambda r: r['response']['list'] if r['response']['status'] == '000' else []  # noqa: E731
    quarters = {b: rows(filings[b]) for b in ('Q1', 'H1', 'Q3')}
    nxt = {b: rows(report(dart, corp, year + 1, b, fs)) for b in ('Q1', 'H1', 'Q3')}
    points = dart_points(year, rows(filings['FY']), None, quarters, nxt)
    closes = pref_closes = shares = pref_shares = None
    if stock:
        srows, _ = share_rows(dart, corp, today)
        for r in srows:
            se = _se(r)
            if se in COMMON_LABELS:
                shares = num(r.get('istc_totqy'))
            elif se in ('우선주', '우선주식'):
                pref_shares = num(r.get('istc_totqy'))
        try:
            closes = naver_monthly(stock)
            if pref_shares:
                pref_closes = naver_monthly(stock[:-1] + '5')
        except Exception as exc:  # noqa: BLE001 -- the balances still publish
            print(f'  monthly prices {stock}: {exc}', file=sys.stderr)
    res = series(points, closes=closes, shares=shares, pref_closes=pref_closes, pref_shares=pref_shares)
    res['shares'] = {'common': shares, 'preferred': pref_shares}
    # 5-year quarter grid: FY-3 .. FY+1 reports (each quarterly report also
    # carries the prior year's same quarter, which covers FY-4).
    from dart_kfa.quarterly import quarter_grid  # noqa: E402
    reports = {year: {'FY': rows(filings['FY']), **quarters}, year + 1: dict(nxt)}
    for y in (year - 1, year - 2, year - 3):
        reports[y] = {b: rows(report(dart, corp, y, b, fs)) for b in ('FY', 'Q1', 'H1', 'Q3')}
    res['grid'] = quarter_grid(reports)
    return (res if res['points'] else None), f"{len(res['points'])}_quarters"


NO_GROUP = re.compile(r'^[-–—\s]*$|명칭\s*없음|해당\s*(사항)?\s*없음|\d{6}-\d{7}')


def merge_groups(snaps: list[dict], keep_jurir: bool = False) -> dict:
    """Filers name one 기업집단 in their own way ('LG', '엘지', 'LG계열', 'LG 계열').
    Two names are the same group when their 계열회사 lists share most
    법인등록번호 (Jaccard >= 0.6) -- derived from the filings, no alias table.
    The name most filers use becomes the group's name; the rest are aliases."""
    groups: list[dict] = []
    for snap in snaps:
        g = snap['group']
        jur = {m['jurir_no'] for m in g.get('members') or [] if m.get('jurir_no')}
        hit = None
        for grp in groups:
            if jur and grp['jur'] and len(jur & grp['jur']) / len(jur | grp['jur']) >= 0.6 or g['name'] in grp['names']:
                hit = grp
                break
        if hit is None:
            hit = {'jur': set(), 'names': {}, 'filers': [], 'best': None}
            groups.append(hit)
        hit['jur'] |= jur
        hit['names'][g['name']] = hit['names'].get(g['name'], 0) + 1
        hit['filers'].append({'corp_code': snap.get('corp_code'), 'stock_code': snap.get('stock_code'),
                              'entity': snap.get('entity')})
        # the fullest, then newest, member list wins
        rank = (len(g.get('members') or []), g.get('receipt') or '')
        if hit['best'] is None or rank > hit['best'][0]:
            hit['best'] = (rank, g)
    out = {}
    for grp in groups:
        # 'LG계열' / 'LG 계열' / 'LG' all say LG: count names with the generic
        # words (계열, 그룹, 기업집단, ㈜, 舊… notes) taken off, show the commonest
        bare, shown = {}, {}
        for n, c in grp['names'].items():
            k = re.sub(r'\s|㈜|\(주\)|주식회사|계열$|그룹$|기업집단$|\(.*?\)', '', n) or n
            bare[k] = bare.get(k, 0) + c
            tidy = re.sub(r'\s*(계열|그룹|기업집단)$', '', re.sub(r'㈜|\(주\)|주식회사|\(.*?\)', '', n)).strip() or n
            if k not in shown or len(tidy) < len(shown[k]):
                shown[k] = tidy
        name = shown[max(bare, key=lambda n: (bare[n], -len(n)))]
        g = grp['best'][1]
        out[name] = {'name': name, 'aliases': sorted(n for n in {*grp['names'], *shown.values()} if n != name), 'filers': grp['filers'],
                     'members': [{k: v for k, v in m.items() if keep_jurir or k != 'jurir_no'} for m in g.get('members') or []],
                     'listed': g.get('listed'), 'unlisted': g.get('unlisted'), 'as_of_receipt': g.get('receipt')}
    return out


def write_structure(today: dt.date) -> None:
    """kfa_pecr/structure_v1.json: 기업집단별 출자 관계도와 순환출자·지주회사 판정
    (dart_kfa/group_structure.py), from groups.json and the members' snapshots."""
    from dart_kfa.group_structure import structure  # noqa: E402
    groups = json.loads((OUT_DIR / 'groups.json').read_text()).get('groups') or {}
    cache: dict[str, dict | None] = {}

    def snap(corp: str):
        if corp not in cache:
            try:
                cache[corp] = json.loads((OUT_DIR / f'{corp}_v1.json').read_text())
            except (OSError, ValueError):
                cache[corp] = None
        return cache[corp]

    # 비상장 계열사의 자산은 감사보고서(affiliates.json)에서 — 관계도에 그릴 회사를 규모로 고른다
    try:
        aff = json.loads((OUT_DIR / 'affiliates.json').read_text()).get('groups') or {}
    except (OSError, ValueError):
        aff = {}
    out, by_corp = {}, {}
    for name, g in groups.items():
        snaps = {f['corp_code']: snap(f['corp_code']) for f in g.get('filers') or [] if snap(f['corp_code'])}
        if not snaps:
            continue
        sizes = {m['name']: (m.get('current') or {}).get('assets')
                 for gn in [name, *(g.get('aliases') or [])] for m in (aff.get(gn) or {}).get('members') or []
                 if m.get('status') == 'ok' and (m.get('current') or {}).get('assets')}
        out[name] = structure(g, snaps, sizes)
        for corp in snaps:
            by_corp[corp] = name
    (OUT_DIR / 'structure_v1.json').write_text(json.dumps(
        {'schema': 'kfa_structure/1', 'generated_at': today.isoformat(), 'count': len(out),
         'source': '계열회사별 사업보고서 최대주주 현황(보통주)과 종속·관계기업 지분율. 공시가 없는 연결은 그리지 않음',
         'by_corp': dict(sorted(by_corp.items())), 'groups': dict(sorted(out.items()))},
        ensure_ascii=False, separators=(',', ':')) + '\n')


def write_groups(today: dt.date) -> None:
    """kfa_pecr/groups.json: 기업집단 -> 계열회사, from the group each listed
    snapshot's 사업보고서 states. Search matches the group name and its
    aliases, so 'SPC' finds SPC그룹's 삼립 without any hand-made alias."""
    snaps = []
    for f in sorted(OUT_DIR.glob('*_v1.json')):
        if f.name == 'index_v1.json':
            continue
        try:
            snap = json.loads(f.read_text())
        except Exception:  # noqa: BLE001
            continue
        g = snap.get('group')
        if g and g.get('name') and not NO_GROUP.search(g['name']):
            snaps.append(snap)
    groups = merge_groups(snaps)
    path = OUT_DIR / 'groups.json'
    path.write_text(json.dumps({'schema': 'kfa_groups/2', 'generated_at': today.isoformat(), 'count': len(groups),
                                'source': '각 상장사 사업보고서 IX. 계열회사 등에 관한 사항 (기업집단의 명칭, 상세표-2 계열회사 현황). '
                                          '같은 집단을 회사마다 다르게 부른 이름은 계열회사 법인등록번호가 겹치면 하나로 묶음',
                                'groups': dict(sorted(groups.items()))}, ensure_ascii=False, separators=(',', ':')) + '\n')


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('corp_codes', nargs='*', help='default: the validation set in DEFAULT_TARGETS')
    ap.add_argument('--cache', type=Path, default=Path(os.environ.get('TMPDIR', '/tmp')) / 'kfa_pecr_cache')
    ap.add_argument('--universe', default='', help="add the largest listed companies, e.g. 'KOSPI:200,KOSDAQ:150'")
    ap.add_argument('--max-calls', type=int, default=None, help='stop cleanly after this many OpenDART requests')
    ap.add_argument('--skip-fresh', action='store_true',
                    help='skip a company whose snapshot already has its newest periodic report and this builder version')
    ap.add_argument('--workers', type=int, default=1, help='companies built in parallel (OpenDART latency bound)')
    ap.add_argument('--max-minutes', type=float, default=None,
                    help='start no new company after this many minutes, so a CI job always reaches its commit step')
    args = ap.parse_args()
    key = os.environ.get('DART_API_KEY', '').strip()
    if not key:
        print('DART_API_KEY is not set', file=sys.stderr)
        return 2
    dart, today = Dart(key, args.cache, args.max_calls), dt.date.today()
    targets = list(DEFAULT_TARGETS) if not args.corp_codes else [(c, None, c) for c in args.corp_codes]
    if not args.corp_codes and EXTRA_TARGETS.exists():
        targets += [(c, None, c) for c in json.loads(EXTRA_TARGETS.read_text()).get('corp_codes', [])]
    if not args.corp_codes:
        targets += [(c, None, c) for c in power_targets()]
    if args.universe:
        by_stock = corp_codes_by_stock(dart)
        for code in universe(args.universe):
            if by_stock.get(code):
                targets.append((by_stock[code], code, code))
    seen, ordered = set(), []
    for t in targets:
        if t[0] not in seen:
            seen.add(t[0])
            ordered.append(t)
    # Companies with no snapshot first, so a short budget widens coverage.
    ordered.sort(key=lambda t: (OUT_DIR / f'{t[0]}_v1.json').exists())
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    index, failed = {}, {}
    state = {'skipped': 0, 'stop': None}
    deadline = time.monotonic() + args.max_minutes * 60 if args.max_minutes else None
    import threading
    from concurrent.futures import ThreadPoolExecutor
    lock = threading.Lock()

    def work(target):
        corp, stock, label = target
        if state['stop'] or (deadline and time.monotonic() > deadline):
            state['stop'] = state['stop'] or f'--max-minutes {args.max_minutes} reached'
            return
        path = OUT_DIR / f'{corp}_v1.json'
        try:
            if args.skip_fresh and path.exists():
                old = json.loads(path.read_text())
                if audit_fresh(old, today):
                    with lock:
                        state['skipped'] += 1
                    return
                newest = latest_periodic_receipt(dart, corp, today)
                if old.get('builder_version') == BUILDER_VERSION and newest and newest == old.get('latest_periodic_receipt'):
                    if governance_refresh(dart, corp, old, today):
                        path.write_text(json.dumps(old, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n')
                        with lock:
                            state['gov_refreshed'] = state.get('gov_refreshed', 0) + 1
                    with lock:
                        state['skipped'] += 1
                    return
            snap = build_one(dart, corp, stock, today)
            snap['builder_version'] = BUILDER_VERSION
            snap['latest_periodic_receipt'] = latest_periodic_receipt(dart, corp, today)
            slim(snap)
        except BudgetExhausted as exc:
            state['stop'] = f'budget: {exc}'
            return
        except RuntimeError as exc:
            if 'no annual report' not in str(exc):
                with lock:
                    failed[corp] = f'RuntimeError: {str(exc).replace(key, "<key>")}'[:300]
                return
            try:
                snap = build_audit_only(dart, corp, today)
            except Exception as exc2:  # noqa: BLE001
                snap, exc = None, exc2
            if not snap:
                with lock:
                    failed[corp] = f'no annual or audit report: {str(exc).replace(key, "<key>")}'[:300]
                print(f'FAIL {label} {corp}: {failed[corp]}', file=sys.stderr, flush=True)
                return
            path.write_text(json.dumps(snap, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n')
            with lock:
                index[corp] = {'entity': snap['entity'], 'stock_code': None, 'fiscal_year': snap['fiscal_year'],
                               'fs_div': snap['fs_div'], 'industry': None, 'financial': False, 'audit_only': True}
            print(f'ok   {label} {corp} audit-only FY{snap["fiscal_year"]}', file=sys.stderr, flush=True)
            return
        except Exception as exc:  # one company must not stop the batch
            with lock:
                failed[corp] = f'{type(exc).__name__}: {str(exc).replace(key, "<key>")}'[:300]
            print(f'FAIL {label} {corp}: {failed[corp]}', file=sys.stderr, flush=True)
            return
        path.write_text(json.dumps(snap, ensure_ascii=False, allow_nan=False, separators=(',', ':')) + '\n')
        with lock:
            index[corp] = {'entity': snap['entity'], 'stock_code': stock or (snap.get('stock_code')), 'fiscal_year': snap['fiscal_year'],
                           'fs_div': snap['fs_div'], 'industry': snap['pe_cr'].get('industry'),
                           'financial': snap['pe_cr'].get('industry') == 'financial'}
        print(f'ok   {label} {corp} FY{snap["fiscal_year"]} {snap["fs_div"]} {snap["pe_cr"].get("industry")} '
              f'investor={snap["investor_input"]} segments={snap["segments_input"]} backlog={snap["order_backlog_input"]} '
              f'fin={snap["financial_kpis_input"]}', file=sys.stderr, flush=True)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        list(pool.map(work, ordered))
    if state['stop']:
        print(f'STOP {state["stop"]} after {dart.calls} calls', file=sys.stderr)
    skipped = state['skipped']
    idx_path = OUT_DIR / 'index_v1.json'
    prev = json.loads(idx_path.read_text())['index'] if idx_path.exists() else {}
    prev.update(index)
    idx_path.write_text(json.dumps({'schema': 'kfa_pecr_index/1', 'generated_at': today.isoformat(),
                                    'count': len(prev), 'index': dict(sorted(prev.items()))},
                                   ensure_ascii=False, indent=1) + '\n')
    write_groups(today)
    write_structure(today)
    print(f'{len(index)} written, {skipped} fresh ({state.get("gov_refreshed", 0)} with new 5% reports), '
          f'{len(failed)} failed, {dart.calls} OpenDART calls', file=sys.stderr)
    # A batch over hundreds of filers always has a few odd ones; fail the run only
    # when nothing could be built.
    return 0 if index or skipped or not failed else 1


if __name__ == '__main__':
    sys.exit(main())
