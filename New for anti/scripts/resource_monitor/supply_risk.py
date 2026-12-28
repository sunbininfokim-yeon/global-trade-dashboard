#!/usr/bin/env python3
"""Energy mix, import origins and straits per country for the resource monitor.

Joins two things that are already published here with one download:

  public/data/bulk_trade_mix_v1.json + bulk_lanes_v1.json
      UN Comtrade annual tonnes per country pair, laid on modelled sea lanes
  Our World in Data energy CSV
      energy mix (Energy Institute) and electricity mix (Ember)

and writes public/data/resource_supply_v1.json, small enough to open with a
country. Shares are of reported imports, never of consumption. A strait share is
the part of those imports whose modelled lane passes it, not observed transits.

    python supply_risk.py owid-energy-data.csv
    python supply_risk.py --download
"""
import csv
import io
import json
import sys
import urllib.request
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "public/data"
OUT = DATA / "resource_supply_v1.json"
OWID = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
SEGMENTS = ("crude", "products", "lng", "lpg", "coal", "iron_ore", "bauxite")
PARTS = ("oil", "gas", "coal", "nuclear", "hydro", "wind", "solar", "biofuel", "other")
# The open-ocean route round Africa is not a strait that can be shut.
NOT_A_STRAIT = {"cape_good_hope"}
TWH_PER_T = {"crude": 41.868 / 3.6 / 1e6, "products": 43.0 / 3.6 / 1e6}
# Below this part of what the country must have bought abroad, the reported
# trade is missing a large supplier (Turkey does not publish Russian crude).
GAP = 0.7


def number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return None


def mix(rows, kind):
    """Latest year with the main shares present, or None."""
    names = {p: f"{p}_share_{kind}" for p in PARTS if p != "other"}
    names["other"] = "other_renewables_share_elec_exc_biofuel" if kind == "elec" else "other_renewables_share_energy"
    for row in reversed(rows):
        parts = {p: number(row.get(c)) for p, c in names.items()}
        if any(parts[p] is None for p in ("oil", "gas", "coal", "nuclear", "hydro")):
            continue
        total = number(row.get("primary_energy_consumption" if kind == "energy" else "electricity_generation"))
        parts = {p: round(v, 2) for p, v in parts.items() if v}
        if not 97 <= sum(parts.values()) <= 103:
            continue
        return {"year": int(row["year"]), "twh": total, "parts": parts}
    return None


def balance(rows):
    out = {}
    for fuel in ("oil", "gas", "coal"):
        for row in reversed(rows):
            use, make = number(row.get(f"{fuel}_consumption")), number(row.get(f"{fuel}_production"))
            if use is not None:
                out[fuel] = {"year": int(row["year"]), "use": round(use, 1), "make": None if make is None else round(make, 1)}
                break
    return out


def straits(pair, lanes):
    """Corridor -> tonnes for one country pair, following its port split."""
    out = {}
    split = [(m.get("lane"), m.get("sea_t") or 0) for m in pair.get("mix") or []] or [(pair.get("lane"), pair.get("sea_t") or 0)]
    for key, tonnes in split:
        for corridor in lanes.get(key) or []:
            if corridor not in NOT_A_STRAIT:
                out[corridor] = out.get(corridor, 0) + tonnes
    return out


def imports(pairs, lanes):
    total = sum(p["t"] for p in pairs)
    via, origins = {}, []
    for p in sorted(pairs, key=lambda x: -x["t"]):
        passed = straits(p, lanes)
        for corridor, tonnes in passed.items():
            via[corridor] = via.get(corridor, 0) + tonnes
        origins.append({"iso": p["origin"], "t": p["t"], "pct": round(p["t"] / total * 100, 1), "year": int(p["year"]),
                        "via": sorted(c for c, t in passed.items() if t >= p["t"] * 0.5)})
    return {"t": total, "years": sorted({int(p["year"]) for p in pairs}), "from": origins,
            "via": {c: round(min(100, t / total * 100), 1) for c, t in sorted(via.items(), key=lambda x: -x[1]) if t / total >= 0.005},
            "not_sea_pct": round(sum(max(0, p["t"] - (p.get("sea_t") or 0)) for p in pairs) / total * 100, 1)}


def build(rows, trade, lane_file):
    owid = {}
    for row in rows:
        if len(row.get("iso_code") or "") == 3:
            owid.setdefault(row["iso_code"], []).append(row)
    for group in owid.values():
        group.sort(key=lambda r: int(r["year"]))
    lanes = {x["key"]: x.get("corridors") or [] for x in lane_file["lanes"]}
    bought = {}
    for p in trade["pairs"]:
        if p["segment"] in SEGMENTS and p["t"] > 0 and p["origin"] != p["destination"]:
            bought.setdefault(p["destination"], {}).setdefault(p["segment"], []).append(p)
    countries = {}
    for iso in sorted(set(owid) | set(bought)):
        entry = {}
        group = owid.get(iso, [])
        for key, kind in (("energy", "energy"), ("power", "elec")):
            value = mix(group, kind)
            if value:
                entry[key] = value
        if entry.get("energy"):
            entry["balance"] = balance(group)
        if iso in bought:
            entry["imports"] = {s: imports(bought[iso][s], lanes) for s in SEGMENTS if s in bought[iso]}
            oil = entry.get("balance", {}).get("oil")
            if oil and oil["use"] - (oil["make"] or 0) > 50:
                got = sum(entry["imports"][s]["t"] * k for s, k in TWH_PER_T.items() if s in entry["imports"])
                if got < (oil["use"] - (oil["make"] or 0)) * GAP:
                    for s in ("crude", "products"):
                        if s in entry["imports"]:
                            entry["imports"][s]["gap"] = True
        if entry:
            countries[iso] = entry
    return {
        "schema_version": "resource_supply_v1",
        "trade": {"name": "UN Comtrade (연간 순중량, 나라 쌍)", "url": trade["source"]["url"], "fetched_at": trade["fetched_at"], "note_ko": trade["boundary_ko"]},
        "energy": {"name": "Energy Institute Statistical Review of World Energy; Ember. Our World in Data 가공", "url": "https://github.com/owid/energy-data", "license": "CC BY 4.0 (Our World in Data), 원자료는 각 기관 조건"},
        "straits": {c["id"]: c["name_ko"] for c in lane_file["corridors"] if c["id"] not in NOT_A_STRAIT},
        "countries": countries,
    }


def main():
    if sys.argv[1:] == ["--download"]:
        with urllib.request.urlopen(OWID, timeout=120) as response:
            text = response.read().decode("utf-8")
    else:
        text = Path(sys.argv[1]).read_text(encoding="utf-8")
    read = lambda name: json.loads((DATA / name).read_text(encoding="utf-8"))
    data = build(list(csv.DictReader(io.StringIO(text))), read("bulk_trade_mix_v1.json"), read("bulk_lanes_v1.json"))
    c = data["countries"]
    if sum("power" in x for x in c.values()) < 150 or sum("imports" in x for x in c.values()) < 40:
        sys.exit("too few countries; keeping the previous file")
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print({k: sum(k in x for x in c.values()) for k in ("energy", "power", "imports")}, OUT.stat().st_size, "bytes",
          "gap:", [i for i, x in c.items() if any(s.get("gap") for s in x.get("imports", {}).values())])


if __name__ == "__main__":
    main()
