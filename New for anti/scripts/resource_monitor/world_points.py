"""One light file per commodity with every mapped facility, for the world map.

The country files (18 MB together) are read when a country is opened. The world
map needs only where things are and what they are, so this writes
public/data/resource_monitor/points/<commodity>.json (and power.json) from them.
Run it after any change to resource_monitor/countries or power_plants; the test
compares the two and fails if this was forgotten.
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "public/data"
OUT = DATA / "resource_monitor/points"
# The same rule as MAPPABLE in resource-monitor.js: a point the country map does not trust is not drawn here either.
MAPPABLE = {"ok", "near_border", "offshore_ok"}


def rows():
    """commodity file -> [id, name, iso3, lon, lat, type, oil/gas mark]"""
    out = defaultdict(list)
    for path in sorted((DATA / "resource_monitor/countries").glob("*.json")):
        for f in json.loads(path.read_text(encoding="utf-8")):
            p = f.get("location") or {}
            if p.get("lon") is None or p.get("lat") is None or f.get("geo_check") not in MAPPABLE:
                continue
            head = [f["id"], f["name"], f["country_iso3"], round(p["lon"], 3), round(p["lat"], 3), f["facility_type"]]
            goods = set(f["commodities"])
            fuels = goods & {"oil", "gas"}
            if fuels:
                out["oil_gas"].append(head + ["".join(sorted(x[0] for x in fuels))])  # "g", "o" or "go"
            for c in goods - fuels:
                out[c].append(head)
    return out


def power():
    out = []
    for path in sorted((DATA / "power_plants/countries").glob("*.json")):
        for p in json.loads(path.read_text(encoding="utf-8")):
            if p.get("geo_check") == "mismatch":
                continue
            by = defaultdict(float)
            for u in p["units"]:
                by[u["category"]] += u.get("mw") or 0
            out.append([p["id"], p["name"], path.stem, round(p["lon"], 3), round(p["lat"], 3), max(by, key=by.get), round(sum(by.values()))])
    return out


def build():
    return {**{k: v for k, v in rows().items()}, "power": power()}


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    made = build()
    for old in OUT.glob("*.json"):
        if old.stem not in made:
            old.unlink()
    for key, list_ in made.items():
        (OUT / f"{key}.json").write_text(json.dumps(list_, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(key, len(list_), (OUT / f"{key}.json").stat().st_size)
