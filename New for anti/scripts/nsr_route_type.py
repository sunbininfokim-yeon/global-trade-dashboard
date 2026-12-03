"""Sea ice TYPE (first-year vs multi-year) on the Northern Sea Route line.

Source: EUMETSAT OSI SAF daily sea ice type (OSI-403), 10 km polar
stereographic grid (same projection as the NSIDC concentration grid used by
nsr_route_ice.py), 2005 onward, served open on thredds.met.no:

  .../osisaf/met.no/ice/type/<YYYY>/<MM>/ice_type_nh_polstere-100_multi_<YYYYMMDD>1200.nc

ice_type: 1 open water, 2 first-year, 3 multi-year, 4 ambiguous.

For each of the six legs in nsr_route_ice.LEGS, the cells under the route
(sampled every 10 km) give the share of ice cells that are multi-year and
the share that are ambiguous. Only the leg's bounding box is read, through
OPeNDAP's ASCII response, so a day costs six small requests instead of a
9 MB file. Season months only (June to November): the POLARIS season in
sea_route_line.py does not look outside them.

Output: scripts/data/nsr_route_type/<year>.csv, columns
date, <leg>_my, <leg>_amb (% of the leg's ice cells), n_cells.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import csv
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta

import numpy as np

from nsr_route_ice import LEGS, densify, ps_xy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "data", "nsr_route_type")
DODS = "https://thredds.met.no/thredds/dodsC/osisaf/met.no/ice/type/"
FIRST_YEAR = 2005
MONTHS = range(6, 12)          # June..November


def path_for(d):
    return f"{d.year}/{d.month:02d}/ice_type_nh_polstere-100_multi_{d:%Y%m%d}1200.nc"


def fetch(url, tries=3):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "global-trade-dashboard"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):
                return None
            last = e
        except OSError as e:
            last = e
    raise OSError(f"{url}: {last}")


def parse_1d(text, name):
    m = re.search(rf"^{name}\[\d+\]\s*\n([^\n]+)", text, re.M)
    return np.array([float(v) for v in m.group(1).split(",")])


def parse_grid(text, name):
    """Rows of an ASCII OPeNDAP 3-D grid slice. After the header line
    '<name>.<name>[1][ny][nx]' come rows like '[0][12], 2, 2, 3'; the map
    arrays (time, yc, xc) follow after a blank line."""
    rows, inside = [], False
    for line in text.splitlines():
        if re.match(rf"^{name}\.{name}\[", line):
            inside = True
            continue
        if inside:
            if not line.startswith("["):
                break
            rows.append([float(v) for v in line.split(",")[1:]])
    return np.array(rows)


_grid = {}


def grid(d):
    """xc, yc of the product grid (metres), read once from a real file."""
    if "xc" not in _grid:
        text = fetch(f"{DODS}{path_for(d)}.ascii?xc,yc")
        xc, yc = parse_1d(text, "xc"), parse_1d(text, "yc")
        scale = 1000.0 if np.nanmax(np.abs(xc)) < 1e5 else 1.0   # km or m
        _grid.update(xc=xc * scale, yc=yc * scale)
    return _grid["xc"], _grid["yc"]


def leg_boxes(xc, yc):
    """{leg: (r0, r1, c0, c1, [(r, c), ...])} -- unique cells under the leg."""
    out = {}
    for key, _, pts in LEGS:
        cells = []
        for lon, lat in densify(pts):
            x, y = ps_xy(lon, lat)
            c, r = int(np.argmin(np.abs(xc - x))), int(np.argmin(np.abs(yc - y)))
            if (r, c) not in cells:
                cells.append((r, c))
        rs, cs = [r for r, _ in cells], [c for _, c in cells]
        out[key] = (min(rs), max(rs), min(cs), max(cs), cells)
    return out


def one_day(d, boxes):
    vals, n = {}, 0
    for key, (r0, r1, c0, c1, cells) in boxes.items():
        # Tomcat rejects raw brackets in a query (400), so encode them.
        q = f"ice_type[0][{r0}:{r1}][{c0}:{c1}]".replace("[", "%5B").replace("]", "%5D")
        text = fetch(f"{DODS}{path_for(d)}.ascii?{q}")
        if text is None:
            return d, None, 0
        a = parse_grid(text, "ice_type")
        t = [a[r - r0, c - c0] for r, c in cells]
        ice = [v for v in t if v in (2, 3, 4)]
        n += sum(1 for v in t if v in (1, 2, 3, 4))
        vals[f"{key}_my"] = round(100 * sum(1 for v in ice if v == 3) / len(ice), 1) if ice else 0.0
        vals[f"{key}_amb"] = round(100 * sum(1 for v in ice if v == 4) / len(ice), 1) if ice else 0.0
    return d, vals, n


def year_file(y):
    return os.path.join(OUT_DIR, f"{y}.csv")


def cols():
    return ["date"] + [f"{k}_{s}" for k, _, _ in LEGS for s in ("my", "amb")] + ["n_cells"]


def load_year(y):
    p = year_file(y)
    if not os.path.exists(p):
        return {}
    with open(p, newline="") as f:
        return {r["date"]: r for r in csv.DictReader(f)}


def save_year(y, rows):
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(year_file(y), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols())
        w.writeheader()
        for k in sorted(rows):
            w.writerow({c: rows[k].get(c, "") for c in cols()})


def run(days, workers=8):
    days = [d for d in days if d.month in MONTHS and d.year >= FIRST_YEAR]
    if not days:
        return
    xc, yc = grid(days[-1])
    boxes = leg_boxes(xc, yc)
    by_year = {}
    for d in days:
        by_year.setdefault(d.year, []).append(d)
    for y, ds in sorted(by_year.items()):
        rows = load_year(y)
        todo = [d for d in ds if d.isoformat() not in rows]
        got = 0
        with cf.ThreadPoolExecutor(workers) as ex:
            for d, vals, n in ex.map(lambda d: _safe(d, boxes), todo):
                if vals is None:
                    continue
                rows[d.isoformat()] = {"date": d.isoformat(), "n_cells": n, **vals}
                got += 1
        if got:
            save_year(y, rows)
        print(f"{y}: +{got} days ({len(rows)} total)")


def _safe(d, boxes):
    try:
        return one_day(d, boxes)
    except OSError as e:
        print(f"{d}: {e}")
        return d, None, 0


def probe():
    d = date(2020, 9, 15)
    xc, yc = grid(d)
    print("grid", len(xc), len(yc), xc[:2], yc[:2])
    boxes = leg_boxes(xc, yc)
    print({k: (b[:4], len(b[4])) for k, b in boxes.items()})
    # How usable is the type product through the season? Mid-month samples.
    import itertools
    days = [date(y, m, 15) for y, m in itertools.product(range(2005, 2026), (6, 7, 8, 9, 10, 11))]
    with cf.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(lambda d: _safe(d, boxes), days))
    for d, v, n in res:
        if v is None:
            print(d, "none"); continue
        my = {k[:-3]: v[k] for k in v if k.endswith("_my") and v[k] > 0}
        amb = sum(v[k] for k in v if k.endswith("_amb")) / 6
        print(d, f"amb {amb:5.1f}", "my", my)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--years", help="backfill, e.g. 2005-2025")
    ap.add_argument("--days", type=int, default=45, help="daily mode: look back this many days")
    a = ap.parse_args()
    if a.probe:
        return probe()
    if a.years:
        y0, y1 = (int(x) for x in a.years.split("-"))
        days = [date(y0, 1, 1) + timedelta(days=k) for k in range((date(y1, 12, 31) - date(y0, 1, 1)).days + 1)]
        days = [d for d in days if d <= date.today()]
    else:
        days = [date.today() - timedelta(days=k) for k in range(a.days, 0, -1)]
    run(days)


if __name__ == "__main__":
    sys.exit(main())
