#!/usr/bin/env python3
"""Track lines from OpenStreetMap for the Chinese coal railways Natural Earth lacks.

OpenStreetMap is under the ODbL. What is taken from it is a derived database,
so it stays in a file of its own, china_osm_tracks_v1.json, offered under the
same licence and carrying the attribution. Owners and articles are not in it
and it is not merged into asia_oceania_v1.json: the page joins the two by route
key. Do not copy its lines into another file.

Source: HOT's export "Railways of China" on the Humanitarian Data Exchange.

    python rail_osm.py --zip hotosm_chn_railways_osm_geojson.zip
"""
import argparse
import hashlib
import heapq
import json
import math
import zipfile
from collections import defaultdict
from pathlib import Path

from shapely.geometry import LineString

from rail_africa import port_label, write
from rail_regions import ASIA_OCEANIA
from rail_russia import DATA, GAP_KM, component, km, length, shortest, trim

BUNDLE, OUT = "asia_oceania_v1.json", "china_osm_tracks_v1.json"
SOURCE = {
    "dataset": "OpenStreetMap (HOT export: Railways of China)", "release": "2026-10-10", "url": "https://data.humdata.org/dataset/hotosm_chn_railways",
    "attribution": "© OpenStreetMap contributors", "attribution_url": "https://www.openstreetmap.org/copyright",
    "license": "ODbL 1.0", "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
}
TOLERANCE = 0.003  # degrees
OFF_LINE = 6  # a kilometre off the named railway counts as this many
PULL = 10  # a kilometre short of the mine or port counts as this many on the track
MIN_SHARE = 0.85  # of the drawn line that must be the named railway itself
# Which named railways a route is made of. The rest only links mine and port to them.
LINES = {
    "chn-daqin": ("大秦",),
    "chn-shuohuang": ("神朔", "朔黄"),
    "chn-wari": ("瓦日",),
    "chn-tangbao": ("大准", "唐包", "迁曹", "曹妃甸港"),
    "chn-haoji": ("浩吉",),
}
# The export has a hole in the middle of the Daqin line. Natural Earth has the
# line west of it, so only the part from here to the port is taken: the page
# draws both, and the hole between them is reported.
EAST_OF = {"chn-daqin": 116.0}
PASSENGER = ("高速", "客专", "城际", "地铁", "轻轨", "号线")


def network(features, names, box):
    """Vertex graph where the named railways are cheap, and the edges that are theirs."""
    graph, own = defaultdict(dict), set()
    for f in features:
        p, name = f["properties"], f["properties"].get("name") or ""
        if p.get("railway") != "rail" or f["geometry"]["type"] != "LineString" or any(w in name for w in PASSENGER):
            continue
        pts = [tuple(c[:2]) for c in f["geometry"]["coordinates"]]
        if not (box[0] < pts[0][0] < box[2] and box[1] < pts[0][1] < box[3]):
            continue
        mine = any(n in name for n in names)
        for a, b in zip(pts, pts[1:]):
            if a != b:
                graph[a][b] = graph[b][a] = km(a, b) * (1 if mine else OFF_LINE)
                if mine:
                    own |= {(a, b), (b, a)}
    return graph, own


def leave(graph, line, at):
    """Where to leave the railway's own track for a mine or port: near it, but not by a long way round."""
    cost, heap = dict.fromkeys(line, 0), [(0, p) for p in line]
    heapq.heapify(heap)
    while heap:
        d, u = heapq.heappop(heap)
        if d <= cost[u]:
            for v, w in graph[u].items():
                if d + w < cost.get(v, math.inf):
                    cost[v] = d + w
                    heapq.heappush(heap, (d + w, v))
    best = min(cost, key=lambda p: cost[p] + PULL * km(p, at))
    return best, km(best, at)


def draw(features, route, names, east_of=None):
    """Path, gaps and the share on the named railway. With `east_of`, only the part beyond that longitude."""
    start_at, end_at = route["origin"]["at"], route["port"]["at"]
    xs, ys = zip(start_at, end_at)
    graph, own = network(features, names, (min(xs) - 1.5, min(ys) - 1.5, max(xs) + 1.5, max(ys) + 1.5))
    # The largest connected part that holds the railway: a mine's own siding may stand alone.
    left, main = {a for a, _ in own}, set()
    while left:
        part = component(graph, next(iter(left)))
        left -= part
        main = max(main, part, key=len)
    line = {a for a, _ in own if a in main}
    end, end_gap = leave(graph, line, end_at)
    if east_of:
        start = min((p for p in line if p[0] > east_of), key=lambda p: p[0])
        start_gap = km(start, route["path"][-1])
    else:
        start, start_gap = leave(graph, line, start_at)
    path = trim(shortest(graph, start, end))
    share = sum(km(a, b) for a, b in zip(path, path[1:]) if (a, b) in own) / length(path)
    begin = "노선 중간" if east_of else route["origin"]["name_ko"]
    gaps = [{"at": name, "km": round(gap), "ko": f"자료 없음. 직선거리 약 {round(gap)} km 구간이 원본 철로 자료에 없어 그리지 않았습니다."}
            for name, gap in ((begin, start_gap), (port_label(route["port"]["id"], route["port"]["name_ko"]), end_gap)) if gap > GAP_KM]
    if east_of:
        gaps = [g for g in route["gaps"] if g["at"] == route["origin"]["name_ko"]] + gaps
    return path, gaps, share


def build(features, routes):
    out = {}
    for key, names in LINES.items():
        path, gaps, share = draw(features, routes[key], names, EAST_OF.get(key))
        print(key, round(length(path)), "km", f"{share:.0%} on the named railway", [(g["at"], g["km"]) for g in gaps])
        if share < MIN_SHARE:
            raise SystemExit(f"{key}: too much of the line is some other railway")
        thin = LineString(path).simplify(TOLERANCE).coords
        out[key] = {"line_status": "partial" if gaps else "drawn", "km": round(length(path)), "gaps": gaps, "railways": list(names), "adds_to_line": key in EAST_OF, "path": [[round(x, 4), round(y, 4)] for x, y in thin]}
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", type=Path, required=True)
    raw = parser.parse_args().zip
    with zipfile.ZipFile(raw) as z:
        features = json.loads(z.read("railways.geojson"))["features"]
    routes = {r["key"]: r for r in json.loads((DATA / "resource_rail" / BUNDLE).read_text(encoding="utf-8"))["routes"]}
    assert set(LINES) <= {r["key"] for r in ASIA_OCEANIA}
    write(OUT, {
        "schema_version": "resource_rail_tracks_v1",
        "notice": "Contains information from OpenStreetMap, which is made available here under the Open Database License (ODbL) 1.0. © OpenStreetMap contributors.",
        "changes_ko": "이름이 있는 화물 철도의 선로를 이어 노선마다 한 줄로 만들고 점을 줄였습니다.",
        "source": SOURCE | {"sha256": hashlib.sha256(raw.read_bytes()).hexdigest()},
        "method_ko": "OpenStreetMap에서 해당 철도의 선로를 따라 탄광 근처와 항만 근처를 이은 길입니다. 여객 전용선은 쓰지 않았습니다.",
        "routes": build(features, routes),
    }, separators=(",", ":"))


if __name__ == "__main__":
    main()
