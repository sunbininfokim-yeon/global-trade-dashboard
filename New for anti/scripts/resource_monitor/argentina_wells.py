"""Reviewed Argentine well inventory from a pinned, public OGIM GeoPackage."""
from collections import Counter, defaultdict
from contextlib import closing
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


def download(folder):
    from fetch_gem import public_file
    verify_release(public_file({"download": LATEST}))
    folder.mkdir(exist_ok=True, parents=True)
    for part in PIN["ranges"]:
        offset, size = part["start"], part["bytes"]
        target = folder / str(offset)
        if target.is_file() and sha256(target.read_bytes()).hexdigest() == part["sha256"]:
            continue
        buf = subprocess.check_output(["curl", "--fail", "--location", "--silent", "--show-error",
                                       "--proto", "=https", "--max-time", "300", "--retry", "2",
                                       "--max-filesize", str(size), "--range", f"{offset}-{offset+size-1}", PIN["url"]])
        if len(buf) != size or sha256(buf).hexdigest() != part["sha256"]:
            raise ValueError(("Changed OGIM range", offset))
        target.write_bytes(buf)


def read_rows(folder):
    # Keep byte offsets unchanged for SQLite. Only the schema, catalog and reviewed
    # feature range are available. Do not scan unrelated GeoPackage layers.
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "subset.gpkg"
        with path.open("wb") as stream:
            stream.truncate(PIN["bytes"])
            for part in PIN["ranges"]:
                buf = (folder / str(part["start"])).read_bytes()
                if len(buf) != part["bytes"] or sha256(buf).hexdigest() != part["sha256"]:
                    raise ValueError(("OGIM range", part["start"]))
                stream.seek(part["start"])
                stream.write(buf)
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            crs = db.execute("SELECT geometry_type_name, srs_id FROM gpkg_geometry_columns WHERE table_name=?",
                             (TABLE,)).fetchall()
            refs = db.execute("SELECT src_name, src_type, country, has_wells FROM Data_Catalog WHERE src_id=105")
            if crs != [("POINT", 4326)] or refs.fetchall() != [
                    ("ARGENTINA SECRETARY OF ENERGY", "GOVERNMENT", "ARGENTINA", 1)]:
                raise ValueError("Review OGIM CRS and Argentine source")
            db.row_factory = sqlite3.Row
            rows = db.execute(f"SELECT * FROM {TABLE} WHERE fid BETWEEN ? AND ? ORDER BY fid",
                              (FIRST - 1, LAST + 1))
            for fid in range(FIRST - 1, LAST + 2):
                row = next(rows, None)
                if row is None or row["fid"] != fid:
                    raise ValueError(("Incomplete OGIM range", fid))
                if fid < FIRST or fid > LAST:
                    if row["COUNTRY"] == "ARGENTINA" or row["SRC_REF_ID"] == "105":
                        raise ValueError("Review OGIM range limits")
                    continue
                if (row["COUNTRY"] != "ARGENTINA" or row["SRC_REF_ID"] != "105" or row["SRC_DATE"] != "2025-02-04"
                        or row["CATEGORY"] != "OIL AND NATURAL GAS WELLS" or not row["FAC_ID"].isdigit()
                        or not row["FAC_NAME"] or row["FAC_NAME"] == "N/A"):
                    raise ValueError(("Review OGIM row", fid))
                yield row


def inventory(folder, world, display, offshore_check):
    rows = list(read_rows(folder))
    if any(len({r[k] for r in rows}) != len(rows) for k in ("OGIM_ID", "FAC_ID")):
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
        accepted.append({i for i, j in zip(idx, feature) if totals[i] == 1 and layer.ids[j] == "ARG"})
    held, shards = Counter(), defaultdict(list)
    for i, (r, (lon, lat)) in enumerate(zip(rows, coords)):
        if r["FAC_TYPE"] not in ("OIL", "GAS"):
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
            if offshore_check(lon, lat) != "ARG":
                held["marine_boundary"] += 1
                continue
            check = "offshore_ok"
        else:
            raise ValueError(("OGIM setting", r["fid"]))
        tier = "active" if r["FAC_STATUS"] == "ACTIVE" else "other"
        if (tier == "active") != (r["OGIM_STATUS"] == "PRODUCING"):
            raise ValueError(("OGIM status", r["fid"]))
        path = f"ARG/{tier}-{r['OGIM_ID'] % 16:x}.json"
        shards[path].append(dict(id="ogim:" + str(r["OGIM_ID"]), source_id=r["FAC_ID"], row=r["fid"],
            source_key="ogim105", name=r["FAC_NAME"], country_iso3="ARG", facility_type="well",
            type_raw=r["FAC_TYPE"], operator=None if r["OPERATOR"] == "N/A" else r["OPERATOR"],
            status_raw=r["FAC_STATUS"], status_ogim=r["OGIM_STATUS"],
            location=dict(lon=lon, lat=lat, accuracy="unknown", setting=setting), geo_check=check))
    if len(rows) != sum(map(len, shards.values())) + sum(held.values()):
        raise ValueError("Argentina inventory reconciliation")
    return dict(shards), dict(held)
