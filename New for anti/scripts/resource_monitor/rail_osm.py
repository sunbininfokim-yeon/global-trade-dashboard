#!/usr/bin/env python3
"""Track lines from OpenStreetMap for the coal railways Natural Earth lacks.

OpenStreetMap is under the ODbL. What is taken from it is a derived database,
so it stays in files of its own, <region>_osm_tracks_v1.json, offered under the
same licence and carrying the attribution. Owners and articles are not in it
and it is not merged into their files: the page joins the two by route
key. Do not copy its lines into another file.

Source: HOT's railway exports on the Humanitarian Data Exchange, one per country.

    python rail_osm.py china --zip hotosm_chn_railways_osm_geojson.zip
    python rail_osm.py russia --zip hotosm_rus_railways_osm_geojson.zip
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
from rail_russia import DATA, GAP_KM, component, km, length, nearest, shortest, trim

SOURCE = {
    "attribution": "© OpenStreetMap contributors", "attribution_url": "https://www.openstreetmap.org/copyright",
    "license": "ODbL 1.0", "license_url": "https://opendatacommons.org/licenses/odbl/1-0/",
}
TOLERANCE = 0.003  # degrees
OFF_LINE = 6  # a kilometre off the named railway counts as this many
PULL = 10  # a kilometre short of the mine or port counts as this many on the track
MIN_SHARE = 0.85  # of the drawn line that must be the named railway itself
# Which named railways a route is made of. The rest only links mine and port to them.
CHINA = {
    "chn-daqin": ("大秦",),
    "chn-shuohuang": ("神朔", "朔黄"),
    "chn-wari": ("瓦日",),
    "chn-tangbao": ("大准", "唐包", "迁曹", "曹妃甸港"),
    "chn-haoji": ("浩吉",),
}
RUSSIA = {
    "elga-okhotsk": ("Тихоокеанская железная дорога",),
    # Only the branch from the mine to the line already drawn from Natural Earth.
    "elga-vanino": None, "yakutia-vanino": None, "buryatia-vanino": None,
}
REGIONS = {  # the bundle whose routes these are, the lines, and what is said about the source
    "china": ("asia_oceania_v1.json", CHINA, {"dataset": "OpenStreetMap (HOT export: Railways of China)", "release": "2026-10-10", "url": "https://data.humdata.org/dataset/hotosm_chn_railways"}),
    "russia": ("russia_coal_v1.json", RUSSIA, {"dataset": "OpenStreetMap (HOT export: Railways of Russian Federation)", "release": "2026-10-18", "url": "https://data.humdata.org/dataset/hotosm_rus_railways"}),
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
    xs, ys = zip(start_at, end_at or start_at)
    pad = 1.5 if end_at else 8  # no port on record: the whole railway from the mine
    graph, own = network(features, names, (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad))
    # The largest connected part that holds the railway: a mine's own siding may stand alone.
    left, main = {a for a, _ in own}, set()
    while left:
        part = component(graph, next(iter(left)))
        left -= part
        main = max(main, part, key=len)
    line = {a for a, _ in own if a in main}
    if end_at:
        end, end_gap = leave(graph, line, end_at)
    else:  # the railway's own far end
        end, end_gap = max(line, key=lambda p: km(p, start_at)), 0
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


def branch(features, route):
    """From the mine along any goods track to the route's own line. Returns the
    path, the vertex of that line it joins, what is missing, and the change in length."""
    at, line = route["origin"]["at"], [tuple(p) for p in route["path"]]
    near = [i for i, p in enumerate(line) if km(p, at) < 400]
    box = (at[0] - 5, at[1] - 3, at[0] + 5, at[1] + 3)
    graph, _ = network(features, ("",), box)  # "" is in every name: all tracks count alike
    main = component(graph, nearest(graph, line[near[0]])[0])
    start, gap = nearest(main, at)
    cost, heap = {start: 0}, [(0, start)]
    while heap:
        d, u = heapq.heappop(heap)
        if d <= cost[u]:
            for v, w in graph[u].items():
                if d + w < cost.get(v, math.inf):
                    cost[v] = d + w
                    heapq.heappush(heap, (d + w, v))
    best = None
    for i in near:
        p, off = nearest(main, line[i])
        total = cost[p] + length(line[i:]) + PULL * off
        if off < GAP_KM and (best is None or total < best[0]):
            best = (total, i, p)
    _, i, end = best
    path = trim(shortest(graph, start, end)) + [line[i]]
    left = [g for g in route["gaps"] if g["at"] != route["origin"]["name_ko"]]
    if gap > GAP_KM:
        left.insert(0, {"at": route["origin"]["name_ko"], "km": round(gap), "ko": f"자료 없음. 직선거리 약 {round(gap)} km 구간이 원본 철로 자료에 없어 그리지 않았습니다."})
    return path, i, left, length(path) - length(line[:i + 1])


def build(features, routes, lines):
    out = {}
    for key, names in lines.items():
        if names is None:
            path, i, gaps, more = branch(features, routes[key])
            print(key, round(length(path)), "km of branch, joins at vertex", i, [(g["at"], g["km"]) for g in gaps])
            thin = LineString(path).simplify(TOLERANCE).coords
            out[key] = {"line_status": "partial" if gaps else "drawn", "km": round(more), "gaps": gaps, "railways": [], "adds_to_line": True, "base_from": i, "path": [[round(x, 4), round(y, 4)] for x, y in thin]}
            continue
        path, gaps, share = draw(features, routes[key], names, EAST_OF.get(key))
        print(key, round(length(path)), "km", f"{share:.0%} on the named railway", [(g["at"], g["km"]) for g in gaps])
        if share < MIN_SHARE:
            raise SystemExit(f"{key}: too much of the line is some other railway")
        thin = LineString(path).simplify(TOLERANCE).coords
        out[key] = {"line_status": "partial" if gaps else "drawn", "km": round(length(path)), "gaps": gaps, "railways": list(names), "adds_to_line": key in EAST_OF, "base_from": 0, "path": [[round(x, 4), round(y, 4)] for x, y in thin]}
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("region", choices=REGIONS)
    parser.add_argument("--zip", type=Path, required=True)
    args = parser.parse_args()
    raw, (bundle, lines, about) = args.zip, REGIONS[args.region]
    with zipfile.ZipFile(raw) as z:
        features = json.loads(z.read("railways.geojson"))["features"]
    routes = {r["key"]: r for r in json.loads((DATA / "resource_rail" / bundle).read_text(encoding="utf-8"))["routes"]}
    write(f"{args.region}_osm_tracks_v1.json", {
        "schema_version": "resource_rail_tracks_v1",
        "notice": "Contains information from OpenStreetMap, which is made available here under the Open Database License (ODbL) 1.0. © OpenStreetMap contributors.",
        "changes_ko": "이름이 있는 화물 철도의 선로를 이어 노선마다 한 줄로 만들고 점을 줄였습니다.",
        "source": about | SOURCE | {"sha256": hashlib.sha256(raw.read_bytes()).hexdigest()},
        "method_ko": "OpenStreetMap에서 해당 철도의 선로를 따라 탄광 근처에서 항만 근처까지 이은 길입니다. 여객 전용선은 쓰지 않았습니다."
            + (" 바니노로 가는 노선은 탄광에서 간선까지의 지선만 여기서 가져왔습니다." if None in lines.values() else ""),
        "routes": build(features, routes, lines),
    }, separators=(",", ":"))


if __name__ == "__main__":
    main()
