"""Sea lanes between intra-Asian representative ports, and the corridors each crosses.

Geography only, so it is generated once and checked in
(``public/data/intra_asia_lanes_v1.json``), not fetched nightly:

    python -m shipping_capacity.intra_asia_lanes   # needs `searoute`

Each economy is one representative container port, so a lane is the typical
path, not every port pair (Shenzhen -> Vietnam does not cross the Taiwan Strait
while Shanghai -> Vietnam does). The trade-mix collector sums country-pair
container trade over these lanes into corridor exposure.
"""

from __future__ import annotations

import argparse
import json
import math
from itertools import combinations
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "intra_asia_lanes.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "intra_asia_lanes_v1.json"
SCHEMA_VERSION = "intra_asia_lanes_v1"
SIMPLIFY_DEG = 0.12
DENSIFY_DEG = 0.2


def _perpendicular(p: list[float], a: list[float], b: list[float]) -> float:
    (x, y), (x1, y1), (x2, y2) = p, a, b
    dx, dy = x2 - x1, y2 - y1
    if dx == dy == 0:
        return math.hypot(x - x1, y - y1)
    t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))


def simplify(points: list[list[float]], tolerance: float = SIMPLIFY_DEG) -> list[list[float]]:
    """Douglas-Peucker in degrees; keeps both ends."""

    if len(points) < 3:
        return points
    index, worst = 0, 0.0
    for i in range(1, len(points) - 1):
        distance = _perpendicular(points[i], points[0], points[-1])
        if distance > worst:
            index, worst = i, distance
    if worst <= tolerance:
        return [points[0], points[-1]]
    return simplify(points[: index + 1], tolerance)[:-1] + simplify(points[index:], tolerance)


def unwrap(points: list[list[float]]) -> list[list[float]]:
    """Keep longitude continuous (no 360-degree jumps) so a Pacific crossing is
    not interpolated the long way round the globe."""

    out = [list(points[0])]
    for lon, lat in points[1:]:
        prev = out[-1][0]
        while lon - prev > 180:
            lon -= 360
        while lon - prev < -180:
            lon += 360
        out.append([lon, lat])
    return out


def densify(points: list[list[float]], step: float = DENSIFY_DEG) -> list[list[float]]:
    out = [points[0]]
    for a, b in zip(points, points[1:]):
        n = max(1, math.ceil(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
        out += [[a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n] for k in range(1, n + 1)]
    return out


def corridors_crossed(path: list[list[float]], corridors: list[dict[str, Any]]) -> list[str]:
    """Corridor ids whose box the (densified) path enters, in path order."""

    order: dict[str, int] = {}
    for i, (lon, lat) in enumerate(densify(unwrap(path))):
        lon = (lon + 180.0) % 360.0 - 180.0  # searoute runs past 180 on Pacific crossings
        for corridor in corridors:
            if any(w <= lon <= e and s <= lat <= n for w, s, e, n in corridor["bboxes"]):
                order.setdefault(corridor["id"], i)
    return sorted(order, key=order.get)


def inside_exit(a: dict[str, Any], b: dict[str, Any], corridor: dict[str, Any], route: Any, extra: dict[str, Any]) -> dict[str, Any]:
    """A milder closure for a port inside the corridor: only the far end shut.

    With ``closure_detour.inside_exit`` (Malacca: the Singapore Strait end
    closed, the Andaman end open), the inside port sails out the open end to
    the exit waypoint, then on with the passage restricted. Returns
    {"inside_exit": {...}} or nothing (no exit configured, or both ends inside).
    """

    exit_ = (corridor.get("closure_detour") or {}).get("inside_exit")
    inside = [p for p in (a, b) if corridors_crossed([p["coordinates"], p["coordinates"]], [corridor])]
    if not exit_ or len(inside) != 1:
        return {}
    port, other = (a, b) if inside[0] is a else (b, a)
    closed = sorted(set(extra.get("restrictions", ["northwest"])) | set(corridor["closure_detour"].get("restrictions", [])))
    legs = [route(port["coordinates"], exit_["waypoint"], units="naut", **extra),
            route(exit_["waypoint"], other["coordinates"], units="naut", **{**extra, "restrictions": closed})]
    length = round(sum(float(leg["properties"]["length"]) for leg in legs))
    direct = round(float(route(a["coordinates"], b["coordinates"], units="naut", **extra)["properties"]["length"]))
    return {"inside_exit": {"distance_nm": length, "extra_nm": max(0, length - direct)}}


def closure_detours(a: dict[str, Any], b: dict[str, Any], distance: int, crossed: list[str],
                    corridors: list[dict[str, Any]], route: Any, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    """If a crossed corridor closes: the path via its detour waypoint, if that avoids it.

    A port inside the corridor (Port Klang in Malacca) has no detour that
    avoids it; such a lane is marked no_alternative rather than given a route.
    """

    out: dict[str, Any] = {}
    for corridor in corridors:
        detour = corridor.get("closure_detour")
        if not detour or corridor["id"] not in crossed:
            continue
        extra = extra or {}
        if detour.get("no_alternative"):
            out[corridor["id"]] = {"no_alternative": True}
            continue
        if detour.get("restrictions"):
            # A searoute passage (suez, panama, malacca, babalmandab, gibraltar):
            # route around it with it closed, rather than through a waypoint.
            closed = sorted(set(extra.get("restrictions", ["northwest"])) | set(detour["restrictions"]))
            legs = [route(a["coordinates"], b["coordinates"], units="naut", **{**extra, "restrictions": closed})]
            if not float(legs[0]["properties"]["length"]) and "panama" in closed and corridor["id"] != "panama":
                # searoute answers 0 when it finds no way: a port at the canal itself needs Panama open.
                legs = [route(a["coordinates"], b["coordinates"], units="naut", **{**extra, "restrictions": [r for r in closed if r != "panama"]})]
            if not float(legs[0]["properties"]["length"]):
                out[corridor["id"]] = {"no_alternative": True, **inside_exit(a, b, corridor, route, extra)}
                continue
        else:
            legs = [route(a["coordinates"], detour["waypoint"], units="naut", **extra), route(detour["waypoint"], b["coordinates"], units="naut", **extra)]
        path = [list(a["coordinates"])] + [[float(x), float(y)] for leg in legs for x, y in leg["geometry"]["coordinates"]] + [list(b["coordinates"])]
        if corridor["id"] in corridors_crossed(path, corridors):
            out[corridor["id"]] = {"no_alternative": True, **inside_exit(a, b, corridor, route, extra)}
            continue
        length = round(sum(float(leg["properties"]["length"]) for leg in legs))
        out[corridor["id"]] = {"no_alternative": False, "distance_nm": length, "extra_nm": max(0, length - distance)}
    return out


def toll_free_extra(a: dict[str, Any], b: dict[str, Any], lane: dict[str, Any], route: Any, extra: dict[str, Any], rule: dict[str, Any] | None) -> int | None:
    """Extra miles of the way that uses no toll canal at all; None when there is none (or none is used)."""

    if not rule or not set(rule["passages"]) & set(lane["corridors"]):
        return None
    shut = sorted(set(extra.get("restrictions", [])) | set(rule["passages"]))
    length = round(float(route(a["coordinates"], b["coordinates"], units="naut", **{**extra, "restrictions": shut})["properties"]["length"]))
    return max(0, length - lane["distance_nm"]) if length else None


def toll_restrictions(lane: dict[str, Any], rule: dict[str, Any] | None) -> set[str]:
    """The canals to close on a lane where they are not worth their toll.

    ``rule`` = {"passages": [...], "max_extra": share}: when sailing with no canal at all is at
    most that much longer, ships do. Guinea bauxite to China goes by the Cape, not Suez (197 nm
    shorter). Swapping one canal for another saves no toll, so all are closed together."""

    extra = lane.get("toll_free_extra_nm")
    return set(rule["passages"]) if rule and extra is not None and extra <= rule["max_extra"] * lane["distance_nm"] else set()


def build(config: dict[str, Any], route: Any) -> dict[str, Any]:
    ports = config["ports"]
    extra = {"restrictions": config["searoute_restrictions"]} if config.get("searoute_restrictions") else {}
    overland_pairs = {frozenset((o["a"], o["b"])) for o in config.get("overland", [])}
    lanes = []
    for a, b in combinations(ports, 2):
        overland = frozenset((a["node"], b["node"])) in overland_pairs
        used = extra
        while True:
            feature = route(a["coordinates"], b["coordinates"], units="naut", **used)
            raw = [[float(x), float(y)] for x, y in feature["geometry"]["coordinates"]]
            # Pin the ends to the configured ports (searoute snaps to its network).
            raw = unwrap([list(a["coordinates"])] + raw + [list(b["coordinates"])])
            crossed = [] if overland else corridors_crossed(raw, config["corridors"])
            distance = round(float(feature["properties"]["length"]))
            detours = closure_detours(a, b, distance, crossed, config["corridors"], route, used)
            found = {"corridors": crossed, "distance_nm": distance}
            shut = toll_restrictions({**found, "toll_free_extra_nm": None if overland else toll_free_extra(a, b, found, route, used, config.get("toll_avoid"))}, config.get("toll_avoid"))
            if shut <= set(used.get("restrictions", [])):
                break
            used = {"restrictions": sorted(set(used.get("restrictions", [])) | shut)}
        # Global lanes are drawn at world scale: a coarser tolerance and 1-decimal
        # coordinates keep 500 lanes small.
        tolerance, digits = config.get("simplify_deg", SIMPLIFY_DEG), config.get("coordinate_digits", 2)
        path = [[round(x, digits), round(y, digits)] for x, y in simplify(raw, tolerance)]
        lanes.append({
            "a": a["node"],
            "b": b["node"],
            "distance_nm": distance,
            "overland": overland,
            # Overland trade is not on any sea corridor.
            "corridors": crossed,
            "closure_detours": detours,
            "path": path,
        })
    return {
        "schema_version": config.get("schema_version", SCHEMA_VERSION),
        "method": "searoute shortest sea path between representative ports; Douglas-Peucker simplified",
        "ports": ports,
        "corridors": config["corridors"],
        "overland": config.get("overland", []),
        "lanes": lanes,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)  # global lanes use their own
    args = parser.parse_args(argv)
    import searoute  # only needed to regenerate

    payload = build(json.loads(args.config.read_text(encoding="utf-8")), searoute.searoute)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {args.output}: {len(payload['lanes'])} lanes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
