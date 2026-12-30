"""Rebuild regions, mines and ports from the resource monitor.

python3 scripts/ru_ua/build.py
Control estimates are refreshed separately by fronts.py (VIINA, ODbL).
"""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / 'public/data'
BORDER = {'RU-BRY', 'RU-KRS', 'RU-BEL', 'RU-VOR', 'RU-ROS', 'RU-KDA'}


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


# PortWatch centroids are sometimes offshore. Assign the coastal region by port ID.
PORT_REGIONS = {
    'RU-ROS': {'1112':'로스토프나도누','1249':'타간로크','2010':'아조프'},
    'RU-KDA': {'1283':'템류크','1326':'투압세','1413':'예이스크','833':'노보로시스크','978':'타만'},
    'UA-51': {'1419':'피우덴니','2001':'이즈마일','2002':'레니','489':'초르노모르스크'},
    'UA-40': {'2466':'세바스토폴'}, 'UA-43': {'559':'케르치'},
    'UA-14': {'707':'마리우폴'}, 'UA-48': {'782':'미콜라이우'}
}


def ports():
    data = json.loads((DATA / 'resource_ports_v1.json').read_text())
    ref = {'port'+key: (area, label) for area, group in PORT_REGIONS.items()
           for key, label in group.items()}
    for country in data['countries']:
        if country['iso3'] not in ('UKR', 'RUS'):
            continue
        for row in country['ports']:
            if row['portid'] not in ref:
                continue
            area, label = ref.pop(row['portid'])
            yield dict(id=row['portid'], region=area, xy=row['coordinates'], name=label,
                       original=row['name'], locode=row['locode'], source='pw',
                       cargo=row.get('industries') or [], date=country['latest_date'],
                       bulk=row['year'].get('dry_bulk'))
    if ref:
        raise ValueError(f'Review missing PortWatch records {ref}')
    study = json.loads((DATA / 'ru_ua_study_v1.json').read_text())
    yield from study['otherPorts']


def build():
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
    data = json.loads(out.read_text())
    data.update(regions=regions, mines=sites, ports=list(ports()))
    out.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    print(len(regions), len(sites), len(data['frames']), max(data['frames']))


if __name__ == '__main__':
    build()
