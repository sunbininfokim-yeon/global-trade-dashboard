"""Pinned public mine sites, rare-earth processing plants and country references."""
import csv
from collections import Counter
from io import BytesIO, StringIO

from openpyxl import load_workbook
from pypdf import PdfReader
from pyproj import Transformer

import site_fixes
from fetch_gem import SOURCES, verify
from regional import SUMMARY_REGIONS

# Exact source labels only. Unsupported by-products remain in the raw fields.
LABELS = {name: name for name in (
    "gold", "silver", "copper", "zinc", "nickel", "cobalt", "lithium", "bauxite",
    "lead", "tin", "manganese", "chromium", "graphite", "platinum")}
LABELS.update({"REE": "rare_earths", "lanthanides": "rare_earths", "PGE/PGM": "platinum", "platinum group metals": "platinum",
               "palladium": "platinum", "chromite": "chromium", "aluminium": "aluminum"})
PRODUCTS = tuple(sorted(set(LABELS.values())))
TYPES = {"metal_mine": ("icmm", PRODUCTS), "processing_plant": ("icmm", PRODUCTS),
         "smelter": ("icmm", PRODUCTS), "refinery": ("ga", ("rare_earths",))}
GA_IDS = {"575722": "Eneabba-REE", "929571": "Kalgoorlie-REE", "929584": "Minhub-REE-HMS",
          "929587": "Nolans-REE", "929589": "Onslow-REE"}
ICMM_COLUMNS = ("ICMMID", "Confidence Factor", "Mine Name", "Group Names", "Latitude", "Longitude",
                "Asset Type", "Country/region", "Region", "Primary Commodity",
                "Secondary Commodity", "Other Commodities")


def pinned(cache, key):
    src = SOURCES[key]
    raw = (cache / src["public_file"]).read_bytes()
    verify(key, raw)
    if src["license"] != "CC BY 4.0":
        raise ValueError(key + ": license_pending")
    return raw


def record(kind, uid, name, products, iso, lon, lat, details):
    key = TYPES[kind][0]
    source = {k: SOURCES[key][k] for k in ("dataset", "release", "url", "license")}
    if not name or not uid or not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError((key, uid))
    return dict(id=f"{key}:{uid}", name=name, facility_type=kind, commodities=products,
                country_iso3=iso, shared_with=[], location=dict(lon=round(lon, 5), lat=round(lat, 5),
                accuracy="approximate" if key == "icmm" else "unknown", setting="unknown"),
                status="unknown", status_raw=None, operator=None, owners=None,
                metrics=[], source=source, detail=details)


def icmm_site(row, iso):
    uid, confidence, name, group_names, lat, lon, asset, _, _, primary, secondary, other = row
    roles = [v.strip() for v in asset.split(";")]
    labels = [v.strip() for group in (primary, secondary, other) if group for v in group.split(";")]
    products = list(dict.fromkeys(LABELS[v] for v in labels if v in LABELS))
    details = dict(asset_type=asset, confidence=confidence, primary=primary,
                   secondary=secondary, other=other)
    if uid in site_fixes.COUNTRY:
        details["country_raw"] = site_fixes.COUNTRY[uid]["raw"]
    # Saudi Arabia joined REGIONS for GEM detail only. Its ICMM sites keep the scope of the first release, which
    # has no dedicated smelter such as Ras Al Khair (ICMM08715). Adding one is a separate, reviewed change.
    regional = any(iso in codes for name, codes in SUMMARY_REGIONS.items() if name != "saudi_arabia")
    if regional:
        details["group_names"] = [v.strip() for v in (group_names or "").split(";") if v.strip()]
        # These two IDs also have explicit nickel ore or refined nickel observations.
        if uid in {"ICMM08120", "ICMM08824"} and primary == "ferronickel":
            products = ["nickel", *products]
    if "rare_earths" in products:
        details["rare_earth_role"] = ("primary" if primary == "REE" else
                                      "secondary" if secondary == "REE" else "other")
    # Primary GEM categories can represent the same site or several grouped mines.
    if primary in {"coal", "iron", "steel"} or "Steel Plant" in roles:
        return None
    if "Mine" in roles and products:
        return record("metal_mine", uid, name, products, iso, lon, lat, details)
    if regional and products:
        if "Smelter" in roles:
            return record("smelter", uid, name, products, iso, lon, lat, details)
        if roles == ["Plant"]:
            return record("processing_plant", uid, name, products, iso, lon, lat, details)
    if "Smelter" in roles and "rare_earths" in products:
        return record("smelter", uid, name, ["rare_earths"], iso, lon, lat, details)
    if primary == "REE" and roles == ["Plant"]:
        return record("processing_plant", uid, name, ["rare_earths"], iso, lon, lat, details)
    return None


def mine_sites(cache, cross, audit):
    book = load_workbook(BytesIO(pinned(cache, "icmm")), read_only=True, data_only=True)
    try:
        if not any("Creative Commons Attribution 4.0 International Licence (CC BY 4.0)" in str(v)
                   for row in book["About"].iter_rows(max_row=7, values_only=True) for v in row):
            raise ValueError("ICMM license_pending")
        rows = iter(book["Dataset Version 2"].values)
        if next(rows) != ICMM_COLUMNS:
            raise ValueError("ICMM headers changed")
        excluded = Counter()
        seen = set()
        covered = set()
        for row in rows:
            iso = site_fixes.country(row[0], row[2], cross[row[7]])
            if row[0] in seen:
                raise ValueError(row[0])
            seen.add(row[0])
            if "Mine" in row[6].split("; "):
                covered.add(iso)
            site = icmm_site(row, iso)
            if site is None:
                excluded[row[9]] += 1
                if row[10] == "REE":
                    audit["secondary_ree_excluded"].append(row[0])
            else:
                yield site
        audit.update(public_rows=len(seen), excluded_by_primary=dict(sorted(excluded.items())),
                     mine_country_rows=sorted(covered))
    finally:
        book.close()


def refineries(cache, cross):
    raw = pinned(cache, "ga")
    transformer = Transformer.from_crs(4283, 4326, always_xy=True, allow_ballpark=False)
    seen = set()
    for row in csv.DictReader(StringIO(raw.decode("cp1252"))):
        uid = row["ENO"]
        if uid not in GA_IDS:
            continue
        if uid in seen or row["PLANT_NAME"] != GA_IDS[uid] or row["PLANT_TYPE"] != "refinery":
            raise ValueError(uid)
        seen.add(uid)
        lon, lat = transformer.transform(float(row["LONG_GDA94"]), float(row["LAT_GDA94"]), errcheck=True)
        details = dict(subnational=row["STATE"], feedstock=row["COMMODITIES_PROCESSED"] or None,
                       process=None if row["PROCESSING_TYPE"] == "unknown" else row["PROCESSING_TYPE"],
                       products=row["PROCESSING_PRODUCTS"], asset_type=row["PLANT_TYPE"])
        f = record("refinery", uid, row["PLANT_NAME"], ["rare_earths"], cross["Australia"],
                   lon, lat, details)
        f["owners"] = [{"name": row["OWNERS"], "share_pct": None}] if row["OWNERS"] else None
        f["status_raw"] = row["PLANT_STATUS"]
        f["status"] = {"planned": "development", "under construction": "development"}[f["status_raw"]]
        yield f
    if seen != GA_IDS.keys():
        raise ValueError("Missing Australian refinery")


def refinery_references(cache, cross):
    # The IEA names owners, not uniquely geocoded units. Never count them as sites.
    page = " ".join(PdfReader(BytesIO(pinned(cache, "iea"))).pages[29].extract_text().split())
    if "IEA. CC BY 4.0." not in page or "refineries owned by" not in page:
        raise ValueError("IEA source changed")
    refs = {}
    for owner, country, label in [
        ("Lynas", "Malaysia", None), ("MP Materials", "United States", None),
        ("Viet Nam Rare Earth JSC (VTRE)", "Viet Nam", None), ("Solvay", "France", None),
        ("Neo Performance Materials", "Estonia", "Silmet")
    ]:
        phrase = f"{owner} in " + ("the " if country == "United States" else "") + country
        if phrase + (f" ({label})" if label else "") not in page:
            raise ValueError(owner)
        refs[cross[country]] = dict(owner=owner, name=label, source_key="iea", page=30)
    return refs


EXTRA_PRODUCTS = {"AUS": ("uranium_ore",), "NAM": ("uranium_ore",), "NER": ("uranium_ore",), "RUS": ("uranium_ore",),
                  "KAZ": ("uranium_ore",), "UZB": ("uranium_ore",), "UKR": ("uranium_ore",),
                  "CAN": ("uranium_ore",), "USA": ("uranium_ore",), "CHN": ("uranium_ore",), "IND": ("uranium_ore",),
                  "CZE": ("uranium_ore",), "DEU": ("uranium_ore",)}


def metal_index(items, iso, facilities, covered):
    sites = [f for f in facilities if f["facility_type"] in TYPES]
    for product in PRODUCTS + EXTRA_PRODUCTS.get(iso, ()):
        matches = [f for f in sites if product in f["commodities"]]
        if matches:
            items[product] = dict(count=len(matches), status="ok",
                                  types=dict(sorted(Counter(f["facility_type"] for f in matches).items())))
        else:
            items[product] = dict(count=None, status="none_in_source" if iso in covered and product in PRODUCTS else "not_covered")
