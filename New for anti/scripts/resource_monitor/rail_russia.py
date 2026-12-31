#!/usr/bin/env python3
"""Representative Russian coal rail routes for the resource monitor's map.

Tracks: Natural Earth 10m railroads (public domain). Each route is the shortest
path along those tracks between towns named in ROUTES, so it is a representative
line, not the path a train takes. Nothing is drawn where the source has no
track: a route stops at the last track and `gaps` says how far the port is.

Ports come from resource_ports_v1.json. The Kuzbass start is the largest
operating coal mine inside Kemerovo region in countries/RUS.json.

    python rail_russia.py --cache DIR     # DIR holds (or receives) the sources
"""
import argparse
import hashlib
import heapq
import json
import math
import urllib.request
from collections import defaultdict
from pathlib import Path

import shapely
from shapely.geometry import LineString, shape

from rail_gauge import SOURCE as GAUGE_SOURCE

DATA = Path(__file__).resolve().parents[2] / "public/data"
OUT = DATA / "resource_rail/russia_coal_v1.json"
RELEASE = "v5.1.2"
BASE = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{RELEASE}/geojson/"
RAIL, PLACES, ADMIN = "ne_10m_railroads", "ne_10m_populated_places_simple", "ne_10m_admin_1_states_provinces"
BOX = (19.0, 41.0, 143.0, 70.0)
TOLERANCE = 0.01  # degrees
GAP_KM = 5  # a port or town further than this from any track is reported
NEAR_KM = 50
REGION = "RU-KEM"

# Towns fix which trunk line is meant; the track between them is the source's.
TRANSSIB = ["Achinsk", "Krasnoyarsk", "Tayshet", "Irkutsk", "Chita", "Skovorodino", "Svobodnyy", "Khabarovsk", "Ussuriysk"]
BAM = ["Achinsk", "Krasnoyarsk", "Tayshet", "Bratsk", "Severobaykalsk", "Tynda", "Komsomolsk na Amure"]
URALS = ["Novosibirsk", "Omsk", "Tyumen", "Yekaterinburg"]
NORTHWEST = [*URALS, "Perm", "Kirov", "Vologda", "Cherepovets", "Tikhvin", "Volkhov"]
SOUTH = [*URALS, "Chelyabinsk", "Ufa", "Samara", "Saratov", "Volgograd", "Tikhoretsk", "Krasnodar"]
ROUTES = [
    ("east-vostochny", "east", "쿠즈바스 → 보스토치니", "시베리아 횡단철도", TRANSSIB, "port1374", "보스토치니"),
    ("east-nakhodka", "east", "쿠즈바스 → 나홋카", "시베리아 횡단철도", TRANSSIB, "port787", "나홋카"),
    ("east-vanino", "east", "쿠즈바스 → 바니노", "바이칼-아무르 철도(BAM)", BAM, "port187", "바니노"),
    ("west-ust-luga", "west", "쿠즈바스 → 우스트루가", "우랄·볼로그다 경유", [*NORTHWEST, "Gatchina"], "port1095", "우스트루가"),
    ("west-vysotsk", "west", "쿠즈바스 → 비소츠크", "우랄·볼로그다 경유", [*NORTHWEST, "Vyborg"], "port378", "비소츠크"),
    ("west-murmansk", "west", "쿠즈바스 → 무르만스크", "우랄·볼로그다·카렐리야 경유",
     [*NORTHWEST, "Petrozavodsk", "Belomorsk", "Kandalaksha"], "port779", "무르만스크"),
    ("south-taman", "south", "쿠즈바스 → 타만", "우랄·볼가 경유", SOUTH, "port978", "타만"),
    ("south-novorossiysk", "south", "쿠즈바스 → 노보로시스크", "우랄·볼가 경유", SOUTH, "port833", "노보로시스크"),
    ("south-tuapse", "south", "쿠즈바스 → 투압세", "우랄·볼가 경유", SOUTH, "port1326", "투압세"),
]
# Coal that does not start in Kuzbass. These rows carry an origin of their own.
# Elga's railway to the Sea of Okhotsk is not in Natural Earth: rail_osm.py has
# its line, and PortWatch has no port there, so `port` is None.
UNSURE = "이 탄광의 석탄이 이 항으로 가는지는 확인하지 못함"
MORE = [
    {"key": "elga-okhotsk", "group": "east", "name_ko": "엘가 → 엘가항(오호츠크해)", "via_ko": "태평양철도(엘가 전용선)", "via": None, "port": None, "port_ko": "엘가항(오호츠크해)",
     "start": "gem-gcmt:M0794", "start_ko": "엘가 탄광(야쿠티아)", "rule_ko": "이 철도가 시작하는 탄광"},
    {"key": "elga-vanino", "group": "east", "name_ko": "엘가 → 바니노", "via_ko": "울라크~엘가 선·바이칼-아무르 철도(BAM)", "via": ["Komsomolsk na Amure"], "port": "port187", "port_ko": "바니노",
     "start": "gem-gcmt:M0794", "start_ko": "엘가 탄광(야쿠티아)", "rule_ko": f"울라크에서 BAM과 만나는 철도가 시작하는 탄광. {UNSURE}"},
    {"key": "yakutia-vanino", "group": "east", "name_ko": "남야쿠티아 → 바니노", "via_ko": "틴다·바이칼-아무르 철도(BAM) 경유", "via": ["Tynda", "Komsomolsk na Amure"], "port": "port187", "port_ko": "바니노",
     "start": "gem-gcmt:M1265", "start_ko": "이나글린스카야 탄광(야쿠티아)", "rule_ko": f"네륜그리 일대에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳. {UNSURE}"},
    {"key": "buryatia-vanino", "group": "east", "name_ko": "부랴티아 → 바니노", "via_ko": "치타·하바롭스크 경유", "via": ["Chita", "Skovorodino", "Svobodnyy", "Khabarovsk", "Komsomolsk na Amure"], "port": "port187", "port_ko": "바니노",
     "start": "gem-gcmt:M0783", "start_ko": "투그누이 탄광(부랴티아)", "rule_ko": f"부랴티아 일대에서 생산량이 가장 큰 탄광. {UNSURE}"},
    *({"key": f"{key}-vostochny", "group": "east", "name_ko": f"{name} → 보스토치니", "via_ko": via_ko, "via": via, "port": "port1374", "port_ko": "보스토치니",
       "start": mine, "start_ko": start_ko, "rule_ko": f"{rule} {UNSURE}"}
      for key, name, via_ko, via, mine, start_ko, rule in (
          ("elga", "엘가", "울라크~엘가 선·BAM·하바롭스크 경유", ["Komsomolsk na Amure", "Khabarovsk", "Ussuriysk"], "gem-gcmt:M0794", "엘가 탄광(야쿠티아)", "울라크에서 BAM과 만나는 철도가 시작하는 탄광."),
          ("yakutia", "남야쿠티아", "틴다·BAM·하바롭스크 경유", ["Tynda", "Komsomolsk na Amure", "Khabarovsk", "Ussuriysk"], "gem-gcmt:M1265", "이나글린스카야 탄광(야쿠티아)", "네륜그리 일대에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳."),
          ("buryatia", "부랴티아", "치타·하바롭스크 경유(시베리아 횡단철도)", ["Chita", "Skovorodino", "Svobodnyy", "Khabarovsk", "Ussuriysk"], "gem-gcmt:M0783", "투그누이 탄광(부랴티아)", "부랴티아 일대에서 생산량이 가장 큰 탄광."),
      )),
    {"key": "khakassia-vostochny", "group": "east", "name_ko": "하카시야 → 보스토치니", "via_ko": "아바칸·타이셰트·시베리아 횡단철도", "via": ["Abakan", *TRANSSIB[2:]], "port": "port1374", "port_ko": "보스토치니",
     "start": "gem-gcmt:M0790", "start_ko": "체르노고르스크 탄광(하카시야)", "rule_ko": f"하카시야에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳. {UNSURE}"},
]
GROUPS = {"east": "동행", "west": "서행", "south": "남행"}


def km(a, b):
    p, q = math.radians(a[1]), math.radians(b[1])
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(b[0] - a[0]) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def length(path):
    return sum(km(a, b) for a, b in zip(path, path[1:]))


def network(features, foreign):
    """Vertex graph of the tracks. Vertices on another country's land are left
    out, which also keeps Crimea (Ukraine by its ISO code) out of the routes."""
    lines = []
    for f in features:
        g = f["geometry"]
        for line in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
            pts = [tuple(p[:2]) for p in line]
            if any(BOX[0] <= x <= BOX[2] and BOX[1] <= y <= BOX[3] for x, y in pts):
                lines.append(pts)
    nodes = list({p for line in lines for p in line})
    shapely.prepare(foreign)
    abroad = shapely.contains_xy(foreign, [p[0] for p in nodes], [p[1] for p in nodes])
    out = {p for p, bad in zip(nodes, abroad) if bad}
    graph = defaultdict(dict)
    for line in lines:
        for a, b in zip(line, line[1:]):
            if a != b and a not in out and b not in out:
                graph[a][b] = graph[b][a] = km(a, b)
    return graph


def component(graph, start):
    seen, stack = {start}, [start]
    while stack:
        for n in graph[stack.pop()]:
            if n not in seen:
                seen.add(n)
                stack.append(n)
    return seen


def nearest(nodes, at):
    best = min(nodes, key=lambda p: km(p, at))
    return best, km(best, at)


def shortest(graph, a, b):
    dist, prev, heap = {a: 0}, {}, [(0, a)]
    while heap:
        d, u = heapq.heappop(heap)
        if u == b:
            path = [u]
            while u != a:
                u = prev[u]
                path.append(u)
            return path[::-1]
        if d > dist[u]:
            continue
        for v, w in graph[u].items():
            if d + w < dist.get(v, math.inf):
                dist[v] = d + w
                prev[v] = u
                heapq.heappush(heap, (d + w, v))
    raise ValueError(f"no track between {a} and {b}")


def trim(path):
    """Drop there-and-back spurs left where a town's nearest track is off the line."""
    out = []
    for p in path:
        out.append(p)
        while len(out) > 2 and out[-1] == out[-3]:
            del out[-2:]
    return out


def stop_short(path, port):
    """For a port the source has no track to: end where the line, once within
    NEAR_KM, turns away. Past that point it is a branch to some other port."""
    best = None
    for i, p in enumerate(path):
        d = km(p, port)
        if d > NEAR_KM:
            best = None
        elif best is None or d < best[1]:
            best = (i, d)
        elif d > best[1] + 2:
            break
    return path[:best[0] + 1], best[1]


def output_mt(facility):
    rows = [m for m in facility["metrics"] if m["kind"] == "production" and m["unit"] in ("Mt", "Mtpa") and m["value"] and m["year"]]
    if not rows:
        return None
    m = max(rows, key=lambda m: (m["year"], m["value"]))
    return m["value"], m["year"]


def kuzbass(facilities, region):
    """Coal mines inside the region, and the one the routes start from."""
    inside = [f for f in facilities if "coal" in f["commodities"] and f.get("location") and f["location"].get("lon") is not None
              and region.contains(shapely.Point(f["location"]["lon"], f["location"]["lat"]))]
    able = [f for f in inside if f["status"] == "operating" and f["location"]["accuracy"] == "exact" and output_mt(f)]
    return inside, max(able, key=lambda f: output_mt(f)[0])


def build(rail, places, admin, ports, facilities):
    def is_russia(p):
        return str(p.get("iso_3166_2") or "").startswith("RU-")
    foreign = shapely.union_all([shapely.make_valid(shape(f["geometry"])) for f in admin
                                 if not is_russia(f["properties"]) and shape(f["geometry"]).intersects(shapely.box(*BOX))])
    region = shapely.make_valid(shape(next(f for f in admin if f["properties"].get("iso_3166_2") == REGION)["geometry"]))
    inside, origin = kuzbass(facilities, region)
    towns = {}
    for f in places:
        p = f["properties"]
        # Kaluga region has a second, smaller Kirov.
        if p["adm0name"] == "Russia" and p["pop_max"] > towns.get(p["nameascii"], (0, 0))[1]:
            towns[p["nameascii"]] = (tuple(f["geometry"]["coordinates"][:2]), p["pop_max"])
    port_rows = {p["portid"]: p for p in ports}

    graph = network(rail, foreign)
    at = (origin["location"]["lon"], origin["location"]["lat"])
    start, start_gap = nearest(graph, at)
    main = component(graph, start)
    snapped, legs = {}, {}

    def snap(name):
        if name not in snapped:
            snapped[name] = nearest(main, towns[name][0])
        return snapped[name]

    routes = []
    for key, group, name, via_ko, via, port_id, port_ko in ROUTES:
        port = port_rows[port_id]
        end, end_gap = nearest(main, port["coordinates"])
        stops = [start, *(snap(n)[0] for n in via), end]
        path = [start]
        for a, b in zip(stops, stops[1:]):
            if (a, b) not in legs:
                legs[a, b] = shortest(graph, a, b)
            path += legs[a, b][1:]
        path = trim(path)
        if end_gap > GAP_KM:
            path, end_gap = stop_short(path, port["coordinates"])
        far = {n: round(snap(n)[1], 1) for n in via if snap(n)[1] > GAP_KM}
        if far:
            raise ValueError(f"{key}: towns off the network {far}")
        thin = LineString(path).simplify(TOLERANCE)
        gaps = []
        if end_gap > GAP_KM:
            gaps.append({"at": port_ko, "km": round(end_gap), "ko": f"원본 자료에 {port_ko}항으로 들어가는 철로가 없어 항만에서 직선거리 약 {round(end_gap)} km 떨어진 곳에서 선이 끝납니다."})
        routes.append({
            "key": key, "group": group, "name_ko": name, "via_ko": via_ko, "via": via,
            "port": {"id": port_id, "name": port["name"], "name_ko": port_ko, "at": port["coordinates"]},
            "km": round(length(path)), "gaps": gaps, "path": [[round(x, 3), round(y, 3)] for x, y in thin.coords],
        })
    mines = {f["id"]: f for f in facilities}
    for r in MORE:
        mine = mines[r["start"]]
        spot = (mine["location"]["lon"], mine["location"]["lat"])
        port = port_rows.get(r["port"]) or {"name": None, "coordinates": None}
        row = {
            **{k: r[k] for k in ("key", "group", "name_ko", "via_ko", "via")},
            "origin": {"name_ko": r["start_ko"], "facility_id": mine["id"], "facility": mine["name"], "at": list(spot), "source": mine["source"]["dataset"], "rule_ko": r["rule_ko"]},
            "port": {"id": r["port"], "name": port["name"], "name_ko": r["port_ko"], "at": port["coordinates"]},
            "line_status": "no_track", "km": None, "gaps": [], "path": [],
        }
        if r["port"]:
            first, first_gap = nearest(main, spot)
            end, end_gap = nearest(main, port["coordinates"])
            stops, path = [first, *(snap(n)[0] for n in r["via"]), end], [first]
            for a, b in zip(stops, stops[1:]):
                path += shortest(graph, a, b)[1:]
            path = trim(path)
            gaps = [{"at": name, "km": round(gap), "ko": f"자료 없음. 직선거리 약 {round(gap)} km 구간이 원본 철로 자료에 없어 그리지 않았습니다."}
                    for name, gap in ((r["start_ko"], first_gap), (f"{r['port_ko']}항", end_gap)) if gap > GAP_KM]
            row |= {"line_status": "partial" if gaps else "drawn", "km": round(length(path)), "gaps": gaps,
                    "path": [[round(x, 3), round(y, 3)] for x, y in LineString(path).simplify(TOLERANCE).coords]}
        routes.append(row)
    for r in routes:
        r["gauge"] = {"mm": [1520], "note_ko": ""}
    value, year = output_mt(origin)
    return {
        "schema_version": "resource_rail_v1",
        "groups": GROUPS,
        "note_ko": "대표 노선이며 실제 열차 경로가 아님",
        "method_ko": "Natural Earth 철도 선을 따라 주요 도시를 차례로 잇는 가장 짧은 길입니다. 다른 나라 땅을 지나는 철로는 쓰지 않았습니다. 자료에 철로가 없는 곳은 잇지 않았습니다.",
        "origin": {
            "name_ko": "쿠즈바스", "facility_id": origin["id"], "facility": origin["name"], "at": list(at),
            "track_gap_km": round(start_gap, 1), "production_mt": value, "production_year": year, "source": origin["source"]["dataset"],
            "mines_in_region": len(inside), "rule_ko": "켐로보 지역 안에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳",
        },
        "source": {
            "dataset": "Natural Earth 10m Railroads", "release": RELEASE, "url": "https://www.naturalearthdata.com/downloads/10m-cultural-vectors/railroads/",
            "license": "퍼블릭 도메인", "license_url": "https://www.naturalearthdata.com/about/terms-of-use/",
        },
        "port_source": "IMF PortWatch", "gauge_source": GAUGE_SOURCE,
        "routes": routes,
    }


def source(cache, name):
    path = cache / f"{name}.geojson"
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(BASE + path.name, path)
    raw = path.read_bytes()
    return json.loads(raw)["features"], hashlib.sha256(raw).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    cache = parser.parse_args().cache
    loaded = {name: source(cache, name) for name in (RAIL, PLACES, ADMIN)}
    ports = next(c for c in json.loads((DATA / "resource_ports_v1.json").read_text(encoding="utf-8"))["countries"] if c["iso3"] == "RUS")["ports"]
    facilities = json.loads((DATA / "resource_monitor/countries/RUS.json").read_text(encoding="utf-8"))
    out = build(*(loaded[n][0] for n in (RAIL, PLACES, ADMIN)), ports, facilities)
    out["source"]["sha256"] = {name: digest for name, (_, digest) in loaded.items()}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    for r in out["routes"]:
        print(r["key"], r["km"], "km", len(r["path"]), "points", r["gaps"])


if __name__ == "__main__":
    main()
