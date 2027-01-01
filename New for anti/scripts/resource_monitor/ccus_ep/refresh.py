"""Refresh ccus_ep.json from the published sources, only when something in them moved.

    python3 -B refresh.py <cache folder outside the repository> --summary body.md

Norwegian wells and permits, SaskPower's quarterly capture figure, field output and the news feeds come from one
build, so one run covers them. A file that differs only in download times or register dates is left as it is.
"""
import argparse
import datetime as dt
import json
import re
import subprocess
import tempfile
from pathlib import Path

import build as B

STATUS = {'inject': '주입 중', 'closed': '폐쇄', 'suitable': '저장 적합', 'review': '확인 필요', 'dry': '건공', 'drilling': '시추 중', 'permit': '시추 허가',
          'suspended': '임시 봉쇄', 'completed': '완결', 'sidetrack': '우회 시추', 'stored': '저장 실적', 'discovery': '발견', 'appraised': '평가정 확인', 'stopped': '중단'}
BLOG = 'https://www.saskpower.com/about-us/our-company/blog/{}/bd3-status-update-q{}-{}'


def is_page(code, page):
    """SaskPower answers 200 for a page it does not have and says so only in the title, which is then just "404"."""
    if code not in ('200', '404'):
        raise ValueError(('SaskPower page', code))
    return code == '200' and not re.search(r'<title[^>]*>\s*404\s*</title>', page, re.I)


def published(url):
    """False only for a page that does not exist. Anything else unexpected stops the run."""
    page, code = subprocess.run(['curl', '-sSL', '--max-time', '120', '--retry', '2', '--proto', '=https', '--proto-redir', '=https',
                                 '-w', '\n%{http_code}', url], check=True, capture_output=True).stdout.decode('utf8', 'replace').rsplit('\n', 1)
    return is_page(code, page)


def latest(doc, today, exists=published):
    """The newest quarter SaskPower has reported, starting after the one already held."""
    y, q = max((int(r['period'][:4]), int(r['period'][-1])) for r in doc['sources'] if r['id'].startswith('bd3-'))
    while True:
        a, b = (y, q + 1) if q < 4 else (y + 1, 1)
        end = dt.date(a + (b == 4), b * 3 % 12 + 1, 1)
        if today < end or not exists(BLOG.format(a + (b == 4), b, a)):
            return f'{y}Q{q}'
        y, q = a, b


def substance(doc):
    """What a reader could notice: everything but the order of rows, download receipts, register sync dates and the change log."""
    d = {k: v for k, v in doc.items() if k not in ('receipts', 'changes')}
    rows = lambda name: sorted(doc[name], key=lambda x: x['id'])
    return dict(d, sources=rows('sources'), areas=[{k: v for k, v in a.items() if k not in ('sync', 'updated')} for a in rows('areas')])


def summary(old, new):
    was, now = {a['id']: a for a in old['areas']}, {a['id']: a for a in new['areas']}
    have = {r['id'] for r in old['sources']}
    fresh = [r for r in new['sources'] if r['id'] not in have]
    label = lambda a: STATUS.get(a['status'], a['status'])
    part = lambda title, lines: ['', f'## {title}', '', *(lines or ['- 없음'])]
    L = ['노르웨이와 미국 연방 해역의 시추 기록, Boundary Dam 분기 포집량, 관련 발표를 원본에서 다시 받았습니다. 자동으로 만든 PR이며 사람이 확인하고 병합합니다.']
    L += part('새 시추공·허가', [f"- {a['name']} · {label(a)} · {a.get('operator') or '운영사 미상'}" for k, a in now.items() if k not in was])
    L += part('상태가 바뀐 시추공', [f"- {a['name']} · {label(was[k])} → {label(a)}" for k, a in now.items() if k in was and was[k]['status'] != a['status']])
    L += part('Boundary Dam 분기 실적', [f"- {r['period']} · {r['value']:,}톤 · {r['url']}" for r in fresh if r['id'].startswith('bd3-')])
    L += part('새 발표', [f"- {r['date']} · {r['agency']} · {r['title']}" for r in fresh if not r['id'].startswith('bd3-')])
    months = [f"- {s['name']} · {s['monthly'][-1][0]}까지" for k, s in new['sites'].items() if s.get('monthly') and s['monthly'][-1][0] != (old['sites'].get(k, {}).get('monthly') or [['']])[-1][0]]
    L += part('생산량이 새로 나온 유·가스전', months)
    other = []
    for what in ('areas', 'sources'):
        a, b = ({x['id']: x for x in substance(d)[what]} for d in (old, new))
        for k in b.keys() & a.keys():
            keys = sorted(n for n in a[k].keys() | b[k].keys() if a[k].get(n) != b[k].get(n) and n != 'status')
            other += [f"- {b[k].get('name') or b[k].get('title')} · {n}: {a[k].get(n)} → {b[k].get(n)}"[:300] for n in keys]
    a, b = substance(old), substance(new)
    other += [f'- {k} 항목' for k in sorted(a.keys() | b.keys()) if k not in ('areas', 'sources', 'sites') and a.get(k) != b.get(k)]
    for k in b['sites'].keys() | a['sites'].keys():
        x, y = a['sites'].get(k, {}), b['sites'].get(k, {})
        other += [f"- {y.get('name') or x.get('name')} · {n}" for n in sorted(x.keys() | y.keys()) if x.get(n) != y.get(n)]
    L += part('그 밖에 달라진 값', sorted(other)[:60] + ([f'- 외 {len(other) - 60}개'] if len(other) > 60 else []))
    bare = [r for r in fresh if not r.get('title_ko') and not r['id'].startswith('bd3-')]
    L += part('사람이 확인할 것', [f'- 새 발표 {len(bare)}건은 제목이 영어다. `reviewed_titles.json`에 한국어 제목을 넣어야 한다.'] if bare else [])
    return '\n'.join(L) + '\n'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('cache', type=Path)
    p.add_argument('--summary', type=Path, required=True)
    args = p.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    old = json.loads(B.OUT.read_text(encoding='utf8'))
    with tempfile.TemporaryDirectory(dir=args.cache) as tmp:
        new = B.build(Path(tmp), True, latest(old, dt.date.today()), old)
    if substance(json.loads(json.dumps(new))) == substance(old):
        args.summary.write_text('바뀐 것이 없습니다.\n', encoding='utf8')
        print('nothing new')
        return
    args.summary.write_text(summary(old, new), encoding='utf8')
    # The same refusals as a manual build: no lost wells, no lost sources, no older series.
    B.publish(new, B.OUT)
    print(args.summary.read_text(encoding='utf8'))


if __name__ == '__main__':
    main()
