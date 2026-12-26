"""US crude buffer stocks (SPR, Cushing) for the trade map card -> us_crude_stocks_v1.json.

EIA's edge answers 403 to unfamiliar or missing User-Agents, the Cloudflare
Worker's included, even with a valid key (2026-12-26). It accepts urllib's
default, so these weekly series are collected on GitHub Actions and served as
a static file; do not set a custom User-Agent here. Spot prices keep the Worker route: FRED carries them.

    EIA_API_KEY=... python3 collect.py
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

OUT = Path(__file__).resolve().parents[2] / 'public/data/us_crude_stocks_v1.json'
API = 'https://api.eia.gov/v2/petroleum/stoc/wstk/data/'
SERIES = ('WCSSTUS1', 'W_EPC0_SAX_YCUOK_MBBL')
WEEKS = 156


def fetch(series, key):
    query = urlencode({'api_key': key, 'frequency': 'weekly', 'data[0]': 'value',
                       'facets[series][]': series, 'sort[0][column]': 'period',
                       'sort[0][direction]': 'desc', 'length': WEEKS})
    with urllib.request.urlopen(f'{API}?{query}', timeout=60) as res:
        return json.load(res)


def parse(series, payload):
    """Newest-first [{period, value}] in thousand barrels; raises on anything odd."""
    rows = payload['response']['data']
    if len(rows) < 2:
        raise ValueError('too few rows')
    out = []
    for row in rows:
        if row['series'] != series or row['units'] != 'MBBL':
            raise ValueError('series or unit changed')
        if row['value'] is None:
            continue
        date.fromisoformat(row['period'])
        out.append({'period': row['period'], 'value': int(float(row['value']))})
    if [r['period'] for r in out] != sorted((r['period'] for r in out), reverse=True):
        raise ValueError('rows not newest first')
    return out


def main():
    key = os.environ.get('EIA_API_KEY')
    if not key:
        sys.exit('EIA_API_KEY is not set')
    try:
        series = {s: parse(s, fetch(s, key)) for s in SERIES}
    except urllib.error.HTTPError as exc:
        sys.exit(f'EIA answered HTTP {exc.code}; kept the previous file')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        # Type name only: some messages could carry the request URL and its key.
        sys.exit(f'collection failed ({type(exc).__name__}); kept the previous file')
    if OUT.exists() and json.loads(OUT.read_text(encoding='utf-8')).get('series') == series:
        print('no new week')
        return
    payload = {'schema_version': 'us_crude_stocks_v1', 'source': 'EIA Weekly Petroleum Status Report',
               'unit': 'thousand barrels', 'fetched_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
               'series': series}
    OUT.write_text(json.dumps(payload, ensure_ascii=False) + '\n', encoding='utf-8')
    print({s: rows[0] for s, rows in series.items()})


if __name__ == '__main__':
    main()
