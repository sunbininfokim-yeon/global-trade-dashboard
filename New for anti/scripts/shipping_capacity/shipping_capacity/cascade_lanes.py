"""Representative lanes for the cascade map (geography only; checked in).

Drawn under the liner-capacity cascade: the Asia-Europe lanes via Suez and
via the Cape, the transpacific donor lane, and a handful of intra-Asia lanes.
Widths come from the engine's monthly cascade; these are only the paths.

    python -m shipping_capacity.cascade_lanes   # needs `searoute`
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from shipping_capacity.intra_asia_lanes import simplify

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "cascade_lanes_v1.json"
SCHEMA_VERSION = "cascade_lanes_v1"
PORTS = {
    "shanghai": ([121.90, 30.90], "상하이"),
    "singapore": ([103.82, 1.25], "싱가포르"),
    "busan": ([129.04, 35.08], "부산"),
    "tokyo": ([139.80, 35.55], "도쿄"),
    "kaohsiung": ([120.27, 22.58], "가오슝"),
    "cai_mep": ([107.03, 10.50], "까이멥"),
    "rotterdam": ([4.05, 51.95], "로테르담"),
    "genoa": ([8.90, 44.40], "제노바"),
    "los_angeles": ([-118.27, 33.73], "로스앤젤레스"),
}
LANES = [
    # (id, role, from, to, searoute restrictions)
    ("asia_north_europe_suez", "affected_normal", "shanghai", "rotterdam", ["northwest"]),
    ("asia_north_europe_cape", "affected_detour", "shanghai", "rotterdam", ["northwest", "suez", "babalmandab", "panama"]),
    ("asia_mediterranean_suez", "affected_normal", "shanghai", "genoa", ["northwest"]),
    ("asia_mediterranean_cape", "affected_detour", "shanghai", "genoa", ["northwest", "suez", "babalmandab", "panama"]),
    ("transpacific", "donor:transpacific", "shanghai", "los_angeles", ["northwest"]),
    ("intra_asia_korea_china", "donor:intra_asia", "busan", "shanghai", ["northwest"]),
    ("intra_asia_china_singapore", "donor:intra_asia", "shanghai", "singapore", ["northwest"]),
    ("intra_asia_japan_kaohsiung", "donor:intra_asia", "tokyo", "kaohsiung", ["northwest"]),
    ("intra_asia_vietnam_singapore", "donor:intra_asia", "cai_mep", "singapore", ["northwest"]),
]


def unwrap(points: list[list[float]]) -> list[list[float]]:
    """Keep longitude continuous across the antimeridian (transpacific runs east)."""

    out = [points[0]]
    for lon, lat in points[1:]:
        prev = out[-1][0]
        while lon - prev > 180:
            lon -= 360
        while lon - prev < -180:
            lon += 360
        out.append([lon, lat])
    return out


def build(route: Any) -> dict[str, Any]:
    lanes = []
    for lane_id, role, a, b, restrictions in LANES:
        (pa, _), (pb, _) = PORTS[a], PORTS[b]
        feature = route(pa, pb, units="naut", restrictions=restrictions)
        raw = unwrap([list(pa)] + [[float(x), float(y)] for x, y in feature["geometry"]["coordinates"]] + [list(pb)])
        if role.startswith("donor:transpacific"):
            # Draw Asia -> America eastward over the Pacific (lon > 180).
            raw = [[lon + 360 if lon < 0 else lon, lat] for lon, lat in raw]
        lanes.append({
            "id": lane_id,
            "role": role,
            "from": a,
            "to": b,
            "distance_nm": round(float(feature["properties"]["length"])),
            "path": [[round(x, 2), round(y, 2)] for x, y in simplify(raw, 0.25)],
        })
    return {
        "schema_version": SCHEMA_VERSION,
        "method": "searoute shortest sea path; Cape lanes with Suez, Bab el-Mandeb and Panama closed (else Rotterdam goes via Panama)",
        "ports": [{"id": k, "name_ko": v[1], "coordinates": v[0]} for k, v in PORTS.items()],
        "lanes": lanes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    import searoute

    payload = build(searoute.searoute)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {args.output}: {len(payload['lanes'])} lanes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
