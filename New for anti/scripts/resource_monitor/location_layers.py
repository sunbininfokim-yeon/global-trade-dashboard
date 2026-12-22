"""Shared public-domain province checks and historical USGS geological points."""
from io import BytesIO

from openpyxl import load_workbook
from pyogrio.raw import read
from shapely import Point, STRtree, from_wkb

from fetch_gem import SOURCES, verify
from usgs import EXCLUDED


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

    def lookup(self, lon, lat, prefix):
        hits = self.tree.query(Point(lon, lat), predicate="intersects")
        if len(hits) == 1:
            code = self.codes[hits[0]]
            if code and code.startswith(prefix + "-"):
                return code
        return None


def coal_checks(shard, provinces, prefix, regions):
    results = {}
    for site in shard:
        if site["facility_type"] != "coal_mine":
            continue
        loc = site["location"]
        label = site["detail"]["subnational"]
        expected = regions[label] if label else None
        actual = provinces.lookup(loc["lon"], loc["lat"], prefix) if loc["lon"] is not None else None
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


def country_ok(world, point, iso):
    hits = world.tree.query(point, predicate="intersects")
    return len(hits) == 1 and world.ids[hits[0]] == iso


def geology(cache, provinces, world, display, cross, scope, regions):
    path = checked(cache, "usgs_ree", "CC0-1.0")
    book = load_workbook(BytesIO(path.read_bytes()), data_only=True, read_only=True)
    result = {iso: dict(source_key="usgs_ree", commodity="rare_earths", points={}, held={}) for iso in scope}
    try:
        rows = iter(book["Sheet1"].values)
        header = next(rows)
        if header[1:13] != ("ID_No", "Name", "Name_Other", "Components", "Part_of", "Rec_Type",
                             "Rec_Note", "Country", "State_Prov", "Latitude", "Longitude", "Loc_Note"):
            raise ValueError("Review USGS rare earth columns")
        for raw in rows:
            row = dict(zip(header, raw))
            # These three original labels are outside the covered regions.
            if row["Country"] in {"Cabo Verde", "Antarctica", "China "}:
                continue
            iso = cross[row["Country"]]
            if iso not in scope:
                continue
            prefix = scope[iso]
            points, held = result[iso]["points"], result[iso]["held"]
            uid = str(row["ID_No"])
            if not uid.isdigit() or uid in held or uid in points:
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
            region = regions[iso][row["State_Prov"].strip()]
            if any(provinces.lookup(*xy, prefix) != region
                   or not all(country_ok(w, Point(*xy), iso) for w in (world, display))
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
    return result
