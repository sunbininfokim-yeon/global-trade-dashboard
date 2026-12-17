#!/usr/bin/env python3
"""Country capitals (ISO3 -> name, lon, lat) from Natural Earth 1:110m populated places.

Natural Earth is public domain (https://www.naturalearthdata.com/about/terms-of-use/).
Used by the 자원 모니터 to put a clearly labelled *temporary* marker for
facilities whose source gives no coordinates -- the marker stands for "this
country has N facilities without a location", never for where they are.

    python3 build_capitals.py            # download pinned file, verify, write
    python3 build_capitals.py --file X   # use a local copy instead
"""
import argparse
import hashlib
import json
import pathlib
import urllib.request

URL = ('https://raw.githubusercontent.com/nvkelso/natural-earth-vector/v5.1.2/'
       'geojson/ne_110m_populated_places_simple.geojson')
SHA256 = '0dbd25c9ad8bd797ddf164b067f563be5c16be2c002254eb594862377963f9dc'
OUT = pathlib.Path(__file__).resolve().parents[2] / 'public/data/reference/capitals_ne110m_v1.json'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--file', type=pathlib.Path)
    ap.add_argument('--pin', action='store_true', help='print the SHA256 of the input instead of checking it')
    a = ap.parse_args()
    raw = a.file.read_bytes() if a.file else urllib.request.urlopen(URL, timeout=60).read()
    digest = hashlib.sha256(raw).hexdigest()
    if a.pin:
        print(digest)
        return
    if digest != SHA256:
        raise SystemExit(f'SHA256 mismatch: {digest} != {SHA256}')
    caps = {}
    for f in json.loads(raw)['features']:
        p = f['properties']
        if p.get('featurecla') != 'Admin-0 capital':
            continue
        for iso in {p.get('adm0_a3'), p.get('iso_a3') if p.get('iso_a3') not in (None, '-99') else None} - {None}:
            lon, lat = f['geometry']['coordinates'][:2]
            caps.setdefault(iso, {'name': p.get('name'), 'lon': round(lon, 4), 'lat': round(lat, 4)})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        'schema': 'capitals-v1',
        'source': 'Natural Earth 1:110m populated places (simple), v5.1.2',
        'url': URL, 'sha256': SHA256, 'license': 'Public domain (Natural Earth)',
        'note': 'featurecla = Admin-0 capital, keyed by adm0_a3 and iso_a3. Bolivia etc. keep the one Natural Earth marks.',
        'capitals': dict(sorted(caps.items())),
    }, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(len(caps), 'capitals ->', OUT)


if __name__ == '__main__':
    main()
