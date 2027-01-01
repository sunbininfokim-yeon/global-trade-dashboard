#!/usr/bin/env python3
"""GEM gas/oil pipeline workbooks + GIS -> public/data/pipelines/.

    python3 build_pipelines.py --gas GGIT.xlsx --oil GOIT.xlsx \\
        --gas-gis GGIT.gpkg --oil-gis GOIT.gpkg --land land10m.geojson

Writes routes_v1.json (world view: the named routes, other cross-border and
large lines, manifest) and countries/<ISO3>.json (every non-cancelled GEM row
touching that country, with its line). Attributes come from the workbook,
geometry from the GeoPackage of the same tracker, joined on ProjectID. Source
files stay outside the repository; only their SHA-256 is recorded.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import geometry as geo
from risks_src import AS_OF, RISKS
from routes_src import CAPACITY_REVIEW, ROUTES

HERE = Path(__file__).resolve().parent
APP = HERE.parents[1]
OUT = APP / "public/data/pipelines"
CROSSWALK = APP / "public/data/resource_monitor/country_crosswalk.json"

# Rows GEM corrected between the June 2026 workbook and the 2026-07-21 oil GIS.
# For these the GeoPackage's names, countries and places win.
CORRECTED = {"P6402", "P2224", "P1406"}
TEXT = ("PipelineName", "CountriesOrAreas", "StartLocation", "EndLocation", "Owner", "LastUpdated")
STATUS = {"operating": "operating", "construction": "construction", "proposed": "proposed", "idle": "idle", "idled": "idle",
          "mothballed": "mothballed", "retired": "retired", "mixed status": "mixed"}
DROPPED = {"cancelled", "shelved"}
ACCURACY = {"very high (within meters)": "very_high", "high": "high", "medium": "medium", "low": "low", "very low (straight line/schematic)": "very_low"}
ACC_ORDER = ["very_low", "low", "medium", "high", "very_high"]
ZERO_CAPACITY = "원본에 용량이 0으로 적혀 있습니다. 관 교체처럼 늘어난 용량이 없다는 뜻이거나 반올림된 값일 수 있어 실제 용량으로 보지 않습니다."
WORLD_BOED = 400_000   # domestic lines this large also show on the world map
# Overland routes whose line clips a coast that is not there: CPC runs along the
# receding north Caspian shore.
ONSHORE = {"P0646"}
WORLD = (0.03, 2)      # simplify tolerance (deg), decimals
COUNTRY = (0.01, 3)
# Names GEM uses that country_crosswalk.json (read-only here) lacks.
EXTRA = {
    "Hong Kong": "HKG", "Macao": "MAC", "Macau": "MAC", "Luxembourg": "LUX", "Moldova": "MDA", "North Macedonia": "MKD", "Czech Republic": "CZE", "Czechia": "CZE",
    "Türkiye": "TUR", "Turkey": "TUR", "Republic of the Congo": "COG", "Democratic Republic of the Congo": "COD", "DR Congo": "COD",
    "Côte d'Ivoire": "CIV", "Palestine": "PSE", "Taiwan": "TWN", "North Korea": "PRK", "South Korea": "KOR", "Ireland": "IRL", "Latvia": "LVA",
    "Lithuania": "LTU", "Estonia": "EST", "Slovenia": "SVN", "Switzerland": "CHE", "Belgium": "BEL", "Denmark": "DNK", "Portugal": "PRT",
    "Benin": "BEN", "Togo": "TGO", "Djibouti": "DJI", "Uganda": "UGA", "Rwanda": "RWA", "Burundi": "BDI", "Lebanon": "LBN", "Singapore": "SGP", "Kosovo": "XKX",
    "Panama": "PAN", "Uruguay": "URY", "Paraguay": "PRY", "Costa Rica": "CRI", "Nicaragua": "NIC", "El Salvador": "SLV", "Gambia": "GMB", "The Gambia": "GMB",
    "Guinea-Bissau": "GNB", "Western Sahara": "ESH", "Trinidad and Tobago": "TTO", "Equatorial Guinea": "GNQ", "Barbados": "BRB", "Kuwait": "KWT",
    "Croatia": "HRV", "Montenegro": "MNE", "Bosnia and Herzegovina": "BIH", "Serbia": "SRB", "Albania": "ALB", "Cyprus": "CYP", "Malta": "MLT",
}


def num(v):
    if v in (None, "", "--"):
        return None
    try:
        x = float(str(v).replace(",", ""))
    except ValueError:
        return None
    return x if math.isfinite(x) else None


def year(v):
    x = num(v)
    return int(x) if x and 1800 < x < 2100 else None


def clean(v):
    s = str(v).strip() if v is not None else ""
    return s if s and s != "--" else None


def read_sheet(path: Path) -> tuple[list[dict], str]:
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    it = wb["Data"].iter_rows(values_only=True)
    head = next(it)
    rows = [dict(zip(head, r)) for r in it if any(c is not None for c in r)]
    legal = " ".join(str(c) for r in wb["Copyright"].iter_rows(values_only=True) for c in r if c)
    if "Creative Commons Attribution 4.0" not in legal:
        raise SystemExit(f"{path.name}: licence notice is not CC BY 4.0 -- read it before publishing")
    return rows, legal


def countries_of(row, xwalk, unknown):
    out = []
    names = f"{row.get('CountriesOrAreas') or ''}".split(",") + [row.get("StartCountryOrArea"), row.get("EndCountryOrArea")]
    for n in names:
        n = clean(n)
        if not n:
            continue
        iso = xwalk.get(n) or EXTRA.get(n)
        if not iso:
            unknown[n] += 1
        elif iso not in out:
            out.append(iso)
    return out


def compact(row, kind, isos):
    """One list row. Capacity stays in the source's unit; boed is GEM's own conversion."""
    status = STATUS[row["Status"]]
    fuel = "gas" if kind == "gas" else {"Oil": "oil", "NGL": "ngl"}[row["Fuel"]]
    d = {
        "id": row["ProjectID"], "name": clean(row["PipelineName"]), "segment": clean(row.get("SegmentName")), "fuel": fuel, "status": status,
        "countries": isos, "from": clean(row.get("StartLocation")), "to": clean(row.get("EndLocation")),
        "capacity": num(row.get("Capacity")), "unit": clean(row.get("CapacityUnits")) if num(row.get("Capacity")) is not None else None,
        "bcm": num(row.get("CapacityBcm/y")) if kind == "gas" else None, "boed": num(row.get("CapacityBOEd")),
        "km": num(row.get("LengthKnownKm")) or None, "start": year(row.get("StartYear1")), "stop": year(row.get("StopYear")),
        "owner": clean(row.get("Owner")), "updated": (clean(row.get("LastUpdated")) or "")[:10] or None,
    }
    if d["owner"] and d["owner"].lower().startswith("unknown"):
        d["owner"] = None
    if d["id"] in CAPACITY_REVIEW:
        d["capacity_review"] = CAPACITY_REVIEW[d["id"]]
    elif d["capacity"] == 0:
        d["capacity_review"] = ZERO_CAPACITY
    return {k: v for k, v in d.items() if v is not None}


def read_gis(path: Path):
    """ProjectID -> (geometry, accuracy). Rows GEM has no route for are absent."""
    import shapely
    from pyogrio.raw import read
    meta, _, wkb, cols = read(str(path), columns=["ProjectID", "RouteAccuracy", *TEXT])
    if meta["crs"] != "EPSG:4326":
        raise SystemExit(f"{path.name}: CRS {meta['crs']}")
    d = dict(zip(meta["fields"], cols))
    fixes = {i: {c: d[c][n] for c in TEXT} for n, i in enumerate(d["ProjectID"]) if i in CORRECTED}
    ids = set(d["ProjectID"])
    if len(ids) != len(wkb) or None in ids:
        raise SystemExit(f"{path.name}: missing or duplicate GIS ProjectID")
    return ids, fixes, {i: (g, ACCURACY[a]) for i, a, g in zip(d["ProjectID"], d["RouteAccuracy"], shapely.from_wkb(wkb)) if g is not None and not g.is_empty}


def published(legs, tol, digits):
    """Thin each leg; scraps under ~2 km go when a network has hundreds of them."""
    if len(legs) > 200:
        legs = [x for x in legs if sum(geo.km(a, b) for a, b in zip(x[1], x[1][1:])) >= 2]
    out = [[int(sea), geo.thin(xy, tol, digits)] for sea, xy in legs]
    return [x for x in out if x[1]]


def route_status(rows):
    """One status for the drawn line: the trunk rows' shared one, else mixed."""
    s = {r["status"] for r in rows}
    return s.pop() if len(s) == 1 else "mixed"


def build_route(spec, by_id, shapes):
    missing = [i for i in spec["ids"] if i not in by_id]
    if missing:
        raise SystemExit(f"{spec['key']}: not in GEM release (or cancelled): {missing}")
    rows = [by_id[i] for i in spec["ids"]]
    cap = [by_id[i] for i in spec["cap"]]
    drawn = [i for i in spec["ids"] if i in shapes]
    legs = [{"sea": bool(sea), "path": path, "id": i}
            for i in drawn for sea, path in published(shapes[i][0], *WORLD)]
    if not legs:
        return None
    accuracy = min((shapes[i][1] for i in drawn), key=ACC_ORDER.index)
    review = next((c["capacity_review"] for c in cap if c.get("capacity_review")), None)
    single = cap[0] if len(cap) == 1 and not review else {}
    countries = list(dict.fromkeys(i for r in rows for i in r["countries"]))
    d = {
        "key": spec["key"], "name_ko": spec["ko"], "name": rows[0]["name"], "fuel": spec["fuel"], "status": route_status(cap),
        "countries": countries, "gem_ids": spec["ids"], "accuracy": accuracy, "legs": legs,
        "undrawn_ids": [i for i in spec["ids"] if i not in shapes] or None,
        "has_sea": any(x["sea"] for x in legs), "boed": single.get("boed"), "bcm": single.get("bcm"),
        "capacity": [{k: c.get(k) for k in ("id", "segment", "capacity", "unit", "bcm", "status") if c.get(k) is not None} for c in cap],
        "start": min((c["start"] for c in cap if c.get("start")), default=None), "stop": max((c["stop"] for c in cap if c.get("stop")), default=None),
        "updated": max((r["updated"] for r in rows if r.get("updated")), default=None),
    }
    if review:
        d["capacity_review"] = review
    if spec["key"] in RISKS:
        d["risks"] = RISKS[spec["key"]]
    return {k: v for k, v in d.items() if v is not None}


def build(gas: Path, oil: Path, gas_gis: Path, oil_gis: Path, land_path: Path) -> tuple[dict, dict]:
    xwalk = json.loads(CROSSWALK.read_text(encoding="utf-8"))
    unknown, by_id, dropped = Counter(), {}, Counter()
    per_country = defaultdict(list)
    sources, shapes = {}, {}
    review = {}
    land = geo.Land(land_path)
    for kind, path, name, release, page in (
            ("gas", gas, "Global Gas Infrastructure Tracker", "October 2026", "https://globalenergymonitor.org/projects/global-gas-infrastructure-tracker/"),
            ("oil", oil, "Global Oil Infrastructure Tracker - Oil/NGL Pipelines", "June 2026", "https://globalenergymonitor.org/projects/global-oil-infrastructure-tracker/")):
        rows, legal = read_sheet(path)
        gis_path = gas_gis if kind == "gas" else oil_gis
        gis_ids, fixes, gis = read_gis(gis_path)
        if len(rows) != len(gis_ids) or gis_ids != {r["ProjectID"] for r in rows}:
            raise SystemExit(f"{gis_path.name}: workbook/GIS ProjectID mismatch")
        if f"{release} release" not in legal:
            raise SystemExit(f"{path.name}: release is not {release}; update the citation here")
        kept = 0
        for row in rows:
            row.update(fixes.get(row["ProjectID"], {}))
            if row["Status"] in DROPPED:
                dropped[f"{kind}:{row['Status']}"] += 1
                continue
            isos = countries_of(row, xwalk, unknown)
            d = compact(row, kind, isos)
            if d["id"] in by_id:
                raise SystemExit(f"duplicate ProjectID {d['id']}")
            by_id[d["id"]] = d
            pid = d["id"]
            g, acc = gis.get(pid, (None, None))
            if acc:
                d["accuracy"] = acc
            # GOIT June and GGIT October use different names for endpoint-only lines.
            if g is None:
                review[pid] = "missing"
            elif acc == "very_low" or (kind == "oil" and acc == "low"):
                review[pid] = "schematic"
            else:
                shapes[pid] = (geo.legs(g, None if pid in ONSHORE else land), acc)
                drawn_km = sum(geo.km(p, q) for xy in geo.lines_of(g) for p, q in zip(xy, xy[1:]))
                # The line and the stated length disagree badly: say so, keep both.
                if d.get("km", 0) >= 50 and not 1 / 3 <= drawn_km / d["km"] <= 3:
                    d["shape_km"] = round(drawn_km)
            for iso in isos:
                per_country[iso].append(d)
            kept += 1
        sources[kind] = {"dataset": name, "publisher": "Global Energy Monitor", "release": release, "url": page, "license": "CC BY 4.0",
                         "license_url": "https://creativecommons.org/licenses/by/4.0/", "citation": f"Global Energy Monitor, {name}, {release} release.",
                         "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "rows": len(rows), "rows_used": kept,
                         "gis_file": gis_path.name, "gis_sha256": hashlib.sha256(gis_path.read_bytes()).hexdigest()}
    if unknown:
        raise SystemExit(f"country names with no ISO3: {dict(unknown)}")
    monitor_index = json.loads(CROSSWALK.with_name("index.json").read_text(encoding="utf-8"))
    missing = sorted(set(per_country) - set(monitor_index))
    if missing:
        raise SystemExit(f"Countries missing from resource monitor index: {missing}")
    routes = [r for spec in ROUTES if (r := build_route(spec, by_id, shapes))]
    for pid, reason in review.items():
        by_id[pid]["route_review"] = reason
    drawn = defaultdict(list)
    for r in routes:
        for i in r["gem_ids"]:
            if i in review:
                continue
            drawn[i].append(r["key"])
    order = {"operating": 0, "construction": 1, "idle": 2, "mothballed": 3, "proposed": 4, "mixed": 5, "retired": 6}
    shards = {}
    fine = {i: published(legs, *COUNTRY) for i, (legs, _) in shapes.items()}
    others = [{**d, "legs": published(shapes[i][0], *WORLD)} for i, d in by_id.items()
              if i in shapes and i not in drawn and d["status"] != "retired" and (len(d["countries"]) > 1 or (d.get("boed") or 0) >= WORLD_BOED)]
    others = sorted((o for o in others if o["legs"]), key=lambda r: r["id"])
    for iso, rows in sorted(per_country.items()):
        rows = [{**r, **({"route": drawn[r["id"]][0]} if r["id"] in drawn else {}),
                 **({"legs": fine[r["id"]]} if fine.get(r["id"]) else {})} for r in rows]
        shards[iso] = sorted(rows, key=lambda r: (order[r["status"]], -(r.get("boed") or 0), r["name"], r["id"]))
    top = {
        "schema_version": "pipelines_v1", "risk_as_of": AS_OF, "sources": sources,
        "note_ko": "노선은 GEM이 제공한 형상이며 정확도가 노선마다 다릅니다. 정확도가 낮은 노선은 실제 매설 위치와 크게 다를 수 있습니다. 용량은 설비 용량이며 실제 수송량이 아닙니다.",
        "changes_ko": "취소·보류 제외, 국가명 ISO3 변환, 노선 단순화 및 일부 2km 미만 조각 생략. 직선·모식도와 형상 누락은 목록 전용. 해저 구간은 Natural Earth 1:10m 육지 밖을 지나는 구간을 계산한 추정이며 출처의 구분이 아님. 용량은 구간별 원본 기준.",
        "route_review": dict(sorted(review.items())),
        "dropped": dict(sorted(dropped.items())), "country_counts": {iso: dict(sorted(Counter("gas" if r["fuel"] == "gas" else "oil" for r in rows).items())) for iso, rows in shards.items()},
        "shape_review": sorted(i for i, d in by_id.items() if "shape_km" in d),
        "sea_basis": "estimate",
        "land_source": {"dataset": "Natural Earth 1:10m land", "license": "Public domain", "url": "https://www.naturalearthdata.com/"},
        "geometry_counts": {iso: sum("legs" in r for r in rows) for iso, rows in shards.items()},
        "routes": routes, "others": others,
    }
    return top, shards


def dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gas", type=Path, required=True)
    ap.add_argument("--oil", type=Path, required=True)
    ap.add_argument("--gas-gis", type=Path, required=True)
    ap.add_argument("--oil-gis", type=Path, required=True)
    ap.add_argument("--land", type=Path, required=True, help="Natural Earth 1:10m land as GeoJSON (npm world-atlas 2.0.2 land-10m)")
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    top, shards = build(a.gas, a.oil, a.gas_gis, a.oil_gis, a.land)
    dump(a.out / "routes_v1.json", top)
    for old in (a.out / "countries").glob("*.json"):
        if old.stem not in shards:
            old.unlink()
    for iso, rows in shards.items():
        dump(a.out / "countries" / f"{iso}.json", rows)
    print(f"{len(top['routes'])} routes, {len(top['others'])} others, {len(shards)} countries, {sum(s['rows_used'] for s in top['sources'].values())} rows")


if __name__ == "__main__":
    main()
