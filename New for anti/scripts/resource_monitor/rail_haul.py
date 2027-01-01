#!/usr/bin/env python3
"""How cargo gets to a railway or a port where no railway runs: by truck, by
river barge, by conveyor.

Two files. haul_v1.json holds routes with no railway at all, as `legs`, in the
bundle format of rail_africa.py. links_v1.json says how the missing end of a
railway route is covered (`connect`, by route key); the page draws every such
gap as a dashed straight line and calls it unconfirmed when nothing is said here.

A road leg is a straight line between its ends, never a road. A river leg
follows Natural Earth's river from the point nearest the mine to the point
nearest the port. Written by hand: routes, connections, owners and articles, in
rail_haul_inputs.json.

    python rail_haul.py --cache DIR   # with ne_10m_rivers_lake_centerlines.geojson
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from shapely.geometry import LineString

from rail_africa import DATA, OUT, REGIONS, ROLES, check, index, load_facilities, write
from rail_gauge import SOURCE as GAUGE_SOURCE
from rail_russia import RELEASE, TOLERANCE, component, km, length, nearest, shortest, trim

HERE = Path(__file__).parent
MODES = {"truck": "트럭", "barge": "강 바지선", "conveyor": "컨베이어", "rail": "철도(선 자료 없음)", "planned": "공사·계획 중", "unknown": "수단 미확인"}
NOTE = "대표 경로이며 실제 도로나 뱃길이 아님"
JOIN_KM = 8
GROUPS = {"haul-in": "인도 트럭 수송", "haul-jo": "요르단 트럭 수송", "haul-id": "인도네시아 광산 → 항만", "haul-mn": "몽골 트럭 수송", "haul-br": "파라과이강 수송", "haul-vn": "베트남 컨베이어", "haul-bw": "보츠와나 트럭 수송"}


def rivers(features):
    """Vertex graph of the rivers. Natural Earth leaves a small hole where one
    river meets another: the end of a line is tied to the nearest other line within JOIN_KM."""
    graph, grid, ends = defaultdict(dict), defaultdict(list), []
    lines = [line for f in features if f["geometry"] for line in (f["geometry"]["coordinates"] if f["geometry"]["type"] == "MultiLineString" else [f["geometry"]["coordinates"]])]
    for n, line in enumerate(lines):
        pts = [tuple(c[:2]) for c in line]
        for a, b in zip(pts, pts[1:]):
            if a != b:
                graph[a][b] = graph[b][a] = km(a, b)
        for p in pts:
            grid[round(p[0], 1), round(p[1], 1)].append((n, p))
        ends += [(n, pts[0]), (n, pts[-1])]
    for n, p in ends:
        x, y = round(p[0], 1), round(p[1], 1)
        near = [q for i in (-1, 0, 1) for j in (-1, 0, 1) for m, q in grid.get((round(x + i / 10, 1), round(y + j / 10, 1)), ()) if m != n and q != p]
        q = min(near, key=lambda q: km(p, q), default=None)
        if q and km(p, q) < JOIN_KM:
            graph[p][q] = graph[q][p] = km(p, q)
    return graph


def straight(a, b):
    return [[round(x, 3) for x in a], [round(x, 3) for x in b]]


def legs(route, start, end, graph):
    """[truck] to the port, or truck to the river, barge down it, and what is left to the port."""
    if "river" not in route:
        return [{"mode": route["mode"], "km": round(km(start, end)), "path": straight(start, end)}]
    part = component(graph, nearest(graph, route["river"])[0])
    a, _ = nearest(part, route.get("enter", start))  # `enter`: where a tributary the source lacks comes in
    b, off = nearest(part, end)
    path = trim(shortest(graph, a, b))
    out = [{"mode": route["mode"], "km": round(km(start, a)), "path": straight(start, a)},
           {"mode": "barge", "km": round(length(path)), "path": [[round(x, 3), round(y, 3)] for x, y in LineString(path).simplify(TOLERANCE).coords]}]
    if off > 1:
        out.append({"mode": "barge", "km": round(off), "path": straight(b, end)})
    return out


def build(inputs, graph, ports, towns):
    rows = []
    for r in inputs["list"]:
        here = load_facilities({r["countries"][0]})
        if ":" in r["start"]:
            facility = here[r["start"]]
        else:  # the town nearest a mine that is not on record
            lon, lat = towns[r["countries"][0], r["start"]]
            facility = {"id": None, "name": None, "location": {"lon": lon, "lat": lat, "accuracy": "town"}, "source": {"dataset": "Natural Earth 10m Populated Places"}}
        at = [facility["location"]["lon"], facility["location"]["lat"]]
        port = ports[r["port"]] if r["port"] else {"name": None, "coordinates": None}
        if "end" in r:  # a smelter, not a port
            end = here[r["end"]]
            port = {"name": end["name"], "coordinates": [end["location"]["lon"], end["location"]["lat"]]}
        rows.append({
            **{k: r[k] for k in ("key", "group", "name_ko", "via_ko", "countries", "commodities")},
            "origin": {"name_ko": r["start_ko"], "rule_ko": r["rule_ko"], "facility_id": facility["id"], "facility": facility["name"], "at": at, "accuracy": facility["location"]["accuracy"], "source": facility["source"]["dataset"]},
            "port": {"id": r["port"], "name": port["name"], "name_ko": r["port_ko"], "at": port["coordinates"]},
            "gauge": None, "line_status": "no_rail", "km": None, "gaps": [], "path": [],
            # The end of a railway route drawn from OpenStreetMap: the page looks it up, so its position is not in this file.
            **({"legs": legs(r, at, port["coordinates"], graph)} if port["coordinates"] else {"legs": [{"mode": r["mode"], "km": None, "path": [], "to_end_of": r["to_end_of"]}]}),
        } | inputs["routes"][r["key"]])
    return {
        "schema_version": "resource_rail_v2", "as_of": inputs["as_of"], "groups": GROUPS, "roles": ROLES, "country_names": inputs["country_names"], "note_ko": NOTE,
        "method_ko": "철도가 없는 수송 경로입니다. 트럭과 컨베이어 구간은 두 끝을 곧게 이은 점선이고, 강 구간은 Natural Earth의 강을 따라 광산에서 가장 가까운 곳부터 항만에서 가장 가까운 곳까지 그렸습니다. 실제 선적장 위치는 자료에 없습니다.",
        "owner_basis_ko": inputs["owner_basis_ko"],
        "source": {"dataset": "Natural Earth 10m Rivers", "release": RELEASE, "url": "https://www.naturalearthdata.com/downloads/10m-physical-vectors/10m-rivers-lake-centerlines/",
                   "license": "퍼블릭 도메인", "license_url": "https://www.naturalearthdata.com/about/terms-of-use/", "label_ko": "강"},
        "port_source": "IMF PortWatch", "gauge_source": GAUGE_SOURCE, "routes": rows,
    }


def connect(inputs):
    """The hand-written connections, with the position of a mine further back than the route's own start."""
    out = {}
    for key, c in inputs["connect"].items():
        row = {k: c[k] for k in ("end", "mode", "note_ko", "source_title", "source_url")}
        if "from" in c:
            f = load_facilities({c["country"]})[c["from"]]
            row["from"] = {"name_ko": c["from_ko"], "at": [f["location"]["lon"], f["location"]["lat"]], "source": f["source"]["dataset"]}
        out[key] = row
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    inputs = json.loads((HERE / "rail_haul_inputs.json").read_text(encoding="utf-8"))
    bad = check(inputs, inputs["list"])
    if bad:
        raise SystemExit("\n".join(bad))
    graph = rivers(json.loads((args.cache / "ne_10m_rivers_lake_centerlines.geojson").read_text(encoding="utf-8"))["features"])
    ports = {p["portid"]: p for c in json.loads((DATA / "resource_ports_v1.json").read_text(encoding="utf-8"))["countries"] for p in c["ports"]}
    places = json.loads((args.cache / "ne_10m_populated_places_simple.geojson").read_text(encoding="utf-8"))["features"]
    towns = {(f["properties"]["adm0_a3"], f["properties"]["nameascii"]): f["geometry"]["coordinates"][:2] for f in places}
    data = build(inputs, graph, ports, towns)
    for r in data["routes"]:
        print(r["key"], [(leg["mode"], leg["km"]) for leg in r["legs"]])
    write("haul_v1.json", data, separators=(",", ":"))
    write("haul_news_v1.json", inputs["news"], indent=1)
    write("links_v1.json", {"schema_version": "resource_rail_links_v1", "as_of": inputs["as_of"], "modes": MODES,
                            "note_ko": "점선은 두 끝을 곧게 이은 것이며 실제 길이 아님", "connect": connect(inputs)}, indent=1)
    write("index.json", index({k: json.loads((OUT / f"{k}_v1.json").read_text(encoding="utf-8")) for k in REGIONS if (OUT / f"{k}_v1.json").exists()}), indent=1)


if __name__ == "__main__":
    main()
