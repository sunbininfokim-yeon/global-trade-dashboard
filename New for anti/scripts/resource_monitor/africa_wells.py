"""Historical hydrocarbon drilling sites, never a register of currently producing wells."""
import csv
import io
import json
import re
from collections import Counter, defaultdict
from zipfile import ZipFile

from shapely import Point, STRtree
from shapely.geometry import shape

from regional import AFRICA
from usgs import EXCLUDED

HEAT = "https://datapub.gfz-potsdam.de/download/10.5880.FIDGEO.2024.014-VEueRf/GHFBD-R2024_v.2026-03.zip"
SEA = "https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0&request=GetFeature&typeName=eez&outputFormat=application/json&bbox=-22,-39,55,26"
CITATION = ("Global Heat Flow Data Assessment Group et al. (2024). The Global Heat Flow Database: "
            "Release 2024. V. 2026.03. GFZ Data Services. https://doi.org/10.5880/fidgeo.2024.014")
LICENCE = "https://creativecommons.org/licenses/by/4.0/"


def drill_records(path, *, include_north=False):
    with ZipFile(path) as archive:
        member, = [f for f in archive.infolist() if f.filename == "IHFC_2024_GHFDB_v.2026.03.txt"]
        if member.file_size > 100_000_000:
            raise ValueError("IHFC input size changed")
        with io.TextIOWrapper(archive.open(member), encoding="latin1", errors="strict", newline="") as stream:
            if "10.5880/fidgeo.2024.014" not in next(stream) or "Creative Commons Attribution 4.0" not in next(stream):
                raise ValueError("Review IHFC edition or rights")
            for _ in range(10):
                next(stream)
            reader = csv.DictReader(stream, delimiter="\t", quoting=csv.QUOTE_NONE)
            if reader.fieldnames[2:5] != ["name", "lat_NS", "long_EW"] or reader.fieldnames[-2:] != ["ID_parent", "ID"]:
                raise ValueError("Changed IHFC columns")
            for r in reader:
                if r["explo_method"] != "[Drilling]" or r["explo_purpose"] != "[Hydrocarbon]":
                    continue
                lat, lon = float(r["lat_NS"]), float(r["long_EW"])
                if not (-39 <= lat <= 26 and -22 <= lon <= 55) and not (include_north and lat >= 40):
                    continue
                if not re.fullmatch(r"R24-P\d{6}", r["ID_parent"]) or not re.fullmatch(r"R24-\d{6}", r["ID"]):
                    raise ValueError(r["ID"])
                yield r


def ocean(path):
    doc = json.loads(path.read_bytes())
    rows = doc["features"]
    if (doc["crs"]["properties"]["name"] != "urn:ogc:def:crs:EPSG::4326" or
            len(rows) != doc["numberMatched"] or len(rows) != doc["numberReturned"] or len(rows) < 60):
        raise ValueError("Incomplete VLIZ marine boundaries")
    return STRtree([shape(f["geometry"]) for f in rows]), [f["properties"] for f in rows]


def jurisdiction(world, zones, point, offshore, display=None):
    hits = world.tree.query(point, predicate="intersects")
    if display is not None and point.y >= 40:
        # Never use the African EEZ download for Russia. Use only onshore records
        # agreed by both boundary editions, before and after coordinate rounding.
        if not offshore and len(hits) == 1 and world.ids[hits[0]] == "RUS":
            other = display.tree.query(point, predicate="intersects")
            if len(other) == 1 and display.ids[other[0]] == "RUS":
                return "RUS", "NE10m+world"
        return None, "north_outside_or_ambiguous"
    if not offshore:
        if len(hits) == 1 and world.ids[hits[0]] in AFRICA:
            return world.ids[hits[0]], "NE10m"
        return None, "land_conflict_or_outside_scope"
    if len(hits):
        return None, "offshore_inside_land"
    tree, props = zones
    candidates = tree.query(point, predicate="intersects")
    if len(candidates) == 1:
        zone = props[candidates[0]]
        if zone["iso_ter1"] in AFRICA and zone["pol_type"] == "200NM" and not zone["iso_ter2"]:
            return zone["iso_ter1"], "VLIZ:" + str(zone["mrgid"])
    return None, "no_single_eez"


def inventory(path, marine, world, display=None):
    zones = ocean(marine)
    groups = defaultdict(list)
    for row in drill_records(path, include_north=display is not None):
        groups[row["ID_parent"]].append(row)
    held = Counter()
    candidates = defaultdict(list)
    for uid, rows in groups.items():
        r = rows[0]
        # Measurements from multiple publications do not establish multiple wells.
        coords = {(float(t["long_EW"]), float(t["lat_NS"]), t["environment"]) for t in rows}
        if len(coords) != 1 or any(EXCLUDED.search(str(t)) for t in rows):
            held["source_or_coordinate_conflict"] += 1
            continue
        lon, lat, setting = coords.pop()
        if setting not in ("[onshore (continental)]", "[offshore (continental)]"):
            held["unknown_setting"] += 1
            continue
        offshore = setting.startswith("[offshore")
        iso, boundary = jurisdiction(world, zones, Point(lon, lat), offshore, display)
        if not iso:
            held[boundary] += 1
            continue
        names = sorted({t["name"].strip() for t in rows if t["name"].strip() not in ("", "?", "-")})
        if not names:
            held["unnamed"] += 1
            continue
        loc = dict(lon=round(lon, 5), lat=round(lat, 5), setting="offshore" if offshore else "onshore",
                   accuracy="unknown")
        # Require agreement at source precision and display precision, including nearest coastline.
        if jurisdiction(world, zones, Point(loc["lon"], loc["lat"]), offshore, display) != (iso, boundary):
            held["rounding_boundary"] += 1
            continue
        check, _ = world.check(iso, loc, 15)
        if check not in ("ok", "offshore_ok"):
            held["coastline_conflict"] += 1
            continue
        record = dict(id="ihfc:" + uid, name=names[0], aliases=names[1:], country_iso3=iso,
                      country_basis=boundary, facility_type="well", location=loc, geo_check=check,
                      uwi=None, operator=None, owners=None, status_raw=None, field=None,
                      type_raw="Hydrocarbon", source_key="ihfc", reference_ids=[x["ID"] for x in rows],
                      references=sorted({x["publication_reference"] for x in rows}))
        candidates[loc["lon"], loc["lat"]].append(record)
    shards = defaultdict(list)
    for items in candidates.values():
        if len(items) != 1:
            held["shared_coordinates"] += len(items)
            continue
        site, = items
        shards[site["country_iso3"]].append(site)
    if sum(map(len, shards.values())) + sum(held.values()) != len(groups):
        raise ValueError("Incomplete IHFC partition")
    return dict(sorted(shards.items())), dict(held)
