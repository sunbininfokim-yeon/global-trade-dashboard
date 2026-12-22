"""Reviewed MENA and Southeast Asia links and dated exploration records."""
from collections import defaultdict
import csv
import json
from io import StringIO
import re

from pyogrio.raw import read
from shapely import Point, from_wkt, set_precision
from shapely.geometry import mapping, shape

import africa_energy
from fetch_gem import DATA, HERE, SOURCES, verify
from regional import MENA, SEA
from usgs import EXCLUDED

SCOPE = MENA + ("SAU",) + SEA
OUTPUT = "mena_sea_supply.json"
STEO_PATH = "energy_production/mena_sea_steo_v1.json"
OWNER_KEY = "ct_refinery_equity"
REFS = json.loads((HERE / "mena_sea_refineries.json").read_bytes())
ABSENT = {"ct:3144158", "ct:40040651", "ct:1753635", "ct:40040653"}
# Multiple operators or an apparent name/industry conflict need independent review.
OP_REVIEW = {"ct:3144020", "ct:1825356", "ct:3143872"}
FIELDS = {
    "gem-goget:L100000314064": ("MYd10", "Block 408 (Teja Field)", "Teja Gas Field (Malaysia)", "SK408"),
    "gem-goget:L100000314066": ("MYd09", "Block 408 (Legundi Field)", "Legundi Oil and Gas Field (Malaysia)", "SK408"),
    "gem-goget:L100000314106": ("TLS033", "Bayu-Undan Field", "Bayu Undan Oil and Gas Field (Timor-Leste)", "Blocks 91-12 and 91-13"),
    "gem-goget:L100000313117": ("VNx021", "Ken Bau Gas Field (Block 114)", "Ken Bau Oil and Gas Field (Vietnam)", "Block 114"),
}
PRODUCTS = {"Natural Gas": "gas", "Petroleum": "oil", "Coal": "coal", "Iron Ore": "iron_ore",
            "Rare Earths": "rare_earths", "Copper": "copper", "Nickel": "nickel", "Gold": "gold",
            "Cobalt": "cobalt", "Tin": "tin", "Zinc": "zinc", "Bauxite": "bauxite", "Lead": "lead",
            "Chromium": "chromium", "Manganese": "manganese", "Silver": "silver", "Lithium": "lithium"}


def layers(cache, cross):
    for key, prefix, area, names in [
            ("indopac", "INDOPAC", SEA, ("Facilities", "Development", "Exploration")),
            ("africa_gis", "AFR", MENA, ("Exploration", "Deposits"))]:
        path = cache / SOURCES[key]["public_file"]
        verify(key, path.read_bytes())
        if SOURCES[key]["license"] != "USGS public domain":
            raise ValueError(key)
        archive = "Africa" if prefix == "AFR" else prefix
        for name in names:
            layer = prefix + "_Mineral_" + name
            meta, _, _, columns = read("/vsizip/" + str(path.resolve()) + "/" + archive + "_GIS.gdb",
                                      layer=layer, read_geometry=False)
            if meta["crs"] != "EPSG:4326":
                raise ValueError(layer)
            for values in zip(*columns):
                row = dict(zip(meta["fields"], values))
                if EXCLUDED.search(str(row)) or re.search(r"\b(SNL|OSM)\b|spgmi|miningintelligence", str(row), re.I):
                    continue
                if row["Country"] in {"Korea, South", "Nauru", "Western Sahara", "Lesotho",
                                      "Guinea-Bissau", "Côte d'\x92Ivoire", "Gambia"}:
                    continue
                iso = cross[row["Country"]]
                if iso in area:
                    yield key, name, iso, row


def location(r):
    return dict(lon=round(float(r["Longitude"]), 5), lat=round(float(r["Latitude"]), 5),
                setting="offshore" if r.get("ADM1") == "Offshore" else "unknown",
                accuracy={"A": "approximate", "E": "exact"}.get(r.get("LocConf"), "unknown"))


def supplement(f, rows):
    uid, name, expected, block = FIELDS[f["id"]]
    matches = [(layer, iso, r) for _, layer, iso, r in rows if r["FeatureUID"] == uid]
    if (not matches or f["name"] != expected or f["detail"]["blocks"] != block
            or f["location"]["lon"] is not None or f["location"]["lat"] is not None):
        raise ValueError(uid)
    layer, iso, row = matches[0]
    loc = location(row)
    for other_layer, country, r in matches:
        if (country != f["country_iso3"] or r["FeatureNam"] != name or layer != other_layer
                or location(r) != loc or loc["setting"] != "offshore"
                or PRODUCTS[r["DsgAttr01"]] not in f["commodities"]):
            raise ValueError(uid)
    f["location"] = loc
    f["detail"].update(location_source_key="indopac", location_source_id=uid,
                       location_layer=layer, location_name=name)


def history(gis, rows):
    sites = {}
    for fid, (gid, label, _) in REFS.items():
        if gid[:3] in MENA:
            r, = [x for x in gis if x["FeatureUID"] == gid and x["DsgAttr03"] == "Refined"
                  and x["DsgAttr02"] == "Petroleum" and africa_energy.checked(x)]
            key, year = "africa_gis", int(r["DsgAttr06"])
            owners = africa_energy.owner_strings(r)
        else:
            r, = [x for _, layer, iso, x in rows if layer == "Facilities" and iso == gid[:3]
                  and x["FeatureUID"] == gid and x["DsgAttr01"] == "Petroleum"]
            key, year = "indopac", None
            owners = [r["OwnerName" + str(i)].strip() for i in range(1, 7) if r["OwnerName" + str(i)]]
        interests = []
        for raw in owners:
            pair = re.fullmatch(r"(.+?)\s*\[([0-9.]+)%\]", raw.strip())
            if not pair or not 0 <= float(pair[2]) <= 100:
                raise ValueError((gid, raw))
            interests.append(dict(name=pair[1], share_pct=float(pair[2])))
        if r["FeatureNam"] != label:
            raise ValueError(gid)
        sites[fid] = dict(source_key=key, release=SOURCES[key]["release"], year=year, id=gid, name=label,
                          operator=r["OperateNam"].strip(), owners_raw=owners, interests=interests,
                          basis="USGS facility table / OwnerName")
    return sites


def refineries(cache, shards, historical):
    raw = (cache / SOURCES[OWNER_KEY]["public_file"]).read_bytes()
    verify(OWNER_KEY, raw)
    sites = {f["id"]: f for iso in SCOPE for f in shards.get(iso, []) if f["facility_type"] == "oil_refinery"}
    owners, operators = defaultdict(dict), defaultdict(dict)
    for n, r in enumerate(csv.DictReader(StringIO(raw.decode("utf-8-sig"))), 2):
        fid = "ct:" + r["source_id"]
        if fid not in sites and r["iso3_country"] not in SCOPE:
            continue
        site = sites[fid]
        if (site["name"] != r["source_name"] or site["country_iso3"] != r["iso3_country"]
                or r["source_subsector"] != "oil-and-gas-refining" or r["overall_share_percent"]
                or r["percentage_of_operation"]):
            raise ValueError((fid, n))
        if r["ownership_path"]:
            if not r["ownership_path"].endswith(" [unknown %]") or r["source_operator"]:
                raise ValueError((fid, n))
            target, name, code = owners, r["immediate_source_owner"], r["immediate_source_owner_entity_id"]
        else:
            target, name, code = operators, r["source_operator"], r["source_operator_id"]
        if not name.strip() or not code.strip():
            raise ValueError((fid, n))
        target[fid].setdefault((code.strip(), name.strip()), []).append(n)
    if sites.keys() - owners.keys() != ABSENT or historical.keys() - sites.keys():
        raise ValueError("Review Climate TRACE coverage")
    for fid, site in sites.items():
        site["owners"] = [dict(name=name, source_id=code, share_pct=None, rows=nums)
                          for (code, name), nums in owners[fid].items()] or None
        reported = [dict(name=name, source_id=code, rows=nums) for (code, name), nums in operators[fid].items()]
        site["detail"] = dict(owner_source_key=OWNER_KEY, owner_as_of=None, operator_records=reported,
                              owner_basis="immediate_source_owner", operator_review=fid in OP_REVIEW)
        if len(reported) == 1 and fid not in OP_REVIEW:
            site["operator"] = reported[0]["name"]
        if fid in historical:
            if site["name"] != REFS[fid][2] or site["country_iso3"] != REFS[fid][0][:3]:
                raise ValueError(fid)
            site["detail"]["historical_refinery"] = historical[fid]


def outline(f, raw):
    if not raw:
        return
    geom = from_wkt(raw)
    if geom.geom_type not in {"Polygon", "MultiPolygon"} or not geom.is_valid or geom.is_empty:
        raise ValueError(f["id"])
    loc = f["location"]
    rounded = set_precision(geom, 0.00001, mode="pointwise")
    if rounded.is_empty or not rounded.is_valid:
        return "invalid_after_rounding"
    if loc["lon"] is not None and not rounded.covers(Point(loc["lon"], loc["lat"])):
        return "outside_outline"
    return mapping(rounded)


def supply(rows, world, display, outlines, cross):
    sites = []
    for key, layer, iso, r in rows:
        product = PRODUCTS.get(r["DsgAttr01"])
        if not product or layer == "Facilities" or not r["FeatureNam"].strip():
            continue
        loc = location(r)
        if loc["setting"] == "offshore":
            continue  # offshore projects need a separate maritime review
        point = Point(loc["lon"], loc["lat"])
        if not all([m.ids[i] for i in m.tree.query(point, predicate="intersects")] == [iso]
                   for m in (world, display)):
            continue
        year = r.get("DsgAttr11" if key == "africa_gis" else "DsgAttr09")
        sites.append(dict(id=f"{key}:{layer}:{r['FeatureUID']}", name=r["FeatureNam"].strip(),
                          source_key=key, layer=layer, country_iso3=iso, commodity=product,
                          status_raw=(r.get("LocOpStat") or "").strip() or None,
                          source_year=int(year) if year is not None else None, location=loc, geo_check="ok"))
    rigs = json.loads((DATA.parent / "rig_count_v1.json").read_bytes())
    by_iso = {cross[k]: k for k in rigs["by_country"] if cross.get(k) in SCOPE}
    visible, held = {}, {}
    for fid, geometry in sorted(outlines.items()):
        if isinstance(geometry, str):
            held[fid] = geometry
        else:
            visible[fid] = geometry
    return dict(schema="mena-sea-supply-v1", rig_keys={i: by_iso.get(i) for i in sorted(SCOPE)},
                well_index="wells/mena_sea/index.json", ngpl="energy_production/mena_sea_monthly_v1.json",
                steo_crude=STEO_PATH,
                thai_series=["energy_production/" + k + "_v1.json" for k in ("thoil", "thgas", "thcond")],
                outline_source_key="goget", field_outlines=visible, held_outlines=held,
                usgs_observations=sorted(sites, key=lambda x: x["id"]))


def validate(doc, shards, cross):
    if doc.get("steo_crude") != STEO_PATH:
        raise ValueError("MENA/SEA STEO path")
    records = {f["id"]: f for iso in SCOPE for f in shards.get(iso, [])}
    for fid, (uid, name, label, block) in FIELDS.items():
        f = records[fid]
        d = f["detail"]
        if (d["location_source_id"], d["location_source_key"], d["location_name"], d["blocks"],
                f["name"], f["geo_check"]) != (uid, "indopac", name, block, label, "offshore_ok"):
            raise ValueError(fid)
    held = doc["held_outlines"]
    if (doc["outline_source_key"] != "goget" or held.keys() & doc["field_outlines"].keys()
            or not held.keys() <= records.keys()
            or not set(held.values()) <= {"outside_outline", "invalid_after_rounding"}):
        raise ValueError("GOGET outline review")
    for fid, entity in doc["field_outlines"].items():
        g = shape(entity)
        loc = records[fid]["location"]
        if (g.geom_type not in {"Polygon", "MultiPolygon"} or not g.is_valid or g.is_empty
                or records[fid]["facility_type"] != "oil_gas_field"
                or (loc["lon"] is not None and not g.covers(Point(loc["lon"], loc["lat"])))):
            raise ValueError(fid)
    sites = doc["usgs_observations"]
    if not sites or len({r["id"] for r in sites}) != len(sites):
        raise ValueError("USGS exploration IDs")
    for r in sites:
        if r["country_iso3"] not in SCOPE or r["commodity"] not in PRODUCTS.values() or r["geo_check"] != "ok":
            raise ValueError(r["id"])
    rigs = json.loads((DATA.parent / "rig_count_v1.json").read_bytes())
    expected = {cross[k]: k for k in rigs["by_country"] if cross.get(k) in SCOPE}
    if doc["rig_keys"] != {i: expected.get(i) for i in SCOPE}:
        raise ValueError("Rig coverage")
    for iso, name in doc["rig_keys"].items():
        if name:
            periods = [r["period"] for r in rigs["by_country"][name]]
            types = rigs["by_country_drill_for"][name]
            if (cross[name] != iso or not periods or periods != sorted(set(periods))
                    or any(len(types[k]) != len(periods) for k in ("gas", "oil", "misc"))):
                raise ValueError(name)
