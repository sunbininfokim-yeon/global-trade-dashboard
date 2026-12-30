"""Rebuild the separate VIINA ODbL snapshot. Requires shapely 2.x, numpy.
python3 scripts/ru_ua/compare.py /path/to/cache
To pin inputs, supply ctrl.zip and gn_UA_tess.geojson in the cache.
"""
from pathlib import Path
from urllib.request import urlretrieve
from zipfile import ZipFile
from collections import Counter
from datetime import date
import argparse
import json
import numpy as np
import shapely as g
from shapely.geometry import shape, mapping, MultiPolygon

DATA = Path(__file__).resolve().parents[2] / 'public/data'
ROOT = 'zhukovyuri/VIINA/main/Data/'
SOURCES = ['DeepState', 'UAControlMap', 'Wikipedia']
NOTICE = 'Contains information from VIINA, which is made available here under the Open Database License (ODbL). Zhukov, Yuri and Natalie Ayers (2023). VIINA 2.0: Violent Incident Information from News Articles on the 2022 Russian Invasion of Ukraine. Washington, DC: Georgetown University.'


def fetch(folder, name, url):
    dest = folder / name
    if not dest.exists():
        temp = dest.with_suffix('.part')
        urlretrieve(url, temp)
        temp.replace(dest)
    return dest


def area(poly):
    # Lambert cylindrical equal area on the unit sphere. Only ratios are used.
    def project(points):
        rad = np.radians(points)
        rad[:, 1] = np.sin(rad[:, 1])
        return rad
    return g.transform(poly, project).area


def polys(poly):
    out = []
    for geom in g.get_parts(g.simplify(poly, .003)):
        if geom.geom_type == 'Polygon':
            out.append([[[round(x, 4), round(y, 4)] for x, y in ring]
                        for ring in mapping(geom)['coordinates']])
    return out


def build(folder, year, output=None):
    folder.mkdir(parents=True, exist_ok=True)
    geo = fetch(folder, 'gn_UA_tess.geojson', 'https://raw.githubusercontent.com/'+ROOT+'gn_UA_tess.geojson')
    archive = fetch(folder, 'ctrl.zip', 'https://media.githubusercontent.com/media/'+ROOT+f'control_latest_{year}.zip')
    with ZipFile(archive) as z:
        with z.open(f'control_latest_{year}.csv') as stream:
            header = stream.readline().decode().strip().split(',')
            indices = [header.index('status_'+key) for key in ('dsm','ucm','wiki')]
            latest = b''
            isw = 0
            records = {}
            for line in stream:
                key, day, _ = line.split(b',', 2)
                if day < latest:
                    continue
                if day > latest:
                    records.clear()
                    isw = 0
                    latest = day
                row = line.strip().split(b',')
                isw += row[header.index('status_isw')] in (b'RU',b'UA',b'CONTESTED')
                votes = [row[i] for i in indices]
                if not all(v in (b'RU', b'UA', b'CONTESTED') for v in votes):
                    raise ValueError('Incomplete source data')
                records[int(float(key))] = tuple(v == b'RU' for v in votes)
    day = latest.decode()
    day = date(int(day[:4]), int(day[4:6]), int(day[6:])).isoformat()
    groups = {}
    for feature in json.loads(geo.read_text())['features']:
        key = int(feature['properties']['geonameid'])
        groups.setdefault(records.pop(key), []).append(shape(feature['geometry']).buffer(0))
    if records:
        raise ValueError('Unmatched settlements')
    sizes = Counter({key:len(items) for key,items in groups.items()})
    tiles = {key:g.union_all(items) for key,items in groups.items()}
    levels = [g.union_all([v for k,v in tiles.items() if sum(k)>=i]) for i in (1,2,3)]
    regions = {code:MultiPolygon([shape({'type':'Polygon','coordinates':p}) for p in r['geometry']]).buffer(0)
               for code,r in json.loads((DATA/'ru_ua_map_v1.json').read_text())['regions'].items() if code.startswith('UA')}
    regions['UA'] = g.union_all(list(regions.values()))
    stats = {}
    for code, region in regions.items():
        weights = {key:area(region.intersection(v)) for key,v in tiles.items()}
        total = sum(weights.values())
        def pct(pred):
            return round(100*sum(v for k,v in weights.items() if pred(k))/total, 3)
        stats[code] = dict(shares=[pct(lambda k:k[i]) for i in range(3)],
                           agreement=[pct(lambda k:sum(k)>=i) for i in (3,2,1)],
                           coverage=round(total/area(region)*100,2))
    dest = output or DATA/'ru_ua_compare_v1.json'
    if dest.exists() and json.loads(dest.read_text())['day']>day:
        raise ValueError('Refusing stale comparison')
    payload = dict(day=day,iswPlaces=isw,notice=NOTICE,accessed=date.today().isoformat(),sources=SOURCES,
                   places=sum(sizes.values()),stats=stats,levels=[polys(p) for p in levels])
    print(day, sizes, stats['UA'], stats['UA-14'])
    dest.write_text(json.dumps(payload,separators=(',',':'))+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('cache', type=Path)
    parser.add_argument('--year', type=int, default=date.today().year)
    args=parser.parse_args()
    build(args.cache,args.year)
