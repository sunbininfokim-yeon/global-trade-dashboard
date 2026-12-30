"""Korea's coal imports, port by port: every main loading port to every main discharge port.

The bulk map books a country's cargo to one representative port. For coal into Korea that hides
real spread (Hay Point is far nearer than Newcastle, Pohang nearer Vostochny than Taean), so this
builds the matrix: sea distance, the way round, and Korea's own customs tonnage per origin.

    python -m shipping_capacity.korea_coal          # needs searoute; reads the Comtrade cache
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from shipping_capacity import bulk_trade_mix as bulk
from shipping_capacity.intra_asia_lanes import corridors_crossed, simplify, unwrap

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "korea_coal.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "korea_coal_v1.json"


def imports_by_origin(config: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """partner m49 -> {year: tonnes}, from the importer's own customs reports."""

    out: dict[str, dict[str, float]] = {}
    for r in rows:
        if r["reporter"] == config["importer"]["m49"] and r["flow"] == "M" and r["hs"] == config["hs"]:
            by_year = out.setdefault(r["partner"], {})
            by_year[r["year"]] = by_year.get(r["year"], 0) + float(r["net_wgt_kg"] or 0) / 1000
    return out


def lane(a: dict[str, Any], b: dict[str, Any], shut: list[str], config: dict[str, Any], corridors: list[dict[str, Any]], route: Any) -> dict[str, Any] | None:
    feature = route(a["coordinates"], b["coordinates"], units="naut", restrictions=sorted(set(config["searoute_restrictions"]) | set(shut)))
    distance = round(float(feature["properties"]["length"]))
    if not distance:  # searoute's answer when it finds no way
        return None
    raw = unwrap([list(a["coordinates"])] + [[float(x), float(y)] for x, y in feature["geometry"]["coordinates"]] + [list(b["coordinates"])])
    digits = config["coordinate_digits"]
    return {"key": f"{a['id']}|{b['id']}" + (f"#{'+'.join(sorted(shut))}" if shut else ""), "a": a["id"], "b": b["id"], "distance_nm": distance,
            "corridors": corridors_crossed(raw, corridors), "path": [[round(x, digits), round(y, digits)] for x, y in simplify(raw, config["simplify_deg"])]}


def build(config: dict[str, Any], bulk_config: dict[str, Any], rows: list[dict[str, Any]], sizes: dict[str, Any] | None, route: Any, now: datetime) -> dict[str, Any]:
    corridors = bulk.corridors_config(bulk_config)
    by_name = {(p["iso3"], p["portname"]): p for p in (sizes or {}).get("ports", [])}
    tonnes = imports_by_origin(config, rows)
    years = sorted({y for v in tonnes.values() for y in v}, reverse=True)
    lanes, origins = [], []
    for o in config["origins"]:
        ports = []
        for p in o["ports"]:
            seen = by_name.get((o["iso3"], p.get("portwatch")))
            row = {k: p[k] for k in ("id", "name_ko", "coordinates", "class", "alt_class") if k in p}
            if seen and seen["portcalls_dry_bulk"]:
                row["observed"] = {"calls": seen["portcalls_dry_bulk"], "export_t": seen["export_dry_bulk"],
                                   "t_per_call": round((seen["export_dry_bulk"] + seen["import_dry_bulk"]) / seen["portcalls_dry_bulk"])}
            ports.append(row)
            for d in config["discharge"]:
                base = lane(p, d, [], config, corridors, route)
                if not base:
                    raise ValueError(f"no sea route {p['id']} -> {d['id']}")
                lanes.append(base)
                # Capesize ships do not fit Panama laden: their own way round.
                if p.get("alt_class") and "panama" in base["corridors"]:
                    round_ = lane(p, d, ["panama", "suez"], config, corridors, route)
                    if round_:
                        lanes.append(round_)
        origins.append({"iso3": o["iso3"], "name_ko": o["name_ko"], "color": o["color"], "import_t": {y: round(tonnes.get(o["m49"], {}).get(y, 0)) for y in years}, "ports": ports})
    total = {y: round(sum(v.get(y, 0) for v in tonnes.values())) for y in years}
    named = {o["m49"] for o in config["origins"]}
    return {
        "schema_version": "korea_coal_v1",
        "generated_at": now.isoformat(timespec="seconds"),
        "source": {"trade": "UN Comtrade — 한국 신고 수입, HS 2701 순중량", "distance": "searoute 바다 최단 경로", "ports": "IMF PortWatch (건화물 기항, 석탄 외 화물 포함)"},
        "years": years,
        "total_t": total,
        "other_t": {y: round(sum(v.get(y, 0) for k, v in tonnes.items() if k not in named)) for y in years},
        "discharge": [{k: d[k] for k in ("id", "name_ko", "note_ko", "coordinates")} for d in config["discharge"]],
        "origins": sorted(origins, key=lambda o: -o["import_t"][years[0]]),
        "lanes": lanes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    import searoute  # only needed to build

    load = lambda p: json.loads(p.read_text(encoding="utf-8"))
    payload = build(load(CONFIG_PATH), load(bulk.CONFIG_PATH), bulk.read_raw(), bulk._load(bulk.PORT_SIZES_PATH), searoute.searoute, datetime.now(timezone.utc))
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {args.output.name}: {len(payload['lanes'])} lanes", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
