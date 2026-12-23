#!/usr/bin/env python3
"""GEM gas/oil pipeline workbooks -> public/data/pipelines/.

    python3 build_pipelines.py --gas GGIT.xlsx --oil GOIT.xlsx

Writes routes_v1.json (schematic lines for the map + manifest) and
countries/<ISO3>.json (every non-cancelled GEM row touching that country, for
the list). The workbooks stay outside the repository; only their SHA-256 is
recorded. GEM's Excel has no geometry: see routes_src.py for what the lines are.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from risks_src import AS_OF, RISKS
from routes_src import CAPACITY_REVIEW, MANUAL, ROUTES

HERE = Path(__file__).resolve().parent
APP = HERE.parents[1]
OUT = APP / "public/data/pipelines"
CROSSWALK = APP / "public/data/resource_monitor/country_crosswalk.json"

STATUS = {"operating": "operating", "construction": "construction", "proposed": "proposed", "idle": "idle", "idled": "idle",
          "mothballed": "mothballed", "retired": "retired", "mixed status": "mixed"}
DROPPED = {"cancelled", "shelved"}
STOPPED = {"idle", "mothballed", "retired"}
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
    return {k: v for k, v in d.items() if v is not None}


def resolve(p, places):
    if isinstance(p, str):
        if p in MANUAL:
            return MANUAL[p], True
        q = places[p]
        return [q["lon"], q["lat"]], False
    return list(p), True


def legs_of(legs, places):
    """Consecutive legs share their joint so sea/land pieces meet."""
    out, last, manual = [], None, 0
    for kind, pts in legs:
        xy = []
        for p in pts:
            c, by_hand = resolve(p, places)
            manual += by_hand
            xy.append(c)
        path = ([last] if last else []) + xy
        if len(path) < 2:
            raise ValueError("a leg needs two points")
        out.append({"sea": kind == "sea", "path": path})
        last = path[-1]
    return out, manual


def route_status(rows):
    """One status for the drawn line: the trunk rows' shared one, else mixed."""
    s = {r["status"] for r in rows}
    return s.pop() if len(s) == 1 else "mixed"


def build_route(spec, by_id, places):
    missing = [i for i in spec["ids"] if i not in by_id]
    if missing:
        raise SystemExit(f"{spec['key']}: not in GEM release (or cancelled): {missing}")
    rows = [by_id[i] for i in spec["ids"]]
    cap = [by_id[i] for i in spec["cap"]]
    legs, manual = legs_of(spec["legs"], places)
    for extra in spec.get("extra", []):
        more, m = legs_of([extra], places)
        legs += more
        manual += m
    review = next((c["capacity_review"] for c in cap if c.get("capacity_review")), None)
    # Adding is only for parallel lines of one section, all with a value.
    boed = [c.get("boed") for c in cap]
    total = round(sum(boed)) if boed and all(b is not None for b in boed) else None
    bcm = [c.get("bcm") for c in cap]
    countries = list(dict.fromkeys(i for r in rows for i in r["countries"]) | dict.fromkeys(spec.get("also", [])))
    d = {
        "key": spec["key"], "name_ko": spec["ko"], "name": rows[0]["name"], "fuel": spec["fuel"], "status": route_status(cap),
        "countries": countries, "gem_ids": spec["ids"], "geometry": "schematic", "legs": legs, "hand_points": manual,
        "has_sea": any(x["sea"] for x in legs), "boed": None if review else total,
        "capacity": [{k: c.get(k) for k in ("id", "segment", "capacity", "unit", "bcm", "status") if c.get(k) is not None} for c in cap],
        "start": min((c["start"] for c in cap if c.get("start")), default=None), "stop": max((c["stop"] for c in cap if c.get("stop")), default=None),
        "updated": max((r["updated"] for r in rows if r.get("updated")), default=None),
    }
    if spec["fuel"] == "gas" and all(b is not None for b in bcm) and not review:
        d["bcm"] = round(sum(bcm), 2)
    if review:
        d["capacity_review"] = review
    if spec["key"] in RISKS:
        d["risks"] = RISKS[spec["key"]]
    return {k: v for k, v in d.items() if v is not None}


def build(gas: Path, oil: Path) -> tuple[dict, dict]:
    xwalk = json.loads(CROSSWALK.read_text(encoding="utf-8"))
    places = json.loads((HERE / "places.json").read_text(encoding="utf-8"))
    unknown, by_id, dropped = Counter(), {}, Counter()
    per_country = defaultdict(list)
    sources = {}
    for kind, path, name, release, page in (
            ("gas", gas, "Global Gas Infrastructure Tracker", "October 2026", "https://globalenergymonitor.org/projects/global-gas-infrastructure-tracker/"),
            ("oil", oil, "Global Oil Infrastructure Tracker - Oil/NGL Pipelines", "June 2026", "https://globalenergymonitor.org/projects/global-oil-infrastructure-tracker/")):
        rows, legal = read_sheet(path)
        if f"{release} release" not in legal:
            raise SystemExit(f"{path.name}: release is not {release}; update the citation here")
        kept = 0
        for row in rows:
            if row["Status"] in DROPPED:
                dropped[f"{kind}:{row['Status']}"] += 1
                continue
            isos = countries_of(row, xwalk, unknown)
            d = compact(row, kind, isos)
            if d["id"] in by_id:
                raise SystemExit(f"duplicate ProjectID {d['id']}")
            by_id[d["id"]] = d
            for iso in isos:
                per_country[iso].append(d)
            kept += 1
        sources[kind] = {"dataset": name, "publisher": "Global Energy Monitor", "release": release, "url": page, "license": "CC BY 4.0",
                         "license_url": "https://creativecommons.org/licenses/by/4.0/", "citation": f"Global Energy Monitor, {name}, {release} release.",
                         "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "rows": len(rows), "rows_used": kept}
    if unknown:
        raise SystemExit(f"country names with no ISO3: {dict(unknown)}")
    routes = [build_route(s, by_id, places) for s in ROUTES]
    drawn = defaultdict(list)
    for r in routes:
        for i in r["gem_ids"]:
            drawn[i].append(r["key"])
    order = {"operating": 0, "construction": 1, "idle": 2, "mothballed": 3, "proposed": 4, "mixed": 5, "retired": 6}
    shards = {}
    for iso, rows in sorted(per_country.items()):
        rows = [{**r, "route": drawn[r["id"]][0]} if r["id"] in drawn else r for r in rows]
        shards[iso] = sorted(rows, key=lambda r: (order[r["status"]], -(r.get("boed") or 0), r["name"], r["id"]))
    top = {
        "schema_version": "pipelines_v1", "risk_as_of": AS_OF, "sources": sources, "places_source": {"dataset": "GeoNames", "license": "CC BY 4.0", "url": "https://www.geonames.org/"},
        "note_ko": "노선은 주요 경유지를 이은 개략 경로입니다. GEM 엑셀에는 노선 좌표가 없어 실제 매설 위치와 다릅니다. 용량은 설비 용량이며 실제 수송량이 아닙니다.",
        "changes_ko": "취소·보류 사업 제외, 국가명을 ISO3로 변환, 개략 경로를 직접 그림. 용량 합계는 같은 구간의 나란한 관만 더함.",
        "dropped": dict(sorted(dropped.items())), "country_counts": {iso: dict(sorted(Counter("gas" if r["fuel"] == "gas" else "oil" for r in rows).items())) for iso, rows in shards.items()},
        "routes": routes,
    }
    return top, shards


def dump(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--gas", type=Path, required=True)
    ap.add_argument("--oil", type=Path, required=True)
    ap.add_argument("--out", type=Path, default=OUT)
    a = ap.parse_args()
    top, shards = build(a.gas, a.oil)
    dump(a.out / "routes_v1.json", top)
    for old in (a.out / "countries").glob("*.json"):
        if old.stem not in shards:
            old.unlink()
    for iso, rows in shards.items():
        dump(a.out / "countries" / f"{iso}.json", rows)
    print(f"{len(top['routes'])} routes, {len(shards)} countries, {sum(s['rows_used'] for s in top['sources'].values())} rows")


if __name__ == "__main__":
    main()
