"""Rebuild the regional map from resource monitor and monthly DeepState snapshots.

python3 scripts/ru_ua/build.py [--archive /path/to/downloaded/geojsons]
"""
import argparse
import datetime as dt
import json
import re
from pathlib import Path
from urllib.request import urlopen

DATA = Path(__file__).resolve().parents[2] / 'public/data'
REPO = 'cyterat/deepstate-map-data'
BORDER = {'RU-BRY', 'RU-KRS', 'RU-BEL', 'RU-VOR', 'RU-ROS', 'RU-KDA'}


def fetch(url):
    with urlopen(url, timeout=40) as stream:
        return json.load(stream)


def history(archive):
    if archive:
        files = {x.stem[-8:]: x for x in archive.glob('*.geojson')}
    else:
        tree = fetch(f'https://api.github.com/repos/{REPO}/git/trees/main?recursive=1')
        if tree.get('truncated'):
            raise ValueError('incomplete archive')
        files = {m[1]: f'https://raw.githubusercontent.com/{REPO}/{tree["sha"]}/{x["path"]}'
                 for x in tree['tree']
                 if (m := re.fullmatch(r'data/deepstatemap_data_(\d{8})\.geojson', x['path']))}
    dates = {d[:6]: d for d in sorted(files)}
    frames = {}
    for date in dates.values():
        src = files[date]
        obj = json.loads(src.read_text()) if archive else fetch(src)
        assert date in obj['name'] and len(obj['features']) == 1
        geometry = obj['features'][0]['geometry']
        assert geometry['type'] == 'MultiPolygon'
        coords = geometry['coordinates']
        assert all(20 < x < 45 and 42 < y < 55 for poly in coords for ring in poly for x, y in ring)
        frames[dt.datetime.strptime(date, '%Y%m%d').date().isoformat()] = [
            [[[round(x, 3), round(y, 3)] for x, y in ring] for ring in poly] for poly in coords]
    if len(frames) < 30 or min(frames) != '2024-07-31':
        raise ValueError('missing archive history')
    return frames


def inside(x, y, ring):
    return sum((ay > y) != (by > y) and x < (bx-ax)*(y-ay)/(by-ay)+ax
               for (ax, ay), (bx, by) in zip(ring, ring[1:])) % 2


def mines(country, regions):
    facilities = json.loads((DATA / f'resource_monitor/countries/{country}.json').read_text())
    for f in facilities:
        if f['facility_type'] not in ('ore_mine', 'coal_mine') or f['geo_check'] != 'ok':
            continue
        x, y = f['location']['lon'], f['location']['lat']
        if not (x and y and 21 < x < 44 and 43 < y < 54):
            continue
        area = next((code for code, region in regions.items()
                     if any(inside(x, y, p[0]) for p in region['geometry'])), None)
        if area is None:
            raise ValueError(f'check boundary for {f["name"]}')
        metrics = [m for m in f['metrics'] if not m.get('source_key') and m.get('year')]
        def tonnes(kind):
            m = max((m for m in metrics if m['kind'] == kind), key=lambda m: m['year'], default=None)
            if m:
                return [m['year'], round(m['value'] * {'Mt': 1000000, 'Mtpa': 1000000, 'ttpa': 1000}[m['unit']])]
        yield dict(id=f['id'], region=area, xy=[round(x, 3), round(y, 3)], name=f['name'],
                   mineral=f['commodities'][0], status=f['status'], owners=[
                       [o['name'], o.get('share_pct')] for o in f['owners'] or []],
                   production=tonnes('production'), reserves=tonnes('reserves'),
                   source=f['source']['dataset'], release=f['source']['release'])


def grey_layer(snapshot):
    data = (json.loads(snapshot.read_text()) if snapshot else
            fetch('https://deepstatemap.live/api/history/last'))
    date = dt.datetime.fromtimestamp(data['id'], dt.timezone.utc).date().isoformat()
    areas = []
    for f in data['map']['features']:
        geo = f.get('geometry') or {}
        if f['properties'].get('name', '').split('///')[-1].strip() != 'geoJSON.status.unknown':
            continue
        if geo.get('type') not in ('Polygon', 'MultiPolygon'):
            continue
        for poly in ([geo['coordinates']] if geo['type'] == 'Polygon' else geo['coordinates']):
            if all(20 < x < 45 and 42 < y < 55 for ring in poly for x, y, *_ in ring):
                areas.append([[[round(x, 4), round(y, 4)] for x, y, *_ in ring] for ring in poly])
    if not areas:
        raise ValueError('no identified unknown-control polygons')
    return date, areas


def build(archive, snapshot):
    regions, sites = {}, []
    for country in ('UKR', 'RUS'):
        features = json.loads((DATA / f'resource_provinces/{country}.json').read_text())['features']
        local = {}
        for feature in features:
            props, geo = feature['properties'], feature['geometry']
            code = props['code']
            if country == 'RUS' and code not in BORDER:
                continue
            name = {'UA-30': '키이우시', 'UA-32': '키이우주', 'UA-43': '크림', 'RU-KDA': '크라스노다르'}.get(code, props['name_ko'])
            local[code] = dict(name=name, geometry=geo['coordinates'] if geo['type'] == 'MultiPolygon'
                               else [geo['coordinates']])
        regions.update(local)
        sites.extend(mines(country, local))
    out = DATA / 'ru_ua_map_v1.json'
    frames = history(archive)
    previous = json.loads(out.read_text()) if out.exists() else {}
    if previous and max(previous['frames']) > max(frames):
        raise ValueError('refusing stale archive')
    grey = previous.get('grey', {})
    for d in grey:
        frames.setdefault(d, previous['frames'][d])
    day, areas = grey_layer(snapshot)
    # The two feeds may publish at different times. Never borrow a layer for another date.
    if day in frames:
        grey[day] = areas
    elif day > max(frames):
        print('waiting for matching occupation archive', day)
    out.write_text(json.dumps(dict(regions=regions, mines=sites, frames=dict(sorted(frames.items())), grey=grey),
                              ensure_ascii=False, separators=(',', ':')) + '\n')
    print(len(regions), len(sites), len(frames), max(frames))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path)
    parser.add_argument('--snapshot', type=Path, help='Saved DeepState /api/history/last JSON')
    options = parser.parse_args()
    build(options.archive, options.snapshot)
