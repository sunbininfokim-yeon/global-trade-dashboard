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
import threading
import time
import urllib.parse
import urllib.request
import zipfile
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'New for anti' / 'scripts' / 'dart'))
sys.path.insert(0, str(ROOT / 'tools' / 'ops'))
from build_kfa_pecr_snapshots import API, Dart, BudgetExhausted, power_targets  # noqa: E402
from dart_kfa.supply_chain import PARSER, name_index, relations  # noqa: E402
from dart_kfa.industry_kpi import _norm_co, industry_kpis, kpi_version  # noqa: E402

OUT = ROOT / 'New for anti' / 'public' / 'data' / 'kfa_pecr' / 'supply_v1.json'
IND_DIR = OUT.parent / 'industry'  # 회사별 산업 핵심 지표 (수주잔고·가동률·재고·연구개발비)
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


def annual_filings(dart: Dart, today: dt.date, unlisted: set[str] = frozenset()) -> dict[str, dict]:
    """corp_code -> newest 사업보고서 {receipt, date, name, stock} (유가 Y · 코스닥 K; unlisted 는 기타법인 E 가운데 고른 회사)."""
    best: dict[str, dict] = {}
    end = today
    start_all = today - dt.timedelta(days=LOOKBACK_DAYS)
    while end > start_all:
        start = max(start_all, end - dt.timedelta(days=89))
        for cls in ('Y', 'K') + (('E',) if unlisted else ()):
            page = 1
            while True:
                r = dart.get('list.json', bgn_de=start.strftime('%Y%m%d'), end_de=end.strftime('%Y%m%d'),
                             pblntf_detail_ty='A001', corp_cls=cls, page_no=page, page_count=100)
                for x in r.get('list') or []:
                    if '사업보고서' not in (x.get('report_nm') or '') or (cls == 'E' and x['corp_code'] not in unlisted):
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


class DownloadFailed(RuntimeError):
    """네트워크 오류·점검 등 일시적 실패. '원문 없음'과 다르다: 기록을 건드리지 않고 다음 회차에 다시 읽는다."""


class Pacer:
    """모든 스레드가 함께 쓰는 호출 시작 간격. 동시에 기다리는 건수가 늘어도 호출 빈도는 그대로다."""

    def __init__(self, interval: float):
        self.interval, self._next, self._lock = interval, 0.0, threading.Lock()

    def wait(self):
        with self._lock:
            now = time.monotonic()
            at = max(now, self._next)
            self._next = at + self.interval
        time.sleep(max(0.0, at - now))


def main_doc(key: str, receipt: str, pacer: Pacer | None = None, spend=None) -> str | None:
    """본문 XML. DART 에 원문이 없으면 None, 일시적 실패는 DownloadFailed, 한도 초과는 BudgetExhausted."""
    q = urllib.parse.urlencode({'crtfc_key': key, 'rcept_no': receipt})
    why = ''
    for attempt in range(3):
        if pacer:
            pacer.wait()
        if spend:
            spend()  # 재시도도 하루 한도에 든다
        try:
            req = urllib.request.Request(f'{API}/document.xml?{q}', headers={'User-Agent': 'global-trade-dashboard/1.0'})
            with urllib.request.urlopen(req, timeout=120) as res:
                data = res.read()
        except Exception as exc:  # noqa: BLE001
            why = str(exc).replace(key, '<key>')
            print(f'  retry document {receipt}: {why}', file=sys.stderr)
            time.sleep(3 * (attempt + 1))
            continue
        if data[:2] != b'PK':
            m = re.search(rb'<status>\s*(\d{3})', data[:600])
            status = m.group(1).decode() if m else ''
            if status == '020':
                raise BudgetExhausted('OpenDART 020')
            if status in ('013', '014'):  # 조회된 데이터 없음 · 파일 없음
                return None
            raise DownloadFailed(f'{receipt}: OpenDART status {status or "unknown"}')
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            main = f'{receipt}.xml' if f'{receipt}.xml' in names else max(names, key=lambda n: z.getinfo(n).file_size)
            return z.read(main).decode('utf-8', errors='ignore')
    raise DownloadFailed(f'{receipt}: {why}')


def fetch_ahead(items: list, fetch, workers: int, keep_going):
    """items 를 차례로 (item, 결과 또는 예외) 로 낸다. 앞서 받아 두는 건 workers 건까지만 (원문이 건당 수~수십 MB)."""
    it = iter(items)
    with ThreadPoolExecutor(workers) as pool:
        queue: deque = deque()

        def fill():
            while len(queue) < workers and keep_going():
                x = next(it, None)
                if x is None:
                    return
                queue.append((x, pool.submit(fetch, x)))
        fill()
        while queue:
            x, fut = queue.popleft()
            try:
                res = fut.result()
            except Exception as exc:  # noqa: BLE001 -- 부른 쪽이 종류별로 처리한다
                res = exc
            fill()
            yield x, res


# KSIC 중분류(앞 두 자리) 이름 -- 통계청 표준산업분류 코드표 (산업별 묶음에 쓴다)
KSIC2 = {
    '01': '농업', '05': '석탄·원유·천연가스 광업', '06': '금속 광업', '07': '비금속광물 광업', '10': '식료품', '11': '음료',
    '13': '섬유제품', '14': '의복', '15': '가죽·신발', '16': '목재', '17': '펄프·종이', '18': '인쇄', '19': '코크스·석유정제',
    '20': '화학물질·화학제품', '21': '의약품', '22': '고무·플라스틱', '23': '비금속광물제품(시멘트·유리)', '24': '1차 금속(철강·비철)',
    '25': '금속가공제품', '26': '전자부품·컴퓨터·통신장비(반도체)', '27': '의료·정밀·광학기기', '28': '전기장비(배터리·전력기기)',
    '29': '기타 기계·장비', '30': '자동차·트레일러', '31': '기타 운송장비(조선·항공·방산)', '32': '가구', '33': '기타 제품',
    '35': '전기·가스·증기(발전)', '36': '수도', '38': '폐기물·재활용', '41': '종합 건설', '42': '전문직별 공사',
    '45': '자동차 판매', '46': '도매(상사)', '47': '소매(유통)', '49': '육상 운송', '50': '수상 운송(해운)', '51': '항공 운송',
    '52': '창고·운송 서비스(물류)', '55': '숙박', '56': '음식점', '58': '출판(소프트웨어)', '59': '영상·오디오(콘텐츠)',
    '60': '방송', '61': '통신', '62': '컴퓨터 프로그래밍·SI', '63': '정보 서비스(포털)', '64': '금융', '65': '보험',
    '66': '금융 보조', '68': '부동산', '70': '연구개발', '71': '전문 서비스', '72': '건축·엔지니어링', '73': '기타 전문 서비스',
    '74': '사업시설 관리', '75': '사업 지원', '85': '교육', '86': '보건', '90': '창작·예술', '91': '스포츠·오락',
}


def latest_periodic(dart: Dart, corp: str, today: dt.date) -> dict | None:
    """사업보고서 원문을 DART 가 주지 않을 때(014, 한화에어로스페이스·현대제철 등 50곳) 쓸 최신 정기보고서
    (분기·반기·사업). 사업의 내용·주석 서식이 같아 같은 엔진으로 읽힌다."""
    r = dart.get('list.json', corp_code=corp, bgn_de=(today - dt.timedelta(days=LOOKBACK_DAYS)).strftime('%Y%m%d'),
                 end_de=today.strftime('%Y%m%d'), pblntf_ty='A', page_count=100)
    reps = [x for x in r.get('list') or [] if re.search(r'사업보고서|반기보고서|분기보고서', x.get('report_nm') or '')]
    if not reps:
        return None
    x = max(reps, key=lambda x: x['rcept_no'])
    return {'receipt': x['rcept_no'], 'date': x['rcept_dt'], 'report': re.sub(r'\s+', ' ', x['report_nm']).strip()}


_NAMES: dict | None = None


def _listed_by_name() -> dict:
    """정규화한 회사명 → corp_code (공급망 기록에 오른 상장사). 중간지주의 자회사 줄을 그 회사 파일에 잇는다."""
    global _NAMES
    if _NAMES is None:
        try:
            comp = json.loads(OUT.read_text(encoding='utf-8')).get('companies', {})
        except (OSError, ValueError):
            comp = {}
        _NAMES = {}
        for c, x in comp.items():
            n = _norm_co(x.get('name') or '')
            if n:
                _NAMES.setdefault(n, c)
    return _NAMES


def _snap_revenue(corp: str) -> float | None:
    try:
        snap = json.loads((OUT.parent / f'{corp}_v1.json').read_text(encoding='utf-8'))
        return ((snap.get('valuation_bases') or {}).get('fy') or {}).get('revenue')
    except (OSError, ValueError):
        return None


def link_entities(k: dict, revenue: float | None) -> None:
    """회사별 수주잔고에 상장 자회사 corp_code·자기 매출·잔고 햇수를 붙이고, 본체는 연결 매출에서 상장 자회사 매출을 뺀 값으로."""
    ents = k.get('entities')
    if not ents:
        return
    names = _listed_by_name()
    subs_rev = 0.0
    for e in ents:
        if e.get('is_self'):
            continue
        c = names.get(_norm_co(e['name']))
        if not c:
            continue
        e['corp_code'] = c
        r = _snap_revenue(c)
        if r and r > 0:
            e['revenue'] = r
            e['backlog_years'] = round(e['value'] / r, 2)
            subs_rev += r
    me = next((e for e in ents if e.get('is_self')), None)
    if me and revenue and subs_rev and revenue - subs_rev > 0:
        me['revenue'] = revenue - subs_rev
        me['revenue_basis'] = '연결 매출 − 상장 자회사 매출 (회사 간 거래 미제거)'
        me['backlog_years'] = round(me['value'] / me['revenue'], 2)


def write_kpis(corp: str, filing: dict, doc: str, induty: str | None) -> None:
    """산업 핵심 지표를 회사별 파일로. 매출(수주잔고 ÷ 매출)은 엔진 스냅샷의 연결 매출을 쓴다."""
    revenue = None
    try:
        snap = json.loads((OUT.parent / f'{corp}_v1.json').read_text(encoding='utf-8'))
        revenue = ((snap.get('valuation_bases') or {}).get('fy') or {}).get('revenue')
        induty = induty or snap.get('induty_code')
    except (OSError, ValueError):
        pass
    k = industry_kpis(doc, induty, revenue)
    link_entities(k, revenue)
    if not any(x in k for x in ('backlog', 'utilization', 'inventory', 'rd', 'fleet', 'generation')):
        return
    IND_DIR.mkdir(exist_ok=True)
    (IND_DIR / f'{corp}_v1.json').write_text(json.dumps({
        'schema': 'kfa_industry_kpi/1', 'corp_code': corp, 'receipt': filing.get('receipt'), 'filed': filing.get('date'),
        'report': filing.get('report') or '사업보고서',
        'induty': induty, 'revenue': revenue, **k,
        'source': '사업보고서 II-3 원재료 및 생산설비(가동률) · II-4 매출 및 수주상황(수주잔고) · II-6 연구개발활동(연구개발비용) · '
                  'III-8 기타 재무에 관한 사항(재고자산 현황)',
    }, ensure_ascii=False, separators=(',', ':')) + '\n')


def induty_of(dart: Dart, corp: str, prev: dict) -> str | None:
    """업종코드: 지난 기록 → 엔진 스냅샷 → OpenDART company.json (한 번 읽으면 기록에 남는다)."""
    if prev.get('induty'):
        return prev['induty']
    try:
        snap = json.loads((OUT.parent / f'{corp}_v1.json').read_text(encoding='utf-8'))
        if snap.get('induty_code'):
            return str(snap['induty_code'])
    except (OSError, ValueError):
        pass
    try:
        return str(dart.get('company.json', corp_code=corp).get('induty_code') or '') or None
    except BudgetExhausted:
        raise
    except Exception:  # noqa: BLE001 -- 업종이 없으면 '기타'로 묶일 뿐
        return None


def industries(companies: dict) -> dict:
    """산업(KSIC 두 자리)별 공급망 구조: 그 산업 회사들이 공시한 고객사·공급사·해외 거래처를 많이 나온 순으로."""
    from collections import Counter
    out = {}
    for corp, c in companies.items():
        k = (c.get('induty') or '')[:2] or '??'
        g = out.setdefault(k, {'label': KSIC2.get(k, '기타·미분류' if k == '??' else f'KSIC {k}'), 'companies': 0, 'with_links': 0,
                               '_cust': Counter(), '_supp': Counter(), '_ext': Counter(), '_country': Counter()})
        g['companies'] += 1
        ext = c.get('external') or {}
        if c.get('customers') or c.get('suppliers') or ext.get('customers') or ext.get('suppliers'):
            g['with_links'] += 1
        g['_cust'].update(x['name'] for x in c.get('customers') or [])
        g['_supp'].update(x['name'] for x in c.get('suppliers') or [])
        for side in ('customers', 'suppliers'):
            for x in ext.get(side) or []:
                g['_ext'][(side, x['name'])] += 1
                if x.get('country'):
                    g['_country'][(side, x['country'])] += 1
    for g in out.values():
        g['top_customers'] = g.pop('_cust').most_common(12)
        g['top_suppliers'] = g.pop('_supp').most_common(12)
        g['external'] = [{'side': s, 'name': n, 'count': v} for (s, n), v in g.pop('_ext').most_common(15)]
        g['countries'] = [{'side': s, 'country': n, 'count': v} for (s, n), v in g.pop('_country').most_common(10)]
    return dict(sorted(out.items()))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache', type=Path, default=Path(os.environ.get('TMPDIR', '/tmp')) / 'kfa_pecr_cache')
    ap.add_argument('--max-minutes', type=float, default=None)
    ap.add_argument('--max-docs', type=int, default=300, help='documents per run (daily budget share)')
    ap.add_argument('--max-calls', type=int, default=None, help='every OpenDART call of this run, retries included')
    ap.add_argument('--pause', type=float, default=DOC_PAUSE, help='seconds between document requests, all workers together (at least 0.6)')
    ap.add_argument('--workers', type=int, default=1, help='documents waited for at once; does not raise the request rate')
    ap.add_argument('--only', default='', help='comma-separated corp_codes (test)')
    args = ap.parse_args()
    key = os.environ.get('DART_API_KEY', '').strip()
    if not key:
        print('DART_API_KEY is not set', file=sys.stderr)
        return 2
    today = dt.date.today()
    deadline = time.monotonic() + args.max_minutes * 60 if args.max_minutes else None
    dart = Dart(key, args.cache, args.max_calls)
    prev = json.loads(OUT.read_text()).get('companies', {}) if OUT.exists() else {}
    idx = name_index(corp_list(dart))
    filings = annual_filings(dart, today, set(power_targets()))
    only = {c.strip() for c in args.only.split(',') if c.strip()}
    # 큰 회사 먼저: 엔진 스냅샷이 있는 회사(시가총액 상위·기업집단 계열) → 나머지는 최근 공시 순
    big = {p.name.split('_')[0] for p in OUT.parent.glob('*_v1.json')}
    newest_first = sorted(filings.items(), key=lambda kv: kv[1]['date'], reverse=True)
    todo = [c for c, f in sorted(newest_first, key=lambda kv: kv[0] not in big)
            if (not only or c in only) and ((prev.get(c) or {}).get('receipt') != f['receipt']
                                               or (prev.get(c) or {}).get('parser') != PARSER
                                               or (prev.get(c) or {}).get('kpi') != kpi_version((prev.get(c) or {}).get('induty')))]
    print(f'{len(filings)} annual reports, {len(todo)} to read')
    companies = dict(prev)
    done = 0

    def save():
        OUT.write_text(json.dumps({
            'schema': 'kfa_supply/2', 'generated_at': today.isoformat(), 'count': len(companies),
            'source': '각 회사 사업보고서 II. 사업의 내용의 주요 매출처·매입처·화주·수입처 (문장과 표). DART 고유번호 목록과 맞는 회사는 연결하고, '
                      '목록에 없는 해외·비상장 거래처는 external 에 이름(과 공시에 적힌 나라)만 남긴다',
            'industries': industries(companies),
            'companies': dict(sorted(companies.items())),
        }, ensure_ascii=False, separators=(',', ':')) + '\n')

    pacer = Pacer(max(DOC_PAUSE, args.pause))
    failed = streak = 0
    stop = False

    def keep_going():
        return not stop and not (deadline and time.monotonic() > deadline)

    def fetch(corp):
        return main_doc(key, filings[corp]['receipt'], pacer, dart._spend)

    batch = todo[:args.max_docs] if args.max_docs else todo
    try:
        for corp, doc in fetch_ahead(batch, fetch, max(1, args.workers), keep_going):
            f = filings[corp]
            try:
                if isinstance(doc, Exception):
                    raise doc
                ind = induty_of(dart, corp, prev.get(corp) or {})
                if doc:
                    companies[corp] = {**f, **relations(doc, idx, corp), 'parser': PARSER, 'induty': ind, 'kpi': kpi_version(ind)}
                    write_kpis(corp, f, doc, ind)
                else:
                    alt = latest_periodic(dart, corp, today)
                    adoc = main_doc(key, alt['receipt'], pacer, dart._spend) if alt and alt['receipt'] != f['receipt'] else None
                    if adoc:
                        write_kpis(corp, {**f, **alt}, adoc, ind)
                    # 원문이 없다는 것도 확인한 결과다: 버전을 남겨 매일 다시 묻지 않는다
                    companies[corp] = {**f, 'customers': [], 'suppliers': [], 'status': 'no_document', 'parser': PARSER,
                                       'induty': ind, 'kpi': kpi_version(ind)}
            except BudgetExhausted:
                stop = True
                raise
            except RuntimeError as exc:  # DownloadFailed, 또는 company.json·list.json 이 거듭 실패
                failed, streak = failed + 1, streak + 1
                print(f'  skip {corp}: {exc}', file=sys.stderr)
                if streak >= 5:
                    stop = True  # DART 쪽 장애: 계속 두드리지 않는다
                    print('stopped: 5 companies failed in a row', file=sys.stderr)
                continue
            streak = 0
            done += 1
            if done % 50 == 0:
                save()
                print(f'  {done}/{len(todo)} ({dart.calls} calls)', flush=True)
    except BudgetExhausted as exc:
        print(f'stopped: {exc}', file=sys.stderr)
    save()
    links = sum(len(c.get('customers') or []) + len(c.get('suppliers') or []) for c in companies.values())
    print(f'read {done}, failed {failed}, left {len(todo) - done}, calls {dart.calls}, companies {len(companies)}, named links {links}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
