#!/usr/bin/env python3
"""Monthly watch for the 자원 모니터 sources -- report, never rebuild or publish.

Runs every check the Codex pipeline (New for anti/scripts/resource_monitor/)
already defines, but one at a time, so a single changed source does not hide
the others (fetch_gem.check_updates stops at the first one). Writes a Markdown
report and a JSON summary for .github/workflows/resource_monitor_watch.yml,
which turns them into one GitHub issue.

It needs no GEM workbooks: GEM is checked by its public release page only.
Rebuilding still needs those workbooks (download form), so a change here means
"a person should refresh", not "data was updated".

    python3 tools/ops/resource_monitor_watch.py --report out.md --json out.json
    python3 tools/ops/resource_monitor_watch.py --offline   # static checks only
"""
import argparse
import calendar
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RM = ROOT / 'New for anti' / 'scripts' / 'resource_monitor'
DATA = ROOT / 'New for anti' / 'public' / 'data' / 'resource_monitor'
sys.path.insert(0, str(RM))

GEM_KEYS = ('goget', 'gcmt', 'giomt', 'gist')


def short(exc):
    text = str(exc) or exc.__class__.__name__
    return text.splitlines()[0][:300]


def check_gem(sources, download):
    out = []
    for key in GEM_KEYS:
        src = sources[key]
        row = {'source': key, 'dataset': src.get('dataset', key), 'pinned': src['release']}
        try:
            page = download(src['url']).decode('utf-8', 'replace')
            m = re.search(r'<subtitle>([^<]+)</subtitle>', page, re.I)
            label = m[1].strip() if m else ''
            year, num = src['release'].split('-')
            month = f'{calendar.month_name[int(num)]} {year}'
            if not label:
                row.update(state='error', detail='release citation not found on the page')
            elif month in label and not ('(V1)' in src.get('citation', '') and '(V1)' not in label):
                row.update(state='ok', detail=label)
            else:
                row.update(state='changed', detail=label,
                           action=f"새 릴리스로 보임. 프로젝트 페이지({src['url']})의 다운로드 신청서로 받아 라이선스·시트·해시 검토 후 반영")
        except Exception as exc:  # network, HTML change
            row.update(state='error', detail=short(exc))
        out.append(row)
    return out


def check_public(sources, public_file, verify):
    out = []
    for key, src in sources.items():
        if 'public_file' not in src:
            continue
        row = {'source': key, 'dataset': src.get('dataset', key), 'pinned': src.get('release', '')}
        try:
            raw = public_file(src)
        except Exception as exc:
            row.update(state='error', detail=f'download failed: {short(exc)}')
            out.append(row)
            continue
        try:
            verify(key, raw)
            row.update(state='ok', detail=f'{len(raw):,} bytes, SHA256 match')
        except Exception as exc:
            row.update(state='changed', detail=short(exc),
                       action='고정 파일 내용이 바뀜. 개정 여부·라이선스 확인 후 sources.json 해시와 매핑 갱신')
        out.append(row)
    return out


def check_usgs(sources, public_file, check_catalog):
    row = {'source': 'usgs_catalog', 'dataset': 'USGS NMIC catalog', 'pinned': 'MCS 2026 / MYB 2024'}
    try:
        check_catalog(sources, public_file)
        row.update(state='ok', detail='no newer edition, file identities unchanged')
    except SystemExit as exc:
        row.update(state='changed', detail=short(exc),
                   action='USGS 새 판본(MCS/연감)이 나옴. 검토 후 sources.json·연도 매핑·테스트 갱신')
    except Exception as exc:
        msg = short(exc)
        state = 'changed' if re.search(r'replaced|license|disappeared|unknown', msg, re.I) else 'error'
        row.update(state=state, detail=msg)
    return [row]


def static_validate():
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / 'v.log'
        proc = subprocess.run([sys.executable, '-B', str(RM / 'validate.py'), '--draft', '--data', str(DATA)],
                              cwd=RM, capture_output=True, text=True)
        log.write_text(proc.stdout + proc.stderr)
        tail = (proc.stdout + proc.stderr).strip().splitlines()[-3:]
    return {'source': 'validate', 'dataset': 'published JSON (validate.py --draft)', 'pinned': '',
            'state': 'ok' if proc.returncode == 0 else 'error', 'detail': ' / '.join(tail)[:400]}


def review_counts():
    try:
        audit = json.loads((DATA / 'audit' / 'geo_check_report.json').read_text())
        manifest = json.loads((DATA / 'manifest.json').read_text())
    except Exception as exc:
        return {'error': short(exc)}
    reasons = {}
    for m in audit.get('mismatches', []):
        reasons[m.get('reason', '?')] = reasons.get(m.get('reason', '?'), 0) + 1
    return {
        'mismatches': len(audit.get('mismatches', [])),
        'missing_points': len(audit.get('missing_points', [])),
        'invalid_coordinates': len(audit.get('invalid_coordinates', [])),
        'by_reason': reasons,
        'review_required': bool(manifest.get('review_required')),
    }


ICON = {'ok': '✅', 'changed': '🔶', 'error': '❌'}
REASON_KO = {
    'offshore_other': '해상, 최근접국이 다름', 'inside_other': '다른 나라 국경 안',
    'outside_tolerance': '국경 허용 거리(15km) 밖', 'missing_feature': '지도에 나라 도형 없음',
}


def render(rows, review, run_url):
    changed = [r for r in rows if r['state'] == 'changed']
    errors = [r for r in rows if r['state'] == 'error']
    lines = ['## 자원 모니터 원본 점검', '']
    if not changed and not errors:
        lines.append('모든 원본이 고정된 판본·해시와 같고, 공개 JSON 검증을 통과했습니다. 할 일 없음.')
    else:
        if changed:
            lines.append(f'**갱신 검토 필요 {len(changed)}건** — 자동 반영하지 않았습니다. 아래 조치 후 재빌드·검증하고 PR로 올립니다.')
        if errors:
            lines.append(f'**확인 실패 {len(errors)}건** — 네트워크나 원본 페이지 구조 문제일 수 있습니다. 다음 실행에서도 반복되면 확인하세요.')
    lines += ['', '| | 원본 | 고정 판본 | 결과 |', '|---|---|---|---|']
    for r in rows:
        lines.append(f"| {ICON[r['state']]} | {r['dataset']} | {r['pinned']} | {r['detail'].replace('|', '/')} |")
    actions = [r for r in rows if r.get('action')]
    if actions:
        lines += ['', '### 조치']
        lines += [f"- **{r['dataset']}**: {r['action']}" for r in actions]
    lines += ['', '### 사람 검토 대기 (현재 공개본 기준)']
    if 'error' in review:
        lines.append(f"- 감사 파일을 읽지 못함: {review['error']}")
    else:
        lines.append(f"- 좌표 충돌 {review['mismatches']}건 · 좌표 없음 {review['missing_points']}건 · 좌표 형식 오류 {review['invalid_coordinates']}건")
        for k, n in sorted(review['by_reason'].items(), key=lambda x: -x[1]):
            lines.append(f"  - {REASON_KO.get(k, k)}: {n}건")
    lines += ['', 'GEM 원본 통합문서는 신청서로만 받을 수 있어 이 점검은 재빌드를 하지 않습니다.',
              '재빌드: `New for anti/scripts/resource_monitor/README.md`의 "반복 갱신" 절.']
    if run_url:
        lines += ['', f'실행 기록: {run_url}']
    return '\n'.join(lines) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report', type=Path, default=Path('resource_monitor_watch.md'))
    ap.add_argument('--json', type=Path, default=Path('resource_monitor_watch.json'))
    ap.add_argument('--offline', action='store_true', help='skip network checks')
    ap.add_argument('--run-url', default='')
    a = ap.parse_args()

    rows = []
    if not a.offline:
        from fetch_gem import SOURCES, download, public_file, verify
        from check_usgs import check_catalog
        rows += check_gem(SOURCES, download)
        rows += check_usgs(SOURCES, public_file, check_catalog)
        rows += check_public(SOURCES, public_file, verify)
    rows.append(static_validate())
    review = review_counts()
    status = 'error' if any(r['state'] == 'error' for r in rows) else (
        'attention' if any(r['state'] == 'changed' for r in rows) else 'ok')
    a.report.write_text(render(rows, review, a.run_url), encoding='utf-8')
    a.json.write_text(json.dumps({'status': status, 'checks': rows, 'review': review},
                                 ensure_ascii=False, indent=1), encoding='utf-8')
    print(status)
    for r in rows:
        print(f"{r['state']:8} {r['source']:16} {r['detail'][:120]}")


if __name__ == '__main__':
    main()
