"""Reviewed well inventories from a pinned, public OGIM GeoPackage."""
from collections import Counter, defaultdict
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
from tempfile import TemporaryDirectory

import shapely

PIN = json.loads(Path(__file__).with_name("ogim_argentina.json").read_text())
LATEST = "https://zenodo.org/api/records/24505991/versions/latest"
TABLE = "Oil_and_Natural_Gas_Wells"
FIRST, LAST = 22164, 106643
CITATION = ("O'Brien et al. (2026), Oil and Gas Infrastructure Mapping (OGIM) database v3.1. "
            "Environmental Defense Fund and MethaneSAT, LLC. https://doi.org/10.5281/zenodo.24505991")


def verify_release(raw):
    doc = json.loads(raw)
    meta = doc["metadata"]
    file, = doc["files"]
    if (doc["id"] != PIN["record"] or meta["doi"] != PIN["doi"] or meta["license"]["id"] != "cc-by-4.0"
            or file["size"] != PIN["bytes"] or file["checksum"] != PIN["catalog_checksum"]
            or file["links"]["self"] != PIN["url"]):
        raise ValueError("Review new OGIM release, terms, sources and byte ranges")


def download(folder, pin=PIN):
    from fetch_gem import public_file
    if any(pin[k] != PIN[k] for k in ("record", "doi", "url", "bytes", "catalog_checksum", "license")):
        raise ValueError("OGIM releases differ")
    verify_release(public_file({"download": LATEST}))
    folder.mkdir(exist_ok=True, parents=True)
    for part in pin["ranges"]:
        offset, size = part["start"], part["bytes"]
        target = folder / str(offset)
        if target.is_file() and sha256(target.read_bytes()).hexdigest() == part["sha256"]:
            continue
        buf = subprocess.check_output(["curl", "--fail", "--location", "--silent", "--show-error",
                                       "--proto", "=https", "--max-time", "300", "--retry", "2",
                                       "--max-filesize", str(size), "--range", f"{offset}-{offset+size-1}", pin["url"]])
        if len(buf) != size or sha256(buf).hexdigest() != part["sha256"]:
            raise ValueError(("Changed OGIM range", offset))
        target.write_bytes(buf)


# Source, name, country, as-of date and inclusive feature bounds in this release.
SOURCES = {
    "ARG": (105, "ARGENTINA SECRETARY OF ENERGY", "ARGENTINA", "2025-02-04", FIRST, LAST),
    "BOL": (121, "GEOBOLIVIA", "BOLIVIA", "2024-07-11", 169049, 171042),
    "MEX": (223, "COMISIÓN NACIONAL DE HIDROCARBUROS", "MEXICO", "2025-02-02", 1996129, 2030402),
    "PER": (133, "PERUPETRO", "PERU", "2022-01-01", 3157509, 3174425),
}


@contextmanager
def subset(folder, pin):
    # Keep byte offsets unchanged for SQLite. Only the schema, catalog and reviewed
    # feature range are available. Do not scan unrelated GeoPackage layers.
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "subset.gpkg"
        with path.open("wb") as stream:
            stream.truncate(pin["bytes"])
            for part in pin["ranges"]:
                buf = (folder / str(part["start"])).read_bytes()
                if len(buf) != part["bytes"] or sha256(buf).hexdigest() != part["sha256"]:
                    raise ValueError(("OGIM range", part["start"]))
                stream.seek(part["start"])
                stream.write(buf)
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            crs = db.execute("SELECT geometry_type_name, srs_id FROM gpkg_geometry_columns WHERE table_name=?",
                             (TABLE,)).fetchall()
            if crs != [("POINT", 4326)]:
                raise ValueError("Review OGIM CRS")
            db.row_factory = sqlite3.Row
            yield db


def check_source(db, src, agency, country):
    refs = db.execute("SELECT src_name, src_type, country, has_wells FROM Data_Catalog WHERE src_id=?", (src,))
    if [tuple(r) for r in refs] != [(agency, "GOVERNMENT", country, 1)]:
        raise ValueError("Review OGIM source")


def read_rows(folder, iso="ARG"):
    src, agency, country, date, first, last = SOURCES[iso]
    with subset(folder, PIN) as db:
        check_source(db, src, agency, country)
        rows = db.execute(f"SELECT * FROM {TABLE} WHERE fid BETWEEN ? AND ? ORDER BY fid",
                          (first - 1, last + 1))
        for fid in range(first - 1, last + 2):
            row = next(rows, None)
            if row is None or row["fid"] != fid:
                raise ValueError(("Incomplete OGIM range", fid))
            if fid < first or fid > last:
                if row["COUNTRY"] == country or row["SRC_REF_ID"] == str(src):
                    raise ValueError("Review OGIM range limits")
                continue
            if (row["COUNTRY"] != country or row["SRC_REF_ID"] != str(src) or row["SRC_DATE"] != date
                    or row["CATEGORY"] != "OIL AND NATURAL GAS WELLS" or (iso == "ARG" and
                    (not row["FAC_ID"].isdigit() or not row["FAC_NAME"] or row["FAC_NAME"] == "N/A"))):
                raise ValueError(("Review OGIM row", fid))
            yield row


def inventory(folder, world, display, offshore_check, iso="ARG", historical=()):
    return checked_inventory(list(read_rows(folder, iso)), world, display, offshore_check, iso, historical)


def checked_inventory(rows, world, display, offshore_check, iso, historical):
    if len({r["OGIM_ID"] for r in rows}) != len(rows):
        raise ValueError("Repeated OGIM ID")
    source_ids = Counter(r["FAC_ID"] for r in rows if r["FAC_ID"] != "N/A")
    names = Counter(r["FAC_NAME"] for r in rows)
    if iso == "ARG" and len(source_ids) != len(rows):
        raise ValueError("Repeated Argentine ID")
    # Check the public attribute coordinates against the 2D GeoPackage geometry.
    # Nothing is reprojected, averaged or shifted to separate coincident points.
    for r in rows:
        geom = r["geom"]
        if (geom[:13] != b"GP\x00\x01\xe6\x10\x00\x00\x01\x01\x00\x00\x00"
                or struct.unpack("<dd", geom[13:]) != (r["LONGITUDE"], r["LATITUDE"])):
            raise ValueError(("OGIM geometry", r["fid"]))
    coords = [(round(r["LONGITUDE"], 5), round(r["LATITUDE"], 5)) for r in rows]
    counts = Counter(coords)
    points = shapely.points(coords)
    # The release already uses five decimal places. Check both maps as published.
    if any(xy != (r["LONGITUDE"], r["LATITUDE"]) for xy, r in zip(coords, rows)):
        raise ValueError("Review OGIM coordinate precision")
    accepted = []
    for layer in (world, display):
        idx, feature = layer.tree.query(points, predicate="intersects")
        totals = Counter(idx)
        accepted.append({i for i, j in zip(idx, feature) if totals[i] == 1 and layer.ids[j] == iso})
    held, shards = Counter(), defaultdict(list)
    for i, (r, (lon, lat)) in enumerate(zip(rows, coords)):
        if iso != "ARG":
            if (not known(r["FAC_NAME"]) or names[r["FAC_NAME"]] > 1
                    or source_ids[r["FAC_ID"]] > 1 or (lon, lat) in historical):
                held["identity_or_historical_overlap"] += 1
                continue
        if iso == "ARG" and r["FAC_TYPE"] not in ("OIL", "GAS"):
            held["other_or_unknown_type"] += 1
            continue
        if counts[lon, lat] != 1:
            held["shared_coordinates"] += 1
            continue
        setting = r["ON_OFFSHORE"].lower()
        if setting == "onshore":
            if not all(i in ids for ids in accepted):
                held["boundary"] += 1
                continue
            check = "ok"
        elif setting == "offshore":
            if offshore_check(lon, lat) != iso:
                held["marine_boundary"] += 1
                continue
            check = "offshore_ok"
        else:
            raise ValueError(("OGIM setting", r["fid"]))
        tier = "active" if r["FAC_STATUS"] == "ACTIVE" else "other"
        if iso == "ARG" and (tier == "active") != (r["OGIM_STATUS"] == "PRODUCING"):
            raise ValueError(("OGIM status", r["fid"]))
        if iso != "ARG":
            tier = "inventory"
        path = f"{iso}/{tier}-{r['OGIM_ID'] % 16:x}.json"
        shards[path].append(dict(id="ogim:" + str(r["OGIM_ID"]), source_id=known(r["FAC_ID"]), row=r["fid"],
            source_key="ogim" + r["SRC_REF_ID"], name=r["FAC_NAME"], country_iso3=iso, facility_type="well",
            type_raw=known(r["FAC_TYPE"]), operator=known(r["OPERATOR"]),
            status_raw=known(r["FAC_STATUS"]), status_ogim=known(r["OGIM_STATUS"]),
            location=dict(lon=lon, lat=lat, accuracy="unknown", setting=setting), geo_check=check))
    if len(rows) != sum(map(len, shards.values())) + sum(held.values()):
        raise ValueError("OGIM inventory reconciliation")
    return dict(shards), dict(held)


def known(value):
    # Some Peru company strings contain mojibake. Do not guess a spelling.
    return None if not value or value == "N/A" or any(c in value for c in "├┬�") else value
