#!/usr/bin/env python3
"""공식 통계로 보는 발전설비·항공기: kfa_pecr/operating_assets_v1.json.

회사가 공시에 적지 않는 숫자를 무료 공개 통계로 채운다. 키는 필요 없다 (DART 고유번호 대조에만 DART 키).

  power     전력거래소 EPSIS '발전기별' (selectEkpoBcr) 의 중앙급전 발전기: 회사명·발전기·MW·발전원.
            이 목록이 곧 '주요 발전사' 목록이다 — 발전사 이름을 코드에 적지 않는다.
            중앙급전 목록에 없는 비상장 발전사(업종 35)는 같은 표의 비중앙 발전기(scope=small)로,
            거기에도 없으면 감사보고서 본문의 '설비용량 N MW' 문장(scope=audit)으로 채운다.
  aircraft  국토교통부 항공포털 '항공기 보유현황': 항공사별 연말 보유 대수.
  targets   엔진 스냅샷을 만들 비상장사: 위 발전사 + 한국전력공사 사업보고서의 종속·관계기업
            (지분 50% 이상은 자산 2천억원, 20% 이상은 3천억원부터). build_kfa_pecr_snapshots.py 와
            build_kfa_supply.py 가 읽는다.

회사 연결: 회사명을 정규화해 DART 고유번호 목록과 맞추고, 비상장사는 company.json 업종코드가 35(전기·가스·증기)이거나
같은 이름이 하나뿐인 확인된 계열사일 때만 인정한다. '남부'·'한수원' 같은 EPSIS 줄임말은 한국전력공사의 종속기업 이름 가운데 글자가 순서대로 모두
들어 있는 가장 큰 회사로 푼다. 맞추지 못한 이름은 unmatched 에 남긴다.

    DART_API_KEY=... python3 tools/ops/build_kfa_operating_assets.py [--max-calls 120]
"""
from __future__ import annotations

import argparse
import datetime as dt
import http.cookiejar
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_kfa_affiliates import corp_index, keys, norm, spelled  # noqa: E402
from build_kfa_pecr_snapshots import OUT_DIR, Dart  # noqa: E402

OUT = OUT_DIR / 'operating_assets_v1.json'
UA = {'User-Agent': 'global-trade-dashboard/1.0'}
EPSIS = 'https://epsis.kpx.or.kr/epsisnew'
AIRPORTAL = 'https://airportal.go.kr/stats/industry'
KEPCO_STOCK = '015760'  # 전력 계열의 출발점: 이 회사 사업보고서의 종속·관계기업 표
SUB_MIN, ASSOC_MIN = 2e11, 3e11
NOT_COMPANY = re.compile(r'펀드|투자신탁|사모|전력거래소|[A-Za-z]{4}')


def epsis_session():
    """(opener, 조회 화면 HTML): 화면을 먼저 열어 세션을 받는다."""
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    req = urllib.request.Request(f'{EPSIS}/selectEkpoBcrGrid.do?menuId=020901', headers=UA)
    return opener, opener.open(req, timeout=60).read().decode('utf-8', 'ignore')


def epsis_query(opener, form: str, dispatch: str, source: str = '', member: str = '') -> list[dict]:
    q = urllib.parse.urlencode({'srchDate': '', 'selMemgubun': member, 'selTelgramform': form, 'selGensource': source, 'selGentype': '',
                                'selBusiType': '', 'selRegion': '', 'menuId': '020901'}).encode()
    req = urllib.request.Request(f'{EPSIS}/selectEkpoBcr.ajax', data=q, headers={**UA, 'X-Requested-With': 'XMLHttpRequest'})
    return parse_units(opener.open(req, timeout=120).read().decode('utf-8', 'ignore'), dispatch)


def epsis_units() -> list[dict]:
    """중앙급전 발전기 전부. 응답은 화면용 스크립트라 필요한 칸만 뽑는다 (전체 발전기는 160MB, 중앙급전만 0.3MB)."""
    return epsis_query(epsis_session()[0], '1', '중앙')


def epsis_small_units() -> list[dict]:
    """비중앙급전 발전기. 태양광은 전력거래소 정회원 것만 받는다 (나머지는 회사당 1MW 안팎인 160MB)."""
    opener, page = epsis_session()
    box = re.search(r'<select id="selGensource".*?</select>', page, re.S)
    sources = re.findall(r'value="(\d+)"[^>]*>([^<]*)', box.group(0)) if box else []
    if not sources:
        raise RuntimeError('EPSIS 발전원 목록을 찾지 못했다')
    return [u for code, name in sources for u in epsis_query(opener, '2', '비중앙', code, '1' if '태양' in name else '')]


def report_capacity(text: str) -> float | None:
    """감사보고서 본문의 '설비용량 800MW'. 서로 다른 값이 나오면 어느 것이 회사 전체인지 모르므로 쓰지 않는다."""
    found = {float(v.replace(',', '')) for v in re.findall(r'설비용량\s*([\d,]*\d(?:\.\d+)?)\s*(?:MW|㎿)(?!h)', text)}
    return found.pop() if len(found) == 1 else None


def parse_units(text: str, dispatch: str = '중앙') -> list[dict]:
    out = []
    for m in re.finditer(r'c1 = "([^"]*)";\s*c2 = "([^"]*)";(.*?)gridData\.push\(\{(.*?)\}\)', text, re.S):
        f = dict(re.findall(r'"(c\d+)":\s*"([^"]*)"', m.group(4)))
        try:
            mw = float((f.get('c4') or '').replace(',', ''))
        except ValueError:
            continue
        if f.get('c6') == dispatch:
            out.append({'company': m.group(1).strip(), 'plant': m.group(2).strip(), 'mw': mw,
                        'fuel': f.get('c7') or f.get('c8') or '기타', 'business': f.get('c9')})
    return out


def by_company(units: list[dict]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for u in units:
        c = out.setdefault(u['company'], {'name': u['company'], 'mw': 0.0, 'units': 0, 'by_fuel': {}, 'plants': {}, 'business': u['business']})
        c['mw'] += u['mw']
        c['units'] += 1
        c['by_fuel'][u['fuel']] = c['by_fuel'].get(u['fuel'], 0) + u['mw']
        c['plants'][u['plant']] = c['plants'].get(u['plant'], 0) + u['mw']
    for c in out.values():
        c['mw'] = round(c['mw'], 1)
        c['by_fuel'] = [{'name': k, 'mw': round(v, 1)} for k, v in sorted(c['by_fuel'].items(), key=lambda x: -x[1])]
        c['plants'] = [{'name': k, 'mw': round(v, 1)} for k, v in sorted(c['plants'].items(), key=lambda x: -x[1])][:12]
    return out


def airline_counts(this_year: int) -> dict[str, dict[str, int]]:
    """{항공사: {연도: 대수}}. 아직 집계하지 않은 해는 모든 항공사가 0 이라 뺀다."""
    body = json.dumps({'sYear': str(this_year - 5), 'eYear': str(this_year)}).encode()
    req = urllib.request.Request(f'{AIRPORTAL}/selectAirplaneCnt.do', data=body, headers={
        **UA, 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest'})
    rows = json.loads(urllib.request.urlopen(req, timeout=60).read()).get('content') or []
    years = [str(y) for y in range(this_year - 5, this_year + 1)]
    live = [i for i in range(len(years)) if any((r['cntList'] + [0] * 9)[i] for r in rows)]
    return {r['alName']: {years[i]: r['cntList'][i] for i in live if r['cntList'][i]} for r in rows}


def abbreviates(short: str, full: str) -> bool:
    """'한수원' ⊂ '한국수력원자력', '남부' ⊂ '한국남부발전' (글자 순서 유지)."""
    it = iter(full)
    return all(ch in it for ch in short)


def resolve(name: str, listed: dict[str, str], idx: dict[str, list[str]], family: list[tuple[str, float]],
            verified: set[str] = frozenset()) -> list[str]:
    """DART 고유번호 후보. listed 는 상장사(정규화 이름 → corp), idx 는 비상장, family 는 한전 종속기업(이름, 자산).
    verified 는 법인등록번호로 확인된 계열사·정기보고서 제출사: 이름이 같은 회사가 여럿이면 먼저 본다."""
    if len(norm(name)) <= 3:  # 법인명이 아니라 줄임말: '동서'는 ㈜동서가 아니라 한국동서발전
        full = [n for n, _ in sorted(family, key=lambda x: -x[1]) if abbreviates(norm(name), norm(n))]
        return [c for k in keys(full[0]) for c in idx.get(k, [])] if full else []
    stem = re.split(r'(?<=.)(?:\(주\)|㈜)\s+', name)[0]  # '에스케이이노베이션(주) 이엔에스' → 앞의 법인
    names = {k for n in (name, stem, re.sub(r'\([^주)]*\)\s*$', '', name)) for k in keys(n)}
    names |= {k[2:] for k in names if k.startswith('한국') and k[2:] in listed}
    hit = [listed[k] for k in names if k in listed] or [c for k in names for c in idx.get(k, [])]
    return sorted(dict.fromkeys(hit), key=lambda c: (c not in verified, c))


def fill_small(dart: Dart, power: dict, targets: dict, before: dict) -> None:
    """중앙급전 목록에 없는 비상장 발전사의 설비용량. 대상은 감사보고서 스냅샷이 있는 업종 35 회사와 수집 대상."""
    from build_kfa_affiliates import audit_doc
    want: dict[str, tuple[str, str | None]] = {c: (t['name'], None) for c, t in targets.items() if str(t.get('induty') or '').startswith('35')}
    index = json.loads((OUT_DIR / 'index_v1.json').read_text())['index']
    for corp, e in index.items():
        if e.get('audit_only') and (OUT_DIR / f'{corp}_v1.json').exists():
            snap = json.loads((OUT_DIR / f'{corp}_v1.json').read_text())
            if str((snap.get('company') or {}).get('induty_code') or '').startswith('35'):
                want[corp] = (e['entity'], (snap.get('audit') or {}).get('receipt'))
    want = {c: w for c, w in want.items() if c not in power}
    try:
        small = {k: c for name, c in by_company(epsis_small_units()).items() for k in keys(name)}
    except Exception as exc:  # noqa: BLE001 -- 보조 자료: 못 받으면 지난번 값을 둔다
        print(f'  비중앙 발전기 조회 실패, 이전 값 유지: {exc}', file=sys.stderr)
        power.update({c: before[c] for c in want if c in before})
        return
    for corp, (name, receipt) in want.items():
        hit = next((small[k] for k in keys(name) if k in small), None)
        if hit:
            power[corp] = {**hit, 'scope': 'small'}
        elif (before.get(corp) or {}).get('receipt') == receipt and receipt:
            power[corp] = before[corp]
        elif receipt:
            doc = audit_doc(dart, receipt)
            mw = report_capacity(re.sub(r'<[^>]+>', ' ', doc)) if doc else None
            if mw:
                power[corp] = {'name': name, 'mw': mw, 'units': 0, 'by_fuel': [], 'plants': [], 'scope': 'audit', 'receipt': receipt}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cache', type=Path, default=Path(os.environ.get('TMPDIR', '/tmp')) / 'kfa_pecr_cache')
    ap.add_argument('--max-calls', type=int, default=120)
    args = ap.parse_args()
    key = os.environ.get('DART_API_KEY', '').strip()
    if not key:
        print('DART_API_KEY is not set', file=sys.stderr)
        return 2
    return run(Dart(key, args.cache, args.max_calls), dt.date.today())


def run(dart: Dart, today: dt.date) -> int:
    old = json.loads(OUT.read_text()) if OUT.exists() else {}
    known = {t['corp_code']: t for t in old.get('targets') or []}
    idx = corp_index(dart)
    for k in list(idx):  # 'GS파워' 로 등록된 회사를 '지에스파워' 로도 찾는다
        if spelled(k) != k:
            idx[spelled(k)] = list(dict.fromkeys(idx.get(spelled(k), []) + idx[k]))
    aff = json.loads((OUT_DIR / 'affiliates.json').read_text()).get('groups') or {}
    verified = {m['corp_code'] for g in aff.values() for m in g.get('members') or [] if m.get('corp_code')}
    verified |= set(json.loads((OUT_DIR.parent / 'dart_unlisted_filers_v1.json').read_text()).get('index') or {})
    supply = json.loads((OUT_DIR / 'supply_v1.json').read_text())['companies']
    listed: dict[str, str] = {}
    supply = {c: x for c, x in supply.items() if x.get('stock')}  # 공급망 파일에는 비상장 발전사도 들어온다
    for corp, c in supply.items():
        for k in keys(c.get('name') or ''):
            listed.setdefault(k, corp)
    kepco = next((c for c, x in supply.items() if x.get('stock') == KEPCO_STOCK), None)
    snap = json.loads((OUT_DIR / f'{kepco}_v1.json').read_text())
    rows = [{**r, 'tier': t} for t in ('subsidiaries', 'associates') for r in (snap.get(t) or {}).get('rows') or []]
    family = [(r['name'], r.get('assets') or 0) for r in rows if r['tier'] == 'subsidiaries' and (r.get('ownership') or 0) >= 0.5]

    def info(corp):
        if corp in known:
            return known[corp]
        i = dart.get('company.json', corp_code=corp)
        return {'corp_code': corp, 'name': i.get('corp_name') or corp, 'induty': i.get('induty_code')}

    power, targets, unmatched = {}, {}, []
    companies = by_company(epsis_units())
    if len(companies) < 20:
        raise RuntimeError(f'EPSIS 발전사 {len(companies)}곳: 형식이 바뀐 듯하다')
    for name, c in sorted(companies.items(), key=lambda x: -x[1]['mw']):
        corp = None
        cands = resolve(name, listed, idx, family, verified)
        for cand in cands:
            if cand in supply:
                corp = cand
                break
            i = info(cand)
            if str(i.get('induty') or '').startswith('35') or (cands == [cand] and cand in verified):
                corp = cand
                targets[corp] = {**i, 'why': ['전력거래소 중앙급전 발전사']}
                break
        if corp:
            power[corp] = c
        else:
            unmatched.append({'name': name, 'mw': c['mw']})
    for r in rows:
        own, assets = r.get('ownership') or 0, r.get('assets') or 0
        if NOT_COMPANY.search(r['name']) or not (own >= 0.5 and assets >= SUB_MIN or own >= 0.2 and assets >= ASSOC_MIN):
            continue
        if any(k in listed for k in keys(r['name'])):
            continue
        cands = list(dict.fromkeys(c for k in keys(r['name']) for c in idx.get(k, [])))
        if len(cands) != 1:
            hit = [c for c in cands if c in targets]
            if not hit:
                continue
            cands = hit
        why = f"한국전력공사 {'종속' if r['tier'] == 'subsidiaries' else '관계'}기업 (지분 {own * 100:.1f}%)"
        t = targets.setdefault(cands[0], {**info(cands[0]), 'why': []})
        t['why'] = [w for w in t['why'] if '한국전력공사' not in w] + [why]

    fill_small(dart, power, targets, old.get('power') or {})

    counts = airline_counts(today.year)
    aircraft = {}
    for name, series in counts.items():
        corp = next((listed[k] for k in keys(name) if k in listed), None)
        if corp:
            aircraft[corp] = {'name': name, 'series': series}
    OUT.write_text(json.dumps({
        'schema': 'kfa_operating_assets/1', 'generated_at': today.isoformat(),
        'source': {'power': '전력거래소 전력통계정보시스템(EPSIS) 발전기별 — 중앙급전 발전기 (scope=small 은 비중앙, audit 은 감사보고서 본문)',
                   'power_url': f'{EPSIS}/selectEkpoBcrGrid.do?menuId=020901',
                   'aircraft': '국토교통부 항공포털 항공기 보유현황 (연말)', 'aircraft_url': f'{AIRPORTAL}/industryAirplane.do'},
        'power': power, 'power_unmatched': unmatched, 'aircraft': aircraft,
        'aircraft_other': {n: s for n, s in counts.items() if n not in {a['name'] for a in aircraft.values()}},
        'targets': sorted(targets.values(), key=lambda t: (-(power.get(t['corp_code']) or {}).get('mw', 0), t['corp_code'])),
    }, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(f'power {len(power)} matched / {len(unmatched)} unmatched, aircraft {len(aircraft)}, targets {len(targets)}, calls {dart.calls}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
