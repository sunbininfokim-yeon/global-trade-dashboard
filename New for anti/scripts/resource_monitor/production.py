"""Reviewed facility links and separate annual ore, contained metal and product series."""
import csv
import re
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from io import BytesIO, TextIOWrapper
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from metals import PRODUCTS, TYPES, pinned
from regional import REGIONS
from latin_america import HISTORY_LINKS as LATIN_HISTORY
from usgs import EXCLUDED
from africa import HISTORY_LINKS as AFRICAN_HISTORY
from russia import HISTORY_LINKS as RUSSIAN_HISTORY

HISTORY_LINKS = {**LATIN_HISTORY, **AFRICAN_HISTORY, **RUSSIAN_HISTORY}

# Source facility ID -> ICMM ID, ISO3 and exact source name. Never match by distance.
LINKS = {
    **HISTORY_LINKS,
    "COM00086.00": ("ICMM07969", "IDN", "Bakan"),
    "COM00104.00": ("ICMM07983", "IDN", "Batu Hijau"),
    "COM00192.00": ("ICMM21653", "PHL", "Cagdianao"),
    "COM00290.00": ("ICMM08120", "IDN", "COR Industri Indonesia"),
    "COM00333.00": ("ICMM08148", "PHL", "Didipio"),
    "COM00417.00": ("ICMM08219", "PHL", "FNI Cagdianao"),
    "COM00433.00": ("ICMM08231", "ARE", "Fujairah Refinery"),
    "COM00490.00": ("ICMM13480", "IDN", "Gosowong"),
    "COM00496.00": ("ICMM08280", "IDN", "Grasberg"),
    "COM00541.00": ("ICMM08312", "PHL", "Hinatuan"),
    "COM00629.00": ("ICMM08382", "IDN", "Kelian"),
    "COM00645.00": ("ICMM08397", "IDN", "Kijang"),
    "COM00779.00": ("ICMM08500", "IDN", "Martabe"),
    "COM00973.00": ("ICMM08648", "MYS", "Penjom"),
    "COM01044.00": ("ICMM08706", "IDN", "PT Smelting"),
    "COM01086.00": ("ICMM21712", "PHL", "Rio Tuba"),
    "COM01151.00": ("ICMM08778", "LAO", "Sepon"),
    "COM01158.00": ("ICMM08784", "IDN", "Seruyung"),
    "COM01185.00": ("ICMM08802", "PHL", "Siana"),
    "COM01204.00": ("ICMM08820", "OMN", "Sohar"),
    "COM01208.00": ("ICMM08824", "IDN", "Sorowako"),
    "COM01241.00": ("ICMM08850", "EGY", "Sukari"),
    "COM01248.00": ("ICMM22553", "PHL", "Taganito"),
    "COM01268.00": ("ICMM08869", "IDN", "Tayan"),
    "COM01300.00": ("ICMM08888", "IDN", "Tujuh Bukit"),
}
ROOT = "open_database_mining/data/"
ORES = {"O.Al": "bauxite", "O.Au": "gold", "O.Ni": "nickel", "O.Cu": "copper"}
METAL = {"Me.Co": "cobalt", "Me.Pb": "lead", "Me.Zn": "zinc", "Me.Sn": "tin",
         "Me.Au": "gold", "Me.Ag": "silver", "Me.Cu": "copper", "Me.Ni": "nickel"}
OUTPUT = {"Refined Zinc": "zinc", "Refined Gold": "gold", "Copper Cathode": "copper",
          "Blister copper": "copper", "Copper Anode": "copper",
          "Copper rods": "copper", "Copper anode": "copper", "Copper cathode": "copper",
          "Aluminium": "aluminum", "Refined gold": "gold", "Refined Silver": "silver",
          "Refined Nickel": "nickel"}
UNVERIFIED = re.compile(r"estimat|proxy|calculat|adjust|partial year", re.I)


def read_rows(archive, table):
    with archive.open(ROOT + table + ".csv") as stream:
        yield from csv.DictReader(TextIOWrapper(stream, encoding="utf-8-sig"))


def link_sites(archive, cross, shards):
    # Only query the pinned database's ID, name and country, never its geometry.
    with TemporaryDirectory() as tmp:
        path = Path(tmp) / "facilities.gpkg"
        path.write_bytes(archive.read(ROOT + "facilities.gpkg"))
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            sites = {}
            for uid, name, country in db.execute("SELECT facility_id, facility_name, country FROM facilities"):
                iso = cross[country]
                if uid not in LINKS:
                    continue
                target, expected, label = LINKS[uid]
                if uid in sites or iso != expected or name != label:
                    raise ValueError((uid, iso, name))
                site, = [f for f in shards[iso] if f["id"] == "icmm:" + target]
                if name not in [site["name"], *site["detail"].get("group_names", [])]:
                    raise ValueError((uid, site["name"]))
                sites[uid] = site
    if sites.keys() != LINKS.keys() or len({s["id"] for s in sites.values()}) != len(sites):
        raise ValueError("Incomplete or duplicate mine crosswalk")
    return sites


def series(table, row, materials):
    if table == "minerals":
        code = row["material"]
        return ORES.get(code), "Ore mined / " + materials[code]
    if table == "commodities":
        code = row["commodity"]
        return METAL.get(code), "Mass of commodity contained in material / " + materials[code] + (
            " / " + materials[row["material"]] if row["material"] else "")
    return OUTPUT.get(row["output"]), "Mass of output materials / " + row["output"]


def attach_history(cache, cross, shards, audit):
    excluded = defaultdict(list)
    used = {}
    seen = set()
    with ZipFile(BytesIO(pinned(cache, "jasansky"))) as archive:
        sites = link_sites(archive, cross, shards)
        materials = {r["material_id"]: r["material_name"] for r in read_rows(archive, "material_ids")}
        reports = {r["source_id"]: r for r in read_rows(archive, "source_ids")}
        # Keep dated company statements verbatim. They do not prove current ownership.
        for row in read_rows(archive, "ownership"):
            uid = row["facility_id"]
            if uid not in sites:
                continue
            ref = reports[row["source_id"]]
            if (row["comment"] or not row["owners"] or EXCLUDED.search(str(ref) + str(row))
                    or UNVERIFIED.search(ref["sources"]) or not ref["sources"]
                    or not ref["source_urls"].startswith(("http://", "https://"))):
                excluded["ownership_source"].append("ownership:" + row["id"])
                continue
            sites[uid]["detail"].setdefault("owner_history", []).append(dict(
                year=int(row["year"]), owners_raw=row["owners"], operators_raw=row["operators"] or None,
                source_key="jasansky", facility_id=uid, row="ownership:" + row["id"],
                report_id=row["source_id"], title=ref["sources"], urls=ref["source_urls"]))
        for table in ("minerals", "commodities", "processing"):
            column = "output_value_tonnes" if table == "processing" else "value_tonnes"
            for row in read_rows(archive, table):
                uid = row["facility_id"]
                if uid not in sites or not row[column] or row.get("type", "Ore mined") != "Ore mined":
                    continue
                site = sites[uid]
                report = reports[row["source_id"]]
                ref = table + ":" + row["id"]
                # Regional sources include calculated totals, third-party ore, gold
                # equivalents and proxies from Canadian refining of Cuban material.
                if uid in HISTORY_LINKS and row["comment"].strip() not in ("", "run-of-mine production"):
                    excluded["unreviewed_or_derived_history"].append(ref)
                    continue
                if EXCLUDED.search(str(report)) or UNVERIFIED.search(report["sources"] + " " + row["comment"]):
                    excluded["source_or_comment"].append(ref)
                    continue
                product, basis = series(table, row, materials)
                if product not in site["commodities"]:
                    excluded["unsupported_or_unmatched_product"].append(ref)
                    continue
                year = int(row["year"])
                period = row["reporting_period"] or None
                identity = (uid, product, year, basis, period)
                if identity in seen or not report["sources"] or not report["source_urls"].startswith(("http://", "https://")):
                    raise ValueError(ref)
                seen.add(identity)
                used[row["source_id"]] = dict(title=report["sources"],
                                              urls=[u.strip() for u in report["source_urls"].split(";")])
                site["metrics"].append(dict(kind="production", value=float(row[column]), unit="t",
                    year=year, basis=basis, commodity=product, reporting_period=period,
                    source_key="jasansky", facility_id=uid, row=ref, report_id=row["source_id"]))
    if any(not site["metrics"] for site in sites.values()):
        raise ValueError("No usable observations for a reviewed link")
    audit["production_exclusions"] = dict(excluded)
    return dict(sorted(used.items()))


def regional_metals(shards, references):
    result = {}
    for region, scope in REGIONS.items():
        items = [f for iso in scope for f in shards.get(iso, []) if f["facility_type"] in TYPES]
        products = {}
        for commodity in PRODUCTS + (("uranium_ore",) if region in ("africa", "russia") else ()):
            selected = [f for f in items if commodity in f["commodities"]]
            values = [m for f in selected for m in f["metrics"] if m["commodity"] == commodity]
            products[commodity] = dict(
                facilities=len(selected) or None, status="ok" if selected else "none_in_source",
                countries=sorted({f["country_iso3"] for f in selected}),
                production_status="ok" if values else "none_in_source",
                observations=len(values) or None, years=sorted({m["year"] for m in values}))
        result[region] = dict(types=dict(Counter(f["facility_type"] for f in items)),
            geo=dict(Counter(f["geo_check"] for f in items)), products=products,
            facilities_with_history=sorted(f["id"] for f in items if f["metrics"]),
            refinery_references=sorted(set(scope) & references.keys()))
    return result
