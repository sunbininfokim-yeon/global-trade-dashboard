"""Build the reviewable CCUS / upstream overlay. Only read external data on --refresh."""
import argparse
import csv
import datetime as dt
import hashlib
import html
import json
import math
import re
import subprocess
import tempfile
import feeds
import areas
import international
import co2_use
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parents[2]
DATA = APP / 'public/data/resource_monitor'
OUT = DATA.parent / 'ccus_ep.json'
SODIR = ('https://factpages.sodir.no/public?/Factpages/external/tableview/field_production_monthly'
         '&rs:Command=Render&rc:Toolbar=false&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false')
BD = 'gcpt:L100000100176'
# Explicit IDs, including Norwegian Vest vs English West. Never join by proximity.
FIELDS = {
    '43457': ('SLEIPNER VEST', '304506', 'Sleipner West'),
    '2053062': ('SNØHVIT', '301431', 'Snøhvit'),
    '26376286': ('JOHAN SVERDRUP', '301427', 'Johan Sverdrup'),
    '46437': ('TROLL', '304500', 'Troll'),
    '43506': ('EKOFISK', '304527', 'Ekofisk'),
    '43686': ('GULLFAKS', '304513', 'Gullfaks'),
    '43478': ('SLEIPNER ØST', '304516', 'Sleipner Øst'),
}
SITES = {
    BD: ('CAN', 'Boundary Dam power station', 'G100000101026', 'Unit 3', 'CCS', []),
    'gcpt:L100000104208': ('USA', 'Parish Generating Station', 'G100000107833', 'Unit 8', 'CCS', ['parish', 'west-ranch']),
    'gem-gist:P100000120700': ('KOR', 'POSCO Pohang steel plant', None, None, 'CCU', ['posco']),
}
COLS = ['prfPrdOilNetMillSm3', 'prfPrdGasNetBillSm3']
READ = lambda path: json.loads(path.read_text(encoding='utf8'))


def production(path):
    result = {k: {} for k in FIELDS}
    with path.open(encoding='utf-8-sig', newline='') as f:
        for row in csv.DictReader(f):
            key = row['prfNpdidInformationCarrier']
            if key not in result:
                continue
            name = FIELDS[key][0]
            date = dt.date(int(row['prfYear']), int(row['prfMonth']), 1).strftime('%Y-%m')
            if row['prfInformationCarrier'] != name or date in result[key]:
                raise ValueError(('field identity or duplicate', key, date))
            vals = [float(row[k]) if row[k].strip() else None for k in COLS]
            if any(x is not None and not math.isfinite(x) for x in vals):
                raise ValueError(('invalid production', key, date))
            result[key][date] = vals
    if any(len(series) < 12 for series in result.values()):
        raise ValueError('incomplete field history')
    return result


def capture(page, year, quarter):
    body = html.unescape(re.sub(r'<[^>]*>', ' ', page))
    body = ' '.join(body.split())
    pattern = rf'BD3 Status Update: Q{quarter} {year} ([A-Za-z]+ \d{{1,2}}, \d{{4}}) During the '
    hits = re.findall(pattern + r'[^.]{1,180}?Boundary Dam Power Station.{0,85}?captur(?:ed|ing) (?:a total )?([\d,]+) tonnes of CO2', body)
    if len(hits) != 1:
        title = ' '.join(' '.join(re.findall(r'<title[^>]*>(.*?)</title>', page, re.S)[:1]).split())
        at = body.find('BD3 Status Update')
        raise ValueError(('BD3 quarterly capture not uniquely identified', f'{year}Q{quarter}', len(hits), len(page), title[:120], body[at:at + 600] if at >= 0 else 'no status update'))
    stamp, mass = hits[0]
    date = dt.datetime.strptime(stamp, '%B %d, %Y').date()
    if date < dt.date(year + int(quarter == 4), (quarter * 3) % 12 + 1, 1):
        raise ValueError('unexpected disclosure date')
    paragraph = body.split('BD3 Status Update: Q'+str(quarter)+' '+str(year)+' '+stamp,1)[1].split('For previous BD3',1)[0]
    available = re.findall(r'was available ([0-9.]+)% of the time',paragraph)
    intensity = re.findall(r'emissions intensity of ([0-9,]+) tonnes of carbon dioxide per gigawatt hour',paragraph)
    if len(available)>1 or len(intensity)>1:
        raise ValueError('ambiguous BD3 performance')
    metrics = {}
    if available:
        metrics['availability_pct'] = float(available[0])
        if not 0 <= metrics['availability_pct'] <= 100:
            raise ValueError('invalid availability')
    if intensity:
        metrics['emissions_tCO2_GWh'] = int(intensity[0].replace(',', ''))
    if 'planned annual maintenance outage' in paragraph:
        metrics['operating_note'] = 'SaskPower는 정기 정비에 따른 가동 중단을 포집량 감소 원인으로 설명했다.'
    return date.isoformat(), int(mass.replace(',', '')), metrics


def fetch(url, dest):
    with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
        tmp = Path(folder) / 'download'
        subprocess.run(['curl', '-fsSL', '--max-time', '120', '--retry', '2', '--proto', '=https',
                        '--proto-redir', '=https', url, '-o', str(tmp)], check=True)
        tmp.replace(dest)


def build(folder, refresh=False, through="2026Q3", old=None):
    sources = READ(HERE / 'sources.json')
    points = [x for kind in ('power', 'oil_gas', 'steel') for x in READ(DATA / 'points' / (kind + '.json'))]
    by_id = {x[0]: x for x in points}
    if len(by_id) != len(points):
        raise ValueError('duplicate facility ID')
    sites, receipts = {}, {}
    def get(url, name):
        path = folder / name
        if name in receipts:
            if receipts[name]['url'] != url:
                raise ValueError('cache collision')
            return path
        if refresh:
            fetch(url, path)
        receipts[name] = {'url': url, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                          'file_time_utc': dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc).isoformat()}
        return path
    for fid, (iso, name, uid, unit, kind, ids) in SITES.items():
        if by_id[fid][1:3] != [name, iso]:
            raise ValueError(fid)
        if uid:
            plants = READ(DATA.parent / 'power_plants/countries' / (iso + '.json'))
            plant, = [x for x in plants if x['id'] == fid]
            if not any(u['id'] == uid and u['name'] == unit and u['category'] == 'coal' for u in plant['units']):
                raise ValueError(uid)
        sites[fid] = dict(name=name, iso=iso, unit=unit, unit_id=uid, theme=kind,
                          view='power' if uid else 'steel', refs=list(ids))
    if not re.fullmatch(r'20[0-9]{2}Q[1-4]', through) or through < '2026Q3':
        raise ValueError('invalid quarter')
    for index in range(2026*4, int(through[:4])*4 + int(through[-1])):
        y, q = index // 4, index % 4 + 1
        url = f'https://www.saskpower.com/about-us/our-company/blog/{y+int(q==4)}/bd3-status-update-q{q}-{y}'
        date, mass, metrics = capture(get(url, f'bd-{y}Q{q}.page').read_text(encoding='utf8'), y, q)
        key = f'bd3-{y}Q{q}'
        sites[BD]['refs'].append(key)
        sources.append(dict(id=key, region='CAN', kind='포집 실적', date=date, agency='SaskPower', url=url,
                            title=f'Boundary Dam 3호기 · {y}년 {q}분기', summary=f'CO₂ 포집량 {mass:,}톤. 주입량과 별도 집계.',
                            period=f'{y}-Q{q}', metric='captured_tCO2', value=mass, **metrics))
    series = production(get(SODIR, 'fields.csv'))
    sources.append(dict(id='sodir', region='NOR', kind='생산 통계', date=None, agency='노르웨이 해양청',
                        title='FactPages · 유·가스전별 월간 판매 가능 생산량', url=SODIR,
                        summary='원유는 백만 Sm³, 가스는 십억 Sm³ 단위. 원본 CSV · NLOD.'))
    for key, (name, suffix, label) in FIELDS.items():
        fid = 'gem-goget:L100000' + suffix
        p = by_id[fid]
        if p[2] != 'NOR' or p[5] != 'oil_gas_field' or not p[1].startswith(label+' '):
            raise ValueError(fid)
        both = key in ('43457', '2053062')
        rows = series[key]
        sites[fid] = dict(name=label, iso='NOR', theme='E&P · CCS' if both else 'E&P', view='oil_gas',
                          refs=['sn', 'sodir'] if both else ['sodir'], sodir_id=key,
                          monthly=[[m, *rows[m]] for m in sorted(rows)[-13:]])
    ids = {r['id'] for r in sources}
    if len(ids) != len(sources) or any(not r['url'].startswith('https://') for r in sources):
        raise ValueError('source registry')
    for r in sources:
        if r['date']:
            dt.date.fromisoformat(r['date'] + ('-01' if len(r['date']) == 7 else ''))
        r['facilities'] = [k for k, v in sites.items() if r['id'] in v['refs']]
    if any(set(v['refs']) - ids for v in sites.values()):
        raise ValueError('unresolved reference')
    for r in sources:
        r['topic'] = {'eu':'policy','idn':'policy','epa':'policy','lic':'policy','bbg3':'ep',
                      'decline':'ep','sodir':'ep','rav':'ep','norpub':'ep','weo':'outlook'}.get(r['id'],'ccus')
    doc = dict(version=1, sites=sites, sources=sources, receipts=receipts,
               monthly_columns=['month','oil_million_Sm3','gas_billion_Sm3'])
    feeds.merge(doc, old or {}, get)
    areas.build(get, doc, by_id)
    international.build(get, doc, by_id)
    co2_use.projects(doc)
    co2_use.apply(doc['areas'])
    titles = READ(HERE / 'reviewed_titles.json')
    for row in doc['sources']:
        if row['id'] in titles:
            row['title_ko'] = titles[row['id']]
    feeds.history(old or {}, doc)
    return doc


def publish(data, path):
    if path.exists():
        old = READ(path)
        if {r['id'] for r in old.get('areas',[])} - {r['id'] for r in data['areas']}:
            raise ValueError('missing wellbore, check reclassification')
        if {x['id'] for x in old['sources']} - {x['id'] for x in data['sources']}:
            raise ValueError('refusing to drop source history')
        for fid, site in old['sites'].items():
            if 'monthly' in site:
                last = data['sites'][fid]['monthly'][-1][0]
                if last < site['monthly'][-1][0]:
                    raise ValueError('older series: ' + fid)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)+'\n', encoding='utf8')
    tmp.replace(path)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('cache', type=Path)
    p.add_argument('--refresh', action='store_true')
    p.add_argument('--through', default='2026Q3')
    args = p.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    old = READ(OUT) if OUT.exists() else {}
    if args.refresh:
        with tempfile.TemporaryDirectory(dir=args.cache) as tmp:
            doc = build(Path(tmp), True, args.through, old)
            publish(doc, OUT)
            for name in doc['receipts']:
                (Path(tmp)/name).replace(args.cache/name)
    else:
        doc = build(args.cache, False, args.through, old)
        publish(doc, OUT)
    print(len(doc['sites']), 'facilities,', len(doc['sources']), 'sources')
    preview = (HERE / 'preview.html').read_text(encoding='utf8')
    module = '\n'.join((APP / f).read_text(encoding='utf8') for f in
                       ('resource-monitor-study.js','resource-monitor-ccus.js'))
    preview = preview.replace('/*COAST*/', (HERE/'coast.json').read_text(encoding='utf8'))
    encoded = json.dumps(doc, ensure_ascii=False).replace('<', r'\u003c')
    (args.cache / 'ccus-ep.html').write_text(preview.replace('/*MODULE*/', module).replace('/*DATA*/', encoded), encoding='utf8')
