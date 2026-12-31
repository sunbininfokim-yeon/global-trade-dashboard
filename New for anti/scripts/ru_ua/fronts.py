"""Month-end control estimates from VIINA (ODbL). Requires shapely 2.x.

python3 scripts/ru_ua/fronts.py /path/to/cache

The cache holds gn_UA_tess.geojson and control_latest_<year>.zip; missing files
are downloaded. DeepState's own map and API are not used: their licence does
not allow passing API data on to third parties, and this site is public.
"""
import argparse
import json
from datetime import date
from pathlib import Path
from zipfile import ZipFile

import shapely as g
from shapely.geometry import shape

from compare import DATA, NOTICE, ROOT, fetch, polys

FIRST = '20240731'
STATES = {b'RU', b'UA', b'CONTESTED'}


def read_year(archive, year, keep):
    """{day: {place: status}} for month-ends plus the last day in the file."""
    days, latest = {}, b''
    with ZipFile(archive) as z, z.open(f'control_latest_{year}.csv') as stream:
        column = stream.readline().decode().strip().split(',').index('status')
        for line in stream:
            row = line.rstrip(b'\r\n').split(b',')
            day = row[1]
            if day > latest:
                if latest and not keep(latest.decode()):
                    days.pop(latest.decode(), None)
                latest = day
            if day < latest and not keep(day.decode()):
                continue
            if row[column] not in STATES:
                raise ValueError(f'unknown status {row[column]!r}')
            days.setdefault(day.decode(), {})[int(float(row[0]))] = row[column]
    return days


def month_end(day):
    y, m, d = int(day[:4]), int(day[4:6]), int(day[6:])
    following = date(y + m // 12, m % 12 + 1, 1)
    return day >= FIRST and (following - date(y, m, d)).days == 1


def control(folder, last_year, first_year=int(FIRST[:4])):
    folder.mkdir(parents=True, exist_ok=True)
    tess = fetch(folder, 'gn_UA_tess.geojson', 'https://raw.githubusercontent.com/' + ROOT + 'gn_UA_tess.geojson')
    tiles = {int(f['properties']['geonameid']): shape(f['geometry']).buffer(0)
             for f in json.loads(tess.read_text())['features']}
    days = {}
    for year in range(first_year, last_year + 1):
        name = f'control_latest_{year}.zip'
        archive = fetch(folder, name, 'https://media.githubusercontent.com/media/' + ROOT + name)
        found = read_year(archive, year, month_end)
        # Only the newest file contributes a partial month.
        days.update({d: v for d, v in found.items() if month_end(d) or year == last_year})
    frames, grey = {}, {}
    for day, places in sorted(days.items()):
        if set(places) != set(tiles):
            raise ValueError(f'{day}: settlements do not match the tessellation')
        iso = f'{day[:4]}-{day[4:6]}-{day[6:]}'
        frames[iso] = polys(g.union_all([tiles[k] for k, v in places.items() if v == b'RU']))
        contested = [tiles[k] for k, v in places.items() if v == b'CONTESTED']
        grey[iso] = polys(g.union_all(contested)) if contested else []
        if not frames[iso]:
            raise ValueError(f'{day}: no occupied area')
    return frames, grey


def size(polygons):
    """Planar area in square degrees; only the ratio of two frames is used."""
    return sum(g.Polygon(rings[0], rings[1:]).area for rings in polygons)


def update(folder, last_year, first_year=None):
    """first_year: reread from here and keep the stored month-ends of earlier years."""
    out = DATA / 'ru_ua_map_v1.json'
    data = json.loads(out.read_text())
    ours = data.get('frontSource') == 'VIINA'
    if not ours or first_year is None:
        first_year = int(FIRST[:4])
    frames, grey = control(folder, last_year, first_year)
    if ours:
        before = max(data['frames'])
        if max(frames) < before:
            raise ValueError('refusing older VIINA release')
        # The line moves well under 1% a week; more means a broken release, so a person looks.
        change = size(frames[max(frames)]) / size(data['frames'][before]) - 1
        if abs(change) > .05:
            raise ValueError(f'controlled area changed {change:+.1%} since {before}')
        for old, new in ((data['frames'], frames), (data['grey'], grey)):
            new.update({day: v for day, v in old.items() if int(day[:4]) < first_year})
        frames, grey = dict(sorted(frames.items())), dict(sorted(grey.items()))
    data.update(frames=frames, grey=grey, frontSource='VIINA', frontNotice=NOTICE)
    pending = out.with_suffix('.json.pending')
    pending.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n')
    pending.replace(out)
    print(len(frames), max(frames), {d: len(p) for d, p in grey.items() if p})


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('cache', type=Path)
    parser.add_argument('--year', type=int, default=date.today().year)
    args = parser.parse_args()
    update(args.cache, args.year)
