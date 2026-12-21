"""Russian reference layers, separate from facility counts and reviewed decisions."""
from collections import Counter
from io import BytesIO

from openpyxl import load_workbook
from pyogrio.raw import read
from shapely import Point, STRtree, from_wkb

from fetch_gem import SOURCES, verify
from usgs import EXCLUDED

REGIONS = {
    "Kemerovo": "RU-KEM", "Sakha": "RU-SA", "Krasnoyarsk": "RU-KYA", "Khakassia": "RU-KK",
    "Zabaykalsky": "RU-ZAB", "Rostov": "RU-ROS", "Komi": "RU-KO", "Irkutsk": "RU-IRK",
    "Primorsky": "RU-PRI", "Novosibirsk": "RU-NVS", "Chukotka": "RU-CHU", "Buryatia": "RU-BU",
    "Amur": "RU-AMU", "Tyva": "RU-TY", "Khabarovsk": "RU-KHA", "Sakhalin": "RU-SAK",
    "Tuva": "RU-TY", "Magadan": "RU-MAG", "Khakassia Republic": "RU-KK", "Altay": "RU-ALT",
    "Kamchatka": "RU-KAM", "Komi Republic": "RU-KO", "Chelyabinsk": "RU-CHE", "Orenburg": "RU-ORE",
}
REE_REGIONS = {
    "Murmanskaya oblast'": "RU-MUR", "Khabarovskiy kray": "RU-KHA", "Krasnoyarskiy kray": "RU-KYA",
    "Respublika Buryatiya": "RU-BU", "Irkutskaya oblast'": "RU-IRK", "Respublika Tyva": "RU-TY",
    "Respublika Sakha": "RU-SA", "Respublika Kareliya": "RU-KR", "Primorskiy kray": "RU-PRI",
    "Zabaykal'skiy kray": "RU-ZAB", "Yeveryskaya avtonomnaya oblast'": "RU-YEV", "Tyva": "RU-TY",
    "Respublika Altay": "RU-AL", "Kamchatskaya kray": "RU-KAM", "Amurskaya oblast'": "RU-AMU",
    "Chelyabinskaya oblast'": "RU-CHE",
}
RIG_COVERAGE = dict(status="not_covered", value=None, source="Baker Hughes International Rig Count",
                    url="https://rigcount.bakerhughes.com/rig-count-faqs", checked="2026-12-21")


def checked(cache, key, license_name):
    src = SOURCES[key]
    path = cache / src["public_file"]
    verify(key, path.read_bytes())
    if src["license"] != license_name:
        raise ValueError("Review reuse conditions: " + key)
    return path


class Provinces:
    def __init__(self, cache):
        path = checked(cache, "ne10m_admin1", "Public domain")
        meta, _, raw, columns = read(str(path), columns=["iso_3166_2"])
        if meta["crs"] != "EPSG:4326" or list(meta["fields"]) != ["iso_3166_2"]:
            raise ValueError("Review Natural Earth admin 1")
        self.tree = STRtree(from_wkb(raw))
        self.codes, = columns

    def lookup(self, lon, lat):
        hits = self.tree.query(Point(lon, lat), predicate="intersects")
        if len(hits) == 1:
            code = self.codes[hits[0]]
            if code and code.startswith("RU-"):
                return code
        return None


def coal_checks(shard, provinces):
    results = {}
    for site in shard:
        if site["facility_type"] != "coal_mine":
            continue
        loc = site["location"]
        label = site["detail"]["subnational"]
        expected = REGIONS[label] if label else None
        actual = provinces.lookup(loc["lon"], loc["lat"]) if loc["lon"] is not None else None
        if loc["lon"] is None:
            state = "no_point"
        elif not actual:
            state = "ambiguous"
        elif not expected:
            state = "map_only"
        else:
            state = "ok" if actual == expected else "review"
        results[site["id"]] = dict(source_region=expected, map_region=actual, check=state)
    return dict(sorted(results.items()))


def country_ok(world, point):
    hits = world.tree.query(point, predicate="intersects")
    return len(hits) == 1 and world.ids[hits[0]] == "RUS"


def geology(cache, provinces, world, display, cross):
    path = checked(cache, "usgs_ree", "CC0-1.0")
    book = load_workbook(BytesIO(path.read_bytes()), data_only=True, read_only=True)
    points, held = {}, {}
    try:
        rows = iter(book["Sheet1"].values)
        header = next(rows)
        if header[1:13] != ("ID_No", "Name", "Name_Other", "Components", "Part_of", "Rec_Type",
                             "Rec_Note", "Country", "State_Prov", "Latitude", "Longitude", "Loc_Note"):
            raise ValueError("Review USGS rare earth columns")
        for raw in rows:
            row = dict(zip(header, raw))
            if row["Country"] != "Russian Federation":
                continue
            uid = str(row["ID_No"])
            if cross[row["Country"]] != "RUS" or not uid.isdigit() or uid in held or uid in points:
                raise ValueError(("Review USGS REE", uid))
            if EXCLUDED.search(str(row)) or not row["Ref_List"].strip():
                held[uid] = "source"
                continue
            # No city proxies or estimated positions. Hold all location notes for review.
            if row["Loc_Note"].strip():
                held[uid] = "location_note"
                continue
            lon, lat = row["Longitude"], row["Latitude"]
            coords = [(lon, lat), (round(lon, 5), round(lat, 5))]
            region = REE_REGIONS[row["State_Prov"].strip()]
            if any(provinces.lookup(*xy) != region or not all(country_ok(w, Point(*xy)) for w in (world, display))
                   for xy in coords):
                held[uid] = "boundary"
                continue
            if "REE" not in row["Commods"] or not row["Name"].strip():
                raise ValueError(("Review rare earth identity", uid))
            points[uid] = dict(name=row["Name"].strip(), region=region, feature_raw=row["Rec_Type"],
                               category_raw=row["Status"], production_raw=row["P_Status"],
                               parent_raw=row["Part_of"].strip() or None,
                               location=dict(lon=coords[1][0], lat=coords[1][1], accuracy="unknown"))
    finally:
        book.close()
    return dict(source_key="usgs_ree", commodity="rare_earths", points=points, held=held)


def build(cache, shard, world, display, cross):
    provinces = Provinces(cache)
    return dict(rig_count=RIG_COVERAGE, region_source="ne10m_admin1",
                coal_locations=coal_checks(shard, provinces),
                rare_earth_geology=geology(cache, provinces, world, display, cross))


def validate(data, shard):
    if data["rig_count"] != RIG_COVERAGE or data["region_source"] != "ne10m_admin1":
        raise ValueError("Review Russian rig or boundary source")
    mines = {s["id"]: s for s in shard if s["facility_type"] == "coal_mine"}
    notes = data["coal_locations"]
    if mines.keys() != notes.keys():
        raise ValueError("Incomplete coal geography")
    for fid, mine in mines.items():
        note = notes[fid]
        actual = note["map_region"]
        label = mine["detail"]["subnational"]
        expected = REGIONS[label] if label else None
        missing = mine["location"]["lon"] is None
        if (note["source_region"] != expected or (actual is None) != missing
                or (actual and actual not in REGIONS.values()) or note["check"] != (
                    "no_point" if missing else "map_only" if not expected else "ok" if actual == expected else "review")):
            raise ValueError(("Review coal region", fid))
    geo = data["rare_earth_geology"]
    pts = geo["points"]
    if (geo["source_key"] != "usgs_ree" or geo["commodity"] != "rare_earths"
            or len(pts) + len(geo["held"]) != 148 or pts.keys() & geo["held"].keys()
            or Counter(geo["held"].values()) != {"location_note": 36, "boundary": 1}):
        raise ValueError("Review REE coverage")
    coords = set()
    for uid, row in pts.items():
        loc = row["location"]
        xy = (loc["lon"], loc["lat"])
        if (not uid.isdigit() or not row["name"] or row["region"] not in REE_REGIONS.values()
                or xy in coords or loc["accuracy"] != "unknown" or not (-180 <= xy[0] <= 180 and 40 <= xy[1] <= 90)
                or any(round(v, 5) != v for v in xy)
                or row["category_raw"] not in {"Deposit", "Occurrence", "Occurrence(?)", "Showing", "Showing(?)"}
                or row["production_raw"] not in {"Producer", "No production", "No production(?)"}
                or set(row) != {"name", "region", "feature_raw", "category_raw", "production_raw",
                                "parent_raw", "location"}):
            raise ValueError(("Review rare earth point", uid))
        coords.add(xy)
