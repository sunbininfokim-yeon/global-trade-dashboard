"""Stage references, Australian mineral evidence and exploration areas. Never add to facility totals."""
from collections import Counter, defaultdict
from io import BytesIO
import json
import re

from pypdf import PdfReader
from shapely.geometry import shape

from fetch_gem import BUILD_SOURCES, verify
from metals import pinned

OUTPUT = "prospects.json"
GA = {
    "ga_developing": ("Mine - under development", "developing", 28),
    "ga_care": ("Mine - care and maintenance", "care_and_maintenance", 42),
    "ga_deposits": ("Mineral deposit", "deposit", 421),
}
TAGS = {"REE": "rare_earths", "Nickel": "nickel", "Cobalt": "cobalt", "Graphite": "graphite",
        "Lithium": "lithium", "Manganese": "manganese", "Chromium": "chromium", "PGE": "platinum"}
STAGES = {"oil_gas_field": {"discovered", "in-development", "mothballed"},
          "coal_mine": {"proposed", "mothballed", "shelved"},
          "ore_mine": {"proposed", "mothballed", "shelved"}}
# Explicit GOGET references. Do not select on country or bounding box alone.
MED = {
    "CYP": (300471, 300472, 300473, 318584, 318585),
    "EGY": (317480, 317501, 317536, 317537, 323396, 323473),
    "ISR": (300651, 318255, 318256, 318262, 318263, 318264, 318265, 318266, 318270),
}
AREAS = {
    "vliz:21796": dict(name="Korea–Japan Joint Development Zone", parties=["KOR", "JPN"],
                       kind="joint_regime", source_key="jdz_vliz",
                       treaty_url="https://treaties.un.org/doc/Publication/UNTS/Volume%201225/volume-1225-I-19778-English.pdf"),
    "knoc:7": dict(name="제7광구", parties=["KOR"], kind="exploration_block",
                   overlaps="vliz:21796", geometry_status="not_verified",
                   reference_url="https://www.knoc.co.kr/sub03/sub03_1_2.jsp"),
    **{f"oj:2025-3335:{n}": dict(name=f"South of Crete {n}", parties=["GRC"],
                               kind="tender_area", source_key="crete_oj") for n in (1, 2)},
}


def check(condition, context):
    if not condition:
        raise ValueError("prospects: " + str(context))


def references(shards):
    result, med = {}, {}
    for iso, rows in sorted(shards.items()):
        by_stage = defaultdict(list)
        held = []
        for f in rows:
            stage = (f["status_raw"] or "").lower()
            if not f["id"].startswith("gem-") or stage not in STAGES.get(f["facility_type"], ()):
                continue
            if any(s.lower() == "operating" for s in f.get("phase_statuses", [])):
                continue
            by_stage[stage].append(f["id"])
            if f["geo_check"] not in {"ok", "near_border", "offshore_ok"}:
                held.append(f["id"])
        if by_stage:
            result[iso] = dict(by_stage={s: sorted(ids) for s, ids in sorted(by_stage.items())},
                               held=sorted(held))
        if iso in MED:
            fields = {r["id"]: r for r in rows}
            med[iso] = [f"gem-goget:L100000{n}" for n in MED[iso]]
            for fid in med[iso]:
                f = fields[fid]
                check(f["location"]["setting"] == "offshore" and "gas" in f["commodities"]
                      and f["status_raw"] in {"discovered", "in-development"}, fid)
    check(med.keys() == MED.keys(), "Eastern Mediterranean references")
    return dict(version=1, additive=False, countries=result, eastern_mediterranean=med)


def tags(raw):
    main, _, possible = raw.partition("+/-")

    def matching(text):
        return sorted(key for name, key in TAGS.items() if re.search(r"\b" + name + r"\b", text))
    return dict(commodities=matching(main), possible_commodities=matching(possible))


def mine_index(shards):
    by_point = defaultdict(list)
    for r in shards["AUS"]:
        if r["facility_type"] == "metal_mine":
            loc = r["location"]
            by_point[r["name"], loc["lon"], loc["lat"]].append(r["id"])
    return by_point


def minerals(cache, shards, world, border_km):
    lookup = mine_index(shards)
    rows = []
    for key, (status, stage, count) in GA.items():
        data = json.loads(pinned(cache, key))
        check(data["type"] == "FeatureCollection" and len(data["features"]) == count
              and not data.get("exceededTransferLimit") and not data.get("crs"), key)
        for feature in data["features"]:
            props, geometry = feature["properties"], feature["geometry"]
            check(feature["id"] == props["objectid"] and props["status"] == status and
                  geometry["type"] == "Point", key)
            lon, lat = geometry["coordinates"]
            check(abs(lon - props["longitude"]) < 1e-5 and abs(lat - props["latitude"]) < 1e-5, key)
            loc = dict(lon=round(lon, 5), lat=round(lat, 5), setting="onshore", accuracy="unknown")
            verdict, _ = world.check("AUS", loc, border_km)
            raw, name = props["commodities"], props["projectname"]
            rows.append(dict(id=f"ga:150802:{feature['id']}", name=name, state=props["state"],
                             country_iso3="AUS", source_key=key, stage=stage, status_raw=status,
                             commodities_raw=raw, location=loc, geo_check=verdict, **tags(raw),
                             exact_matches=sorted(lookup[name, loc["lon"], loc["lat"]])))
    return sorted(rows, key=lambda r: r["id"])


def degrees(d, m, s):
    check(0 <= int(m) < 60 and 0 <= float(s) < 60, "invalid DMS")
    return round(int(d) + int(m) / 60 + float(s) / 3600, 5)


def crete(text):
    # Only parse the identified WGS 1984 table in this notice.
    check(text.count("WGS 1984") == 1 and "C/2025/3335" in text, "Greek notice")
    table = text.split("WGS 1984")[1].split("Official Journal")[0]
    blocks = table.split("South of Crete ")
    check(len(blocks) == 3, "Greek tender blocks")
    dms = r"""(\d+)° (\d+)' ([\d.]+)"E (\d+)° (\d+)' ([\d.]+)"N"""
    for n, count in ((1, 4), (2, 6)):
        lines = blocks[n].strip().splitlines()
        check(lines[0].startswith(f"{n} ") and len(lines) == count, "Greek vertex count")
        lines[0] = lines[0][2:]
        ring = []
        for line in lines:
            match = re.fullmatch(dms, line.strip())
            check(match, line)
            values = match.groups()
            ring.append([degrees(*values[:3]), degrees(*values[3:])])
        yield f"oj:2025-3335:{n}", dict(type="Polygon", coordinates=[ring + [ring[0]]])


def joint_zone(data):
    check(data["crs"]["properties"]["name"] == "urn:ogc:def:crs:EPSG::4326" and
          len(data["features"]) == 1, "VLIZ CRS or response")
    feature = data["features"][0]
    props, geom = feature["properties"], feature["geometry"]
    check(props["mrgid"] == 21796 and props["pol_type"] == "Joint regime" and
          [props["iso_ter1"], props["iso_ter2"], props["iso_ter3"]] == ["KOR", "JPN", None]
          and geom["type"] == "MultiPolygon", "VLIZ jurisdiction")
    return dict(type="MultiPolygon", coordinates=[
        [[[round(x, 5), round(y, 5)] for x, y in ring] for ring in polygon]
        for polygon in geom["coordinates"]])


def build(cache, shards, world, border_km):
    source = BUILD_SOURCES["crete_oj"]
    raw = (cache / source["public_file"]).read_bytes()
    verify("crete_oj", raw)
    check(source["license"] == "EUR-Lex legal documents reuse", "Greek notice reuse")
    geometries = dict(crete(PdfReader(BytesIO(raw)).pages[0].extract_text()))
    geometries["vliz:21796"] = joint_zone(json.loads(pinned(cache, "jdz_vliz")))
    return dict(**references(shards), australia_minerals=minerals(cache, shards, world, border_km),
                areas={key: dict(meta, geometry=geometries.get(key)) for key, meta in AREAS.items()})


def validate(doc, shards):
    refs = references(shards)
    check(doc.keys() == refs.keys() | {"australia_minerals", "areas"}
          and all(doc[k] == v for k, v in refs.items()), "GEM references")
    check(doc["areas"].keys() == AREAS.keys(), "area IDs")
    for key, meta in AREAS.items():
        area = doc["areas"][key]
        geometry = area["geometry"]
        check(area == dict(meta, geometry=geometry), key)
        if key == "knoc:7":
            check(geometry is None, key)
            continue
        zone = shape(geometry)
        check(zone.is_valid and not zone.is_empty and not zone.has_z, key)
        west, south, east, north = zone.bounds
        if key == "vliz:21796":
            check(zone.geom_type == "MultiPolygon" and 125 < west < east < 130 and
                  28 < south < north < 33, key)
        else:
            check(zone.geom_type == "Polygon" and 23 < west < east < 27 and 33 < south < north < 35
                  and len(zone.exterior.coords) == (5 if key.endswith(":1") else 7), key)
    lookup = mine_index(shards)
    rows = doc["australia_minerals"]
    check(Counter(r["source_key"] for r in rows) == {k: s[2] for k, s in GA.items()}
          and len({r["id"] for r in rows}) == len(rows), "Australian layer counts")
    for r in rows:
        loc, key = r["location"], r["source_key"]
        x, y = loc["lon"], loc["lat"]
        check(110 < x < 155 and -45 < y < -9 and (round(x, 5), round(y, 5)) == (x, y)
              and r["geo_check"] in {"ok", "near_border"} and r["country_iso3"] == "AUS"
              and re.fullmatch(r"ga:150802:\d+", r["id"]) and r["name"] and r["state"]
              and (r["status_raw"], r["stage"]) == GA[key][:2]
              and r["exact_matches"] == sorted(lookup[r["name"], x, y])
              and all(r[k] == v for k, v in tags(r["commodities_raw"]).items()), r["id"])
