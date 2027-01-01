#!/usr/bin/env python3
"""Track lines from OpenStreetMap for the coal railways Natural Earth lacks.

OpenStreetMap is under the ODbL. What is taken from it is a derived database,
so it stays in files of its own, <region>_osm_tracks_v1.json, offered under the
same licence and carrying the attribution. Owners and articles are not in it
and it is not merged into their files: the page joins the two by route
key. Do not copy its lines into another file.

Source: HOT's railway exports on the Humanitarian Data Exchange, one per country.

    python rail_osm.py china --zip hotosm_chn_railways_osm_geojson.zip hotosm_mng_...zip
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
    "mng-tavantolgoi-gantsmod": ("Таван-Толгой",),
    "mng-erdenet-erenhot": None,
}
RUSSIA = {
    "elga-okhotsk": ("Тихоокеанская железная дорога",),
    # Only the branch from the mine to the line already drawn from Natural Earth.
    **dict.fromkeys(("elga-vanino", "yakutia-vanino", "buryatia-vanino", "elga-vostochny", "yakutia-vostochny", "buryatia-vostochny", "south-taman")),
}
ANY = ("",)  # unnamed in the source: every goods track counts alike
AFRICA = {"gin-simandou": ANY, "moz-nacala": ANY, "gab-transgabon": ANY, "zaf-coal-richards-bay": None}
# The export has a hole in the middle of the Vitoria-Minas line: only its mine end is taken. The Carajas line has one too, and no nearer start.
CHINA |= dict.fromkeys(("aus-tom-price-dampier", "aus-tom-price-cape-lambert", "aus-goonyella-hay-point", "aus-blackwater-gladstone", "aus-newlands-abbot-point"), ANY)
BRAZIL = {"bra-minas-tubarao": None, **dict.fromkeys(("bra-minas-itaguai", "bra-trombetas", "bra-juruti"), ANY)}
# The port is where Natural Earth's line falls short: only that end is taken.
PORT_SIDE = ("south-taman", "uzb-rus-navoi")
EURASIA = {
    "lao-chn-kunming": ANY, "mng-chn-khangi": ANY,
    **dict.fromkeys(("rus-chn-suifenhe-coal", "rus-chn-manzhouli-ore", "kaz-chn-aktogay", "kaz-rus-ust-luga", "mng-chn-erenhot-iron")),
}
CIS = {
    **dict.fromkeys(("kaz-uranium-aktau", "uzb-tkm-almalyk", "kgz-kara-keche", "geo-chiatura-poti", "blr-rus-ust-luga", "ukr-pivdennyi"), ANY),
    "kaz-chn-bozshakol": None, "uzb-rus-navoi": None,
}
AFRICA_MORE = dict.fromkeys(("dza-gara-djebilet", "dza-ouenza-annaba", "mar-khouribga-casablanca", "tun-metlaoui-sfax", "lbr-yekepa-buchanan", "sle-tonkolili-pepel", "gha-nsuta-takoradi", "zwe-shurugwi-beira", "zwe-gwanda-maputo", "zaf-chrome-maputo", "zaf-palabora-richards-bay", "nam-tsumeb-walvis-bay", "nam-rossing-walvis-bay", "nam-ariamsvlei-luderitz"), ANY)
LATIN = dict.fromkeys(("chl-chuquicamata-mejillones", "chl-teniente-ventanas", "chl-andina-ventanas", "chl-colorados-huasco", "bol-san-cristobal", "per-cerro-callao", "per-pillones-matarani", "per-cuajone-ilo", "col-cerrejon", "col-la-loma-cienaga", "mex-nacozari-guaymas", "ven-ciudad-piar"), ANY)
ASIA_SOUTH = dict.fromkeys(("ind-kirandul-vizag", "ind-joda-paradip", "ind-talcher-paradip", "ind-damanjodi-vizag", "idn-tanjung-enim-tarahan", "idn-tanjung-enim-kertapati", "vnm-lao-cai-hai-phong"), ANY)
MIDEAST = dict.fromkeys(("irn-gol-gohar-bandar-abbas", "irn-bafq-bandar-abbas", "irn-sangan-bafq", "sau-jalamid-ras-al-khair", "sau-baitha-ras-al-khair", "tur-divrigi-iskenderun", "tur-guleman-iskenderun"), ANY)
# The exports stop at each border: one piece on each side, and the hole between
# them is reported. The crossing is named by a box, because the two countries'
# tracks come nearer to each other at Khabarovsk, where no railway crosses.
SPLIT = {"rus-chn-tongjiang-iron": (132.3, 47.6, 133.0, 48.1)}
# Where an unnamed railway without a port on record ends: its own border town.
ENDS = {"mng-chn-khangi": (109.0, 42.6, 110.0, 43.0)}
# A town without a point of its own on record starts at its station, found here.
STARTS = {"kaz-uranium-aktau": (69.728, 43.561), "geo-chiatura-poti": (43.283, 42.287), "blr-rus-ust-luga": (27.545, 52.793),
          "mar-khouribga-casablanca": (-6.909, 32.884), "tun-metlaoui-sfax": (8.416, 34.316), "gha-nsuta-takoradi": (-1.996, 5.305),
          "nam-ariamsvlei-luderitz": (19.836, -28.121), "chl-andina-ventanas": (-70.305, -32.91), "per-pillones-matarani": (-71.216, -15.983),
          "vnm-lao-cai-hai-phong": (104.021, 22.416), "sau-jalamid-ras-al-khair": (39.95, 31.3), "bra-trombetas": (-56.3815, -1.6853)}
STOPS = {"sle-tonkolili-pepel": (-13.05, 8.58), "irn-sangan-bafq": (55.399, 31.588)}  # an ore pier PortWatch does not list, a junction station
PAD = {"kaz-uranium-aktau": 6}  # degrees round both ends; this line runs far north of them
REGIONS = {
    "brazil": ("brazil_v1.json", BRAZIL, {"dataset": "OpenStreetMap (HOT export: Railways of Brazil)", "release": "2026-10-09", "url": "https://data.humdata.org/dataset/hotosm_bra_railways"}),
    # the bundle whose routes these are, the lines, and what is said about the source
    "china": ("asia_oceania_v1.json", CHINA, {"dataset": "OpenStreetMap (HOT exports: Railways of China, Mongolia, Australia)", "release": "2026-10-08~12-03", "url": "https://data.humdata.org/organization/hot"}),
    "africa": ("africa_v1.json", AFRICA, {"dataset": "OpenStreetMap (HOT exports: Railways of Guinea, Mozambique, Malawi, Gabon, South Africa)", "release": "2026-10-08~12-03", "url": "https://data.humdata.org/organization/hot"}),
    "eurasia": ("eurasia_v1.json", EURASIA, {"dataset": "OpenStreetMap (HOT exports: Railways of Russia, China, Kazakhstan, Mongolia, Laos)", "release": "2026-10-10~12-03", "url": "https://data.humdata.org/organization/hot"}),
    "cis": ("cis_v1.json", CIS, {"dataset": "OpenStreetMap (HOT exports: Railways of Kazakhstan, Uzbekistan, Turkmenistan, Kyrgyzstan, Georgia, Belarus, Ukraine, Russia)", "release": "2026-10-18~12-03", "url": "https://data.humdata.org/organization/hot"}),
    "africa_more": ("africa_more_v1.json", AFRICA_MORE, {"dataset": "OpenStreetMap (HOT exports: Railways of Algeria, Morocco, Tunisia, Liberia, Sierra Leone, Ghana, Zimbabwe, Mozambique, Namibia, South Africa, Eswatini)", "release": "2026-10-10~12-03", "url": "https://data.humdata.org/organization/hot"}),
    "latin": ("latin_v1.json", LATIN, {"dataset": "OpenStreetMap (HOT exports: Railways of Chile, Bolivia, Peru, Colombia, Venezuela, Mexico)", "release": "2026-10-10~12-03", "url": "https://data.humdata.org/organization/hot"}),
    "asia_south": ("asia_south_v1.json", ASIA_SOUTH, {"dataset": "OpenStreetMap (HOT exports: Railways of India, Indonesia, Vietnam)", "release": "2026-10-11~12-03", "url": "https://data.humdata.org/organization/hot"}),
    "mideast": ("mideast_v1.json", MIDEAST, {"dataset": "OpenStreetMap (HOT exports: Railways of Iran, Saudi Arabia, Türkiye)", "release": "2026-10-14~12-03", "url": "https://data.humdata.org/organization/hot"}),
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
    start_at, end_at = route["origin"]["at"] or STARTS[route["key"]], route["port"]["at"] or STOPS.get(route["key"])
    xs, ys = zip(start_at, end_at or start_at)
    pad = PAD.get(route["key"], 3) if end_at else 8  # no port on record: the whole railway from the mine
    graph, own = network(features, names, (min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad))
    def ends(part):
        return nearest(part, start_at)[1] + nearest(part, end_at)[1]

    # The largest connected part that holds the railway: a mine's own siding may stand alone.
    left, main = {a for a, _ in own}, set()
    while left:
        part = component(graph, next(iter(left)))
        left -= part
        if names != ANY or not end_at:
            main = max(main, part, key=len)
        elif len(part) > 40 and (not main or ends(part) < ends(main)):
            main = part  # unnamed: many a mine's railway stands apart from the national one
    line = {a for a, _ in own if a in main}
    if end_at:
        end, end_gap = leave(graph, line, end_at)
    elif route["key"] in ENDS:
        west, south, east, north = ENDS[route["key"]]
        end, end_gap = min((p for p in line if west < p[0] < east and south < p[1] < north), key=lambda p: p[1]), 0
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
    gaps = [{"at": name, "km": round(gap), "ko": f"자료 없음. 직선거리 약 {round(gap)} km 구간이 원본 철로 자료에 없습니다."}
            for name, gap in ((begin, start_gap), (port_label(route["port"]["id"], route["port"]["name_ko"]), end_gap)) if gap > GAP_KM]
    if east_of:
        gaps = [g for g in route["gaps"] if g["at"] == route["origin"]["name_ko"]] + gaps
    return path, gaps, share


def split(features, route):
    """A line whose two ends are on separate tracks: a piece from each end to where they come closest at the crossing."""
    west, south, east, north = SPLIT[route["key"]]
    a, b = route["origin"]["at"], route["port"]["at"]
    graph, _ = network(features, ANY, (min(a[0], b[0]) - 3, min(a[1], b[1]) - 3, max(a[0], b[0]) + 3, max(a[1], b[1]) + 3))
    left, parts = set(graph), []
    while left:
        part = component(graph, next(iter(left)))
        left -= part
        if len(part) > 1000:
            parts.append(part)
    (first, start, start_gap), (last, end, end_gap) = (min(((part, *nearest(part, at)) for part in parts), key=lambda t: t[2]) for at in (a, b))
    tips = [[p for p in part if len(graph[p]) == 1 and west < p[0] < east and south < p[1] < north] for part in (first, last)]
    here, there = min(((p, q) for p in tips[0] for q in tips[1]), key=lambda t: km(*t))
    gaps = [{"at": name, "km": round(gap), "ko": f"자료 없음. 직선거리 약 {round(gap)} km 구간이 원본 철로 자료에 없습니다."}
            for name, gap in ((route["origin"]["name_ko"], start_gap), ("국경 부근", km(here, there)), (port_label(route["port"]["id"], route["port"]["name_ko"]), end_gap)) if gap > GAP_KM]
    return trim(shortest(graph, start, here)), trim(shortest(graph, there, end)), gaps


def thin(path):
    return [[round(x, 4), round(y, 4)] for x, y in LineString(path).simplify(TOLERANCE).coords]


def branch(features, route):
    """From the mine (or, for PORT_SIDE, the port) along any goods track to the route's own line. Returns the
    path, the vertex of that line it joins, what is missing, and the change in length."""
    line = [tuple(p) for p in route["path"]]
    if route["key"] in PORT_SIDE:
        at, line, here = route["port"]["at"], line[::-1], port_label(route["port"]["id"], route["port"]["name_ko"])
    else:
        at, here = route["origin"]["at"], route["origin"]["name_ko"]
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
    left = [g for g in route["gaps"] if g["at"].removesuffix("항") != here.removesuffix("항")]  # the Russian file names its ports without 항
    if gap > GAP_KM:
        left.insert(0, {"at": here, "km": round(gap), "ko": f"자료 없음. 직선거리 약 {round(gap)} km 구간이 원본 철로 자료에 없습니다."})
    more = length(path) - length(line[:i + 1])
    return (path[::-1], len(line) - 1 - i, left, more) if route["key"] in PORT_SIDE else (path, i, left, more)


def build(everything, routes, lines):
    out = {}

    def within(route):
        """Only the tracks of the countries it passes: a neighbour's may be a short cut."""
        own = {c.lower() for c in route.get("countries", [])}
        return [f for f in everything if not own or f["export"] in own]

    for key in (k for k in SPLIT if k in routes):
        one, two, gaps = split(within(routes[key]), routes[key])
        print(key, round(length(one)), "+", round(length(two)), "km", [(g["at"], g["km"]) for g in gaps])
        out[key] = {"line_status": "partial" if gaps else "drawn", "km": round(length(one) + length(two)), "gaps": gaps, "railways": [], "adds_to_line": False, "base_from": 0, "path": thin(one), "more": thin(two)}
    for key, names in lines.items():
        if names is None:
            path, i, gaps, more = branch(within(routes[key]), routes[key])
            print(key, round(length(path)), "km of branch, joins at vertex", i, [(g["at"], g["km"]) for g in gaps])
            out[key] = {"line_status": "partial" if gaps else "drawn", "km": round(more), "gaps": gaps, "railways": [], "adds_to_line": True, "base_from": 0 if key in PORT_SIDE else i, "path": thin(path)}
            if key in PORT_SIDE:
                out[key]["base_to"] = i
            continue
        path, gaps, share = draw(within(routes[key]), routes[key], names, EAST_OF.get(key))
        print(key, round(length(path)), "km", f"{share:.0%} on the named railway", [(g["at"], g["km"]) for g in gaps])
        if share < MIN_SHARE:
            raise SystemExit(f"{key}: too much of the line is some other railway")
        out[key] = {"line_status": "partial" if gaps else "drawn", "km": round(length(path)), "gaps": gaps, "railways": [n for n in names if n], "adds_to_line": key in EAST_OF, "base_from": 0, "path": thin(path)}
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("region", choices=REGIONS)
    parser.add_argument("--zip", type=Path, nargs="+", required=True)
    args = parser.parse_args()
    raw, (bundle, lines, about) = args.zip, REGIONS[args.region]
    features = []
    for one in raw:
        with zipfile.ZipFile(one) as z:
            export = one.stem.removeprefix("hotosm_")[:3]  # the country
            features += [f | {"export": export} for f in json.loads(z.read("railways.geojson"))["features"]]
    routes = {r["key"]: r for r in json.loads((DATA / "resource_rail" / bundle).read_text(encoding="utf-8"))["routes"]}
    write(f"{args.region}_osm_tracks_v1.json", {
        "schema_version": "resource_rail_tracks_v1",
        "notice": "Contains information from OpenStreetMap, which is made available here under the Open Database License (ODbL) 1.0. © OpenStreetMap contributors.",
        "changes_ko": "이름이 있는 화물 철도의 선로를 이어 노선마다 한 줄로 만들고 점을 줄였습니다.",
        "source": about | SOURCE | {"sha256": {one.stem: hashlib.sha256(one.read_bytes()).hexdigest() for one in raw}},
        "method_ko": "OpenStreetMap에서 해당 철도의 선로를 따라 광산 근처에서 항만이나 종점 근처까지 이은 길입니다. 여객 전용선은 쓰지 않았습니다."
            + (" 간선까지 이미 그려진 노선은 광산에서 간선까지의 지선만 여기서 가져왔습니다." if None in lines.values() else ""),
        "routes": build(features, routes, lines),
    }, separators=(",", ":"))


if __name__ == "__main__":
    main()
