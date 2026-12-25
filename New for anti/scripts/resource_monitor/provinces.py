#!/usr/bin/env python3
"""Province (admin-1) borders for the resource monitor's country view.

Source: Natural Earth 10m admin-1 (public domain), names in Korean where the
source has them. One file per country in public/data/resource_provinces/:

  lines     internal borders only; the coast and the national border are left to
            the base map, which is drawn from another scale and would not match
  features  thin polygons for the hover label and for counting facilities

public/data/admin1/ is a separate set, at full detail, for the climate screen.

    python provinces.py ne_10m_admin_1_states_provinces.geojson
"""
import json
import sys
from pathlib import Path

import shapely
from shapely.geometry import mapping, shape

OUT = Path(__file__).resolve().parents[2] / "public/data/resource_provinces"
TOLERANCE = 0.02
# Natural Earth's own country codes -> ISO3.
CODES = {"KOS": "XKX", "PSX": "PSE", "SAH": "ESH", "SDS": "SSD", "SOL": "SOM", "CYN": "CYP", "KAB": "KAZ"}
OVERSEAS = {"GF": "GUF", "RE": "REU", "GP": "GLP", "MQ": "MTQ", "YT": "MYT"}


def country(props):
    # The source files Crimea and Sevastopol under Russia; their ISO 3166-2
    # codes, like the UN's position, are Ukrainian.
    if str(props.get("iso_3166_2") or "").startswith("UA-"):
        return "UKR"
    code = props["adm0_a3"]
    if code == "FRA":
        return OVERSEAS.get(str(props.get("iso_3166_2") or "")[3:], "FRA")
    return CODES.get(code, code)


def rounded(node):
    if isinstance(node, (list, tuple)):
        return [rounded(x) for x in node]
    return round(node, 3)


def geometry(value):
    raw = mapping(value)
    return {"type": raw["type"], "coordinates": rounded(raw["coordinates"])}


def lines_only(value):
    parts = [p for p in shapely.get_parts(value) if p.geom_type == "LineString"]
    return shapely.line_merge(shapely.MultiLineString(parts)) if parts else None


def build(rows):
    shapes = [shapely.make_valid(shape(r["geometry"])) for r in rows]
    # Coverage simplification moves a shared border once, so neighbours still meet.
    shapes = list(shapely.coverage_simplify(shapes, TOLERANCE))
    borders = []
    tree = shapely.STRtree(shapes)
    for i, one in enumerate(shapes):
        for j in tree.query(one, predicate="intersects"):
            if j > i:
                shared = lines_only(shapely.intersection(one.boundary, shapes[j].boundary))
                if shared is not None and not shared.is_empty:
                    borders.extend(p for p in shapely.get_parts(shared))
    lines = shapely.line_merge(shapely.MultiLineString(borders)) if borders else None
    features = []
    for row, one in zip(rows, shapes):
        if one.is_empty:
            continue
        p = row["properties"]
        features.append({"type": "Feature",
                         "properties": {"name": p.get("name"), "name_ko": p.get("name_ko"), "code": p.get("iso_3166_2")},
                         "geometry": geometry(one)})
    return {"lines": geometry(lines) if lines is not None else None, "features": features}


def main():
    source = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    known = set(json.loads((OUT.parent / "resource_monitor/index.json").read_text(encoding="utf-8")))
    rows = {}
    for f in source["features"]:
        if f["geometry"] and f["properties"].get("name"):
            iso = country(f["properties"])
            if iso in known:
                rows.setdefault(iso, []).append(f)
    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    for iso, group in sorted(rows.items()):
        # One province is the whole country: nothing to draw inside it.
        if len(group) < 2:
            continue
        text = json.dumps(build(group), ensure_ascii=False, separators=(",", ":")) + "\n"
        (OUT / f"{iso}.json").write_text(text, encoding="utf-8")
        total += len(text.encode())
    index = sorted(p.stem for p in OUT.glob("*.json") if p.stem != "index")
    (OUT / "index.json").write_text(json.dumps(index, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(index), "countries", total, "bytes; without:", sorted(known - set(index)))


if __name__ == "__main__":
    main()
