#!/usr/bin/env python3
"""Representative African mineral rail routes, with who owns each one.

Tracks: Natural Earth 10m railroads (public domain), the shortest way along
them, exactly as in rail_russia.py. A stretch the source does not have is not
drawn: `gaps` says how far the line stops from the mine or port, and a railway
the source lacks altogether is kept as `line_status: "no_track"` with no path.

Ports come from resource_ports_v1.json, starts from countries/<ISO3>.json. One
start (Moanda, Gabon) has no facility there and uses Natural Earth's town.

Owners, funders and articles are written by hand in rail_africa_inputs.json.
`check` holds the rules they have to meet; build and tests both run it.

    python rail_africa.py --cache DIR     # DIR holds (or receives) the sources

rail_regions.py builds the other regions with the functions here.
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

from shapely.geometry import LineString

from rail_gauge import SOURCE as GAUGE_SOURCE, gauge
from rail_russia import DATA, GAP_KM, PLACES, RAIL, RELEASE, TOLERANCE, component, km, length, nearest, shortest, source, trim

OUT = DATA / "resource_rail"
INPUTS = Path(__file__).with_name("rail_africa_inputs.json")
BOX = (-20.0, -36.0, 45.0, 26.0)
NOTE = "대표 노선이며 실제 열차 경로가 아님"
GROUPS = {"af-south": "남부", "af-central": "중남부 구리 벨트", "af-west": "서부·중서부"}
ROLES = {"track": "철로 소유", "operator": "철도 운영", "port": "도착 항만", "mine": "주요 광산"}
OWNER_KEYS = {"role", "company", "largest_holder", "holder_country", "share_pct", "state_owned", "other_holders", "as_of", "source_title", "source_url", "verified", "note_ko"}
FUNDER_KEYS = {"kind", "name", "country", "as_of", "source_title", "source_url", "verified", "note_ko"}
FIGURE = r"\d[\d.,]*\s*(%|퍼센트|프로\b|달러|유로|랜드|만 톤|억|톤)"

# `start` is a facility id, a Natural Earth town, or None. `via` fixes which
# line is meant. `begin` drops everything before the junction where the line to
# the port leaves the one to the second town; the track before it is missing.
# `until` (three towns) ends the line where the way from the first to the
# second leaves the way to the third: the track beyond it is missing.
ROUTES = [
    {"key": "zaf-coal-richards-bay", "group": "af-south", "name_ko": "음푸말랑가 → 리처즈베이", "via_ko": "프리헤이트·울룬디 경유", "countries": ["ZAF"], "commodities": ["coal"],
     "start": "gem-gcmt:M0897", "start_ko": "음푸말랑가", "rule_ko": "음푸말랑가주에서 가동 중이고 위치가 정확한 탄광 가운데 최근 생산량이 가장 큰 곳", "via": ["Vryheid", "Ulundi"], "port": "port1099", "port_ko": "리처즈베이"},
    {"key": "zaf-iron-saldanha", "group": "af-south", "name_ko": "시셴 → 살다냐", "via_ko": "광석 전용선", "countries": ["ZAF"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000128608", "start_ko": "시셴 광산", "rule_ko": "이 노선이 시작하는 광산", "via": [], "port": "port1133", "port_ko": "살다냐"},
    {"key": "zaf-manganese-gqeberha", "group": "af-south", "name_ko": "호타젤 → 포트엘리자베스(그케베하)", "via_ko": "킴벌리·데아르·크래독 경유", "countries": ["ZAF"], "commodities": ["manganese"],
     "start": "icmm:ICMM17783", "start_ko": "호타젤 광산", "rule_ko": "이 노선이 시작하는 광산", "via": ["Kimberley", "De Aar", "Cradock"], "port": "port948", "port_ko": "포트엘리자베스"},
    {"key": "lobito", "group": "af-central", "name_ko": "콜웨지 → 로비토", "via_ko": "딜롤로·루에나·우암부 경유", "countries": ["AGO", "COD"], "commodities": ["copper", "cobalt"],
     "start": "usgs:COD0031", "start_ko": "카모아 카쿨라 광산", "rule_ko": "이 노선으로 구리를 보냈다고 회사가 공시한 광산. 구리는 콜웨지까지 트럭으로 옮긴다", "via": ["Kasaji", "Luena", "Huambo"], "port": "port656", "port_ko": "로비토"},
    {"key": "tazara", "group": "af-central", "name_ko": "코퍼벨트 → 다르에스살람", "via_ko": "카피리음포시·음베야 경유(타자라)", "countries": ["ZMB", "TZA"], "commodities": ["copper"],
     "start": "usgs:ZMB0050", "start_ko": "참비시 제련소", "rule_ko": "잠비아 코퍼벨트의 구리 시설 가운데 직접 고른 곳. 이 시설이 타자라를 쓰는지는 확인하지 못함", "via": ["Kapiri Mposhi", "Mbeya"], "port": "port278", "port_ko": "다르에스살람"},
    {"key": "gin-simandou", "group": "af-west", "name_ko": "시만두 → 모레바야", "via_ko": "트랜스기니 철도", "countries": ["GIN"], "commodities": ["iron_ore"], "no_track": True,
     "start": "gem-giomt:P100000128452", "start_ko": "시만두 3·4블록", "rule_ko": "이 노선을 쓰는 광산", "via": [], "port": "port2453", "port_ko": "모레바야"},
    {"key": "gin-cbg-kamsar", "group": "af-west", "name_ko": "상가레디 → 캄사르", "via_ko": "보케 경유", "countries": ["GIN"], "commodities": ["bauxite"],
     "start": "icmm:ICMM08074", "start_ko": "상가레디 광산", "rule_ko": "이 노선이 시작하는 광산", "via": ["Boke"], "port": "port536", "port_ko": "캄사르"},
    {"key": "gin-dapilon", "group": "af-west", "name_ko": "상투 → 다필롱", "via_ko": "SMB·위닝 컨소시엄 철도", "countries": ["GIN"], "commodities": ["bauxite"], "no_track": True,
     "start": None, "start_ko": "상투 광구", "rule_ko": "시설 자료에 이 광구의 위치가 없음", "via": [], "port": "port2427", "port_ko": "다필롱"},
    {"key": "gab-transgabon", "group": "af-west", "name_ko": "모안다 → 오웬도", "via_ko": "트랑스가보네 철도", "countries": ["GAB"], "commodities": ["manganese"],
     "start": "Moanda", "start_ko": "모안다", "rule_ko": "시설 자료에 모안다 망간 광산이 없어 Natural Earth의 도시 위치를 썼음", "via": [], "port": "port973", "port_ko": "오웬도"},
    {"key": "mrt-nouadhibou", "group": "af-west", "name_ko": "주에라트 → 누아디부", "via_ko": "프데리크·슘 경유", "countries": ["MRT"], "commodities": ["iron_ore"],
     "start": "gem-giomt:P100000129343", "start_ko": "주에라트 TO14 광산", "rule_ko": "주에라트 일대에서 가동 중이고 위치가 정확한 국영 광업공사 광산 가운데 최근 생산량이 가장 큰 곳", "via": ["Fderik"], "port": "port830", "port_ko": "누아디부"},
    {"key": "moz-nacala", "group": "af-south", "name_ko": "모아티즈 → 나칼라", "via_ko": "말라위 경유", "countries": ["MOZ", "MWI"], "commodities": ["coal"],
     "start": "gem-gcmt:M0740", "start_ko": "모아티즈 탄광", "rule_ko": "이 노선이 시작하는 광산. 2026년 8월판 시설 자료에는 가동 중단으로 나와 지금 석탄이 다니는지는 확인하지 못함", "begin": ("Blantyre", "Lilongwe"), "via": ["Cuamba", "Nampula"], "port": "port784", "port_ko": "나칼라"},
    {"key": "moz-beira", "group": "af-south", "name_ko": "모아티즈 → 베이라", "via_ko": "세나선, 돈두 경유", "countries": ["MOZ"], "commodities": ["coal"],
     "start": "gem-gcmt:M0740", "start_ko": "모아티즈 탄광", "rule_ko": "이 노선이 시작하는 광산. 2026년 8월판 시설 자료에는 가동 중단으로 나와 지금 석탄이 다니는지는 확인하지 못함", "via": ["Dondo"], "port": "port137", "port_ko": "베이라"},
]


def network(features, box=BOX):
    graph = defaultdict(dict)
    for f in features:
        g = f["geometry"]
        for line in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
            pts = [tuple(p[:2]) for p in line]
            if any(box[0] <= x <= box[2] and box[1] <= y <= box[3] for x, y in pts):
                for a, b in zip(pts, pts[1:]):
                    if a != b:
                        graph[a][b] = graph[b][a] = km(a, b)
    return graph


def junction(graph, a, b, c):
    """Where the line from a to b parts from the line from a to c."""
    shared = set(shortest(graph, a, c))
    return [p for p in shortest(graph, a, b) if p in shared][-1]


def port_label(port_id, name_ko):
    """Only a PortWatch port is called one; other lines end at a border or inland town."""
    return f"{name_ko}항" if port_id else name_ko


def draw(graph, route, at, port, towns):
    """Path along the tracks, and what is missing at either end."""
    end, end_gap = nearest(graph, port)
    main = component(graph, end)

    def snap(name):
        p, d = nearest(main, towns[name])
        if d > GAP_KM:
            raise ValueError(f"{route['key']}: {name} is {d:.0f} km off the track")
        return p

    via = [snap(n) for n in route["via"]]
    if "begin" in route:
        a, b = (nearest(main, towns[n])[0] for n in route["begin"])  # they only name the lines
        start = junction(graph, a, end, b)
        start_gap = km(start, at)
    else:
        start, start_gap = nearest(main, at)
    if "until" in route:
        end = junction(graph, *(nearest(main, towns[n])[0] for n in route["until"]))
        end_gap = km(end, port)
    stops, path = [start, *via, end], [start]
    for a, b in zip(stops, stops[1:]):
        path += shortest(graph, a, b)[1:]
    path = trim(path)
    gaps = []
    for name, gap in ((route["start_ko"], start_gap), (port_label(route["port"], route["port_ko"]), end_gap)):
        if gap > GAP_KM:
            gaps.append({"at": name, "km": round(gap), "ko": f"자료 없음. 직선거리 약 {round(gap)} km 구간이 원본 철로 자료에 없습니다."})
    return path, gaps


def check(inputs, routes=ROUTES):
    """Rules for the hand-written part. Returns what breaks them."""
    bad, names = [], inputs["country_names"]
    keys = {r["key"] for r in routes}
    if set(inputs["routes"]) != keys:
        bad.append("routes differ from the script's")
    for key, r in inputs["routes"].items():
        for o in r["owners"]:
            at = f"{key}/{o.get('role')}/{o.get('company')}"
            if set(o) != OWNER_KEYS or o["role"] not in ROLES:
                bad.append(f"{at}: fields")
                continue
            holders = [(o["largest_holder"], o["holder_country"], o["share_pct"]), *((h["name"], h["country"], h["share_pct"]) for h in o["other_holders"])]
            if any(c is not None and c not in names for _, c, _ in holders):
                bad.append(f"{at}: country without a Korean name")
            if any(s is not None and not 0 < s <= 100 for *_, s in holders) or sum(s or 0 for *_, s in holders) > 100.5:
                bad.append(f"{at}: share out of range")
            if not o["verified"] and any(s is not None for *_, s in holders):
                bad.append(f"{at}: share on an unopened source")
            if not o["verified"] and re.search(FIGURE, o["note_ko"]):
                bad.append(f"{at}: figure on an unopened source")
            if o["largest_holder"] is None and (o["holder_country"] or o["share_pct"] or not o["note_ko"]):
                bad.append(f"{at}: unknown holder needs only a note")
            tied = [h for h in o["other_holders"] if h["equal"]]
            if bool(tied) != ("지분 같음" in o["note_ko"]) or any(h["share_pct"] != o["share_pct"] for h in tied):
                bad.append(f"{at}: equal holders not said")
            if o["share_pct"] and any((h["share_pct"] or 0) >= o["share_pct"] and not h["equal"] for h in o["other_holders"]):
                bad.append(f"{at}: largest holder is not the largest")
        for f in r["funders"]:
            if set(f) != FUNDER_KEYS or f["kind"] not in ("자금", "건설") or (not f["verified"] and re.search(FIGURE, f["note_ko"])):
                bad.append(f"{key}/funder/{f.get('name')}")
        for x in [*r["owners"], *r["funders"]]:
            if not str(x["source_url"]).startswith("https://") or not re.fullmatch(r"\d{4}-\d\d(-\d\d)?", x["as_of"]):
                bad.append(f"{key}: source or date of {x.get('company') or x.get('name')}")
        if set(ROLES) - {o["role"] for o in r["owners"]} != set(r["missing"]):
            bad.append(f"{key}: roles without an owner must be listed in missing")
    return bad


def build(rail, places, ports, facilities, inputs, wanted_routes=ROUTES, groups=GROUPS, box=BOX):
    graph = network(rail, box)
    towns, size = {}, {}
    wanted = {c for r in wanted_routes for c in r["countries"]}
    for f in places:
        p = f["properties"]
        name = (p["adm0_a3"], p["nameascii"])
        if name[0] in wanted and p["pop_max"] > size.get(name, -1):
            towns[name], size[name] = tuple(f["geometry"]["coordinates"][:2]), p["pop_max"]
    routes = []
    for r in wanted_routes:
        # The Congos and Gabon each have a Moanda: only the route's own countries count.
        near = {name: at for (iso, name), at in towns.items() if iso in r["countries"]}
        facility = facilities.get(r["start"])
        # `end_town` is for a line that ends where there is no port; neither one means no known position.
        port = ports[r["port"]] if r["port"] else {"name": r.get("end_town"), "coordinates": list(near[r["end_town"]]) if "end_town" in r else None}
        if r["start"] and ":" in r["start"]:
            at = (facility["location"]["lon"], facility["location"]["lat"])
            origin = {"facility_id": facility["id"], "facility": facility["name"], "at": list(at), "accuracy": facility["location"]["accuracy"], "source": facility["source"]["dataset"]}
        elif r["start"]:
            at = near[r["start"]]
            origin = {"facility_id": None, "facility": None, "at": list(at), "accuracy": "town", "source": "Natural Earth 10m Populated Places"}
        else:
            at, origin = None, {"facility_id": None, "facility": None, "at": None, "accuracy": None, "source": None}
        row = {
            **{k: r[k] for k in ("key", "group", "name_ko", "via_ko", "countries", "commodities")},
            "origin": {"name_ko": r["start_ko"], "rule_ko": r["rule_ko"], **origin},
            "port": {"id": r["port"], "name": port["name"], "name_ko": r["port_ko"], "at": port["coordinates"]},
            "gauge": gauge(r["key"]), "line_status": "no_track", "km": None, "gaps": [], "path": [],
        }
        if not r.get("no_track"):
            path, gaps = draw(graph, r, at, port["coordinates"], near)
            row |= {"line_status": "partial" if gaps else "drawn", "km": round(length(path)), "gaps": gaps,
                    "path": [[round(x, 3), round(y, 3)] for x, y in LineString(path).simplify(TOLERANCE).coords]}
        routes.append(row | inputs["routes"][r["key"]])
    return {
        "schema_version": "resource_rail_v2", "as_of": inputs["as_of"], "groups": groups, "roles": ROLES, "country_names": inputs["country_names"],
        "note_ko": NOTE,
        "method_ko": "Natural Earth 철도 선을 따라 주요 도시를 차례로 잇는 가장 짧은 길입니다. 자료에 철로가 없는 곳은 잇지 않고 자료 없음으로 적었습니다.",
        "owner_basis_ko": inputs["owner_basis_ko"],
        "source": {
            "dataset": "Natural Earth 10m Railroads", "release": RELEASE, "url": "https://www.naturalearthdata.com/downloads/10m-cultural-vectors/railroads/",
            "license": "퍼블릭 도메인", "license_url": "https://www.naturalearthdata.com/about/terms-of-use/",
        },
        "port_source": "IMF PortWatch", "gauge_source": GAUGE_SOURCE,
        "routes": routes,
    }


# Lines under another licence, in a file of their own (rail_osm.py).
TRACKS = {k: f"{v}_osm_tracks_v1.json" for k, v in {"africa": "africa", "asia_oceania": "china", "eurasia": "eurasia", "cis": "cis", "brazil": "brazil", "africa_more": "africa_more", "latin": "latin", "asia_south": "asia_south", "mideast": "mideast"}.items()}
REGIONS = {"africa": "아프리카 원자재 철도", "asia_oceania": "아시아·오세아니아 원자재 철도", "brazil": "브라질 원자재 철도", "eurasia": "유라시아 국경 연결 철도", "cis": "CIS·우크라이나·조지아 원자재 철도", "africa_more": "아프리카 원자재 철도(추가)", "latin": "중남미 원자재 철도", "asia_south": "남아시아·동남아시아 원자재 철도", "mideast": "중동 원자재 철도", "haul": "트럭·강 수송"}


def index(published):
    """Which bundle answers for a country and commodity. `published`: region key -> its data."""
    bundles = [{"key": "russia_coal", "name_ko": "러시아 석탄 철도", "countries": ["RUS"], "commodities": ["coal"], "scope": {"RUS": ["coal"]}, "file": "russia_coal_v1.json", "news": "news_v1.json", "tracks": "russia_osm_tracks_v1.json"}]
    for key, name in REGIONS.items():
        if key not in published:
            continue
        scope = defaultdict(set)
        for r in published[key]["routes"]:
            for iso in r["countries"]:
                scope[iso].update(r["commodities"])
        scope = {iso: sorted(c) for iso, c in sorted(scope.items())}
        bundles.append({"key": key, "name_ko": name, "countries": list(scope), "commodities": sorted({c for v in scope.values() for c in v}), "scope": scope, "file": f"{key}_v1.json", "news": f"{key}_news_v1.json"} | ({"tracks": TRACKS[key]} if key in TRACKS else {}))
    return {"schema_version": "resource_rail_index_v1", "links": "links_v1.json", "bundles": bundles}


def write(name, data, **style):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, **style) + "\n", encoding="utf-8")


def load_facilities(isos):
    """Facilities by id. A big country keeps the source of each one in facility_details/."""
    out = {}
    for iso in isos:
        path = DATA / f"resource_monitor/countries/{iso}.json"
        if path.exists():
            out |= {f["id"]: f for f in json.loads(path.read_text(encoding="utf-8"))}
        for part in sorted((DATA / f"resource_monitor/facility_details/{iso}").glob("*.json")):
            for key, more in json.loads(part.read_text(encoding="utf-8")).items():
                if key in out:
                    out[key] = more | out[key]
    return out


def publish(key, cache, inputs, routes=ROUTES, groups=GROUPS, box=BOX):
    """Check the hand-written part, draw the lines, write the region's files and the index."""
    if bad := check(inputs, routes):
        raise SystemExit("\n".join(bad))
    loaded = {name: source(cache, name) for name in (RAIL, PLACES)}
    isos = {c for r in routes for c in r["countries"]}
    ports = {p["portid"]: p for c in json.loads((DATA / "resource_ports_v1.json").read_text(encoding="utf-8"))["countries"] if c["iso3"] in isos for p in c["ports"]}
    out = build(loaded[RAIL][0], loaded[PLACES][0], ports, load_facilities(isos), inputs, routes, groups, box)
    out["source"]["sha256"] = {name: digest for name, (_, digest) in loaded.items()}
    write(f"{key}_v1.json", out, separators=(",", ":"))
    write(f"{key}_news_v1.json", inputs["news"], indent=1)
    write("index.json", index({k: json.loads(path.read_text(encoding="utf-8")) for k in REGIONS if (path := OUT / f"{k}_v1.json").exists()}), indent=1)
    for r in out["routes"]:
        print(r["key"], r["line_status"], r["km"], "km", len(r["path"]), "points", [(g["at"], g["km"]) for g in r["gaps"]])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, required=True)
    publish("africa", parser.parse_args().cache, json.loads(INPUTS.read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()
