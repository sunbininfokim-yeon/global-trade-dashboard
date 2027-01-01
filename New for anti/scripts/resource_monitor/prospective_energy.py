#!/usr/bin/env python3
"""Energy layers of the regional resource potential data (companion of prospective.py).

    oil_gas_us.json        conventional units of the United States
    oil_gas_update.json    conventional units outside the US, reassessed since 2012
    unconventional.json    continuous (shale, tight, coalbed) and gas hydrate units
    shale_eia_2013.json    EIA/ARI shale basins: a table, the source has no boundaries
    coal_basins.json       coal fields and coal-bearing areas, boundaries only
    oil_gas.json           only iso3 of the units that lie entirely at sea
    maritime_claims.json   units in waters claimed by more than one country

Undiscovered, technically recoverable amounts are not reserves, and nothing here
adds units, percentiles or means. USGS reuses unit codes for different areas, so
a polygon is joined to a result only within one publication, or when code and
name both agree.

    python prospective_energy.py --fetch     download the originals first
    python prospective_energy.py             rebuild every file from the cache
"""
import argparse
import csv
import difflib
import functools
import io
import itertools
import json
import re
import subprocess
import time
import zipfile
from pathlib import Path

import numpy as np
import openpyxl
import pyproj
import shapely

import prospective as base
from prospective import OUT, VERSION, clean, geojson, number, table, unzip, write

HERE = Path(__file__).resolve().parent
CACHE = Path.home() / ".cache/resource_monitor/prospective_energy"
INPUTS = json.loads((HERE / "prospective_energy_inputs.json").read_text(encoding="utf-8"))
BASE = "https://www.sciencebase.gov/catalog"
BUCKET = "https://prod-is-usgs-sb-prod-publish.s3.amazonaws.com"  # public files of the releases
PUBS = "https://pubs.usgs.gov/publication/"
FOLDERS = ("59cab03de4b017cf314094df", "601c5893d34e94a4b9fc2742")
SUMMARY = "69cabc4fb66b01c9d489716d"
PLAYS_1995 = "664dfafad34e702fe8743ae3"
# Folder items that hold assessment unit polygons; the rest are wells, cores and so on.
WANTED = re.compile(r"assessment units?\b|unit boundaries|shale unconventional", re.I)
UNWANTED = re.compile(r"hydrogen index|water and proppant|petroleum system unit|2009-2011 world|circum-arctic|"
                      r"cells|regions of oil", re.I)
DDS = "https://pubs.usgs.gov/dds/dds-069/"
DDS_MAPS = {"shale_gas.zip": DDS + "dds-069-z/downloads/datafiles/ShaleGasAU2012shp.zip",
            "tight_gas.zip": DDS + "dds-069-hh/downloads/Datafiles/Shapefiles.zip",
            "coalbed_gas.zip": DDS + "dds-069-ii/downloads/Datafiles/CoalbedGas2014shp.zip",
            "continuous_oil.zip": DDS + "dds-069-jj/downloads/Datafiles/ContinuousOil2014shp.zip"}
EIA_PAGE = "https://www.eia.gov/analysis/studies/worldshalegas/"
EIA_XLSX = EIA_PAGE + "xls/Attachments_A_B_by_Country_ARI_EIA_World_Shale_Resources_122914.xlsx"
EEZ_URL = ("https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0"
           "&request=GetFeature&typeName=MarineRegions:eez&outputFormat=SHAPE-ZIP")
OF = "https://pubs.usgs.gov/of/"
COAL_FILES = {
    "americas.zip": OF + "2008/1257/Americas_coal.zip", "africa.zip": OF + "2008/1258/Africa_coal.zip",
    "us.zip": OF + "2012/1205/Downloads/GIS.zip",
    "china.zip": OF + "2014/1219/downloads/AllChinaCoalMiningAreas.zip",
    "india.zip": OF + "2011/1296/downloads/IndiaBangladeshOFR.zip",
    "mongolia.zip": OF + "2015/1144/downloads/ofr20151144_mongolia-coal-areas-basins-provinces.zip",
    **{f"fsu/{n}.{e}": OF + f"2001/ofr-01-104/fsucoal/views/shapes/{n}.{e}"
       for n in ("terr", "deposit") for e in ("shp", "shx", "dbf")}}
CODE_FIELDS = ("ASSESSCODE", "AUCODE", "AU_CODE", "ASSESS_COD", "AU_NUM", "ASSESSAREACODE")
NAME_FIELDS = ("ASSESSNAME", "AUNAME", "AU_NAME", "ASSESSNAM", "ASSESS_NAM")
KINDS = {"Shale Oil": "shale_oil", "Shale Gas": "shale_gas", "Tight Gas": "tight_gas",
         "Coalbed Gas": "coalbed_gas", "Continuous Oil": "continuous_oil", "Continuous Gas": "continuous_gas",
         "Gas Hydrate": "gas_hydrate", "Biogenic Gas": "biogenic_gas",
         "Mixed Continuous Gas and Oil": "continuous_oil_gas", "Continuous": "continuous", "": "continuous"}
# Total petroleum systems, quarter-mile cells and province outlines carry codes of their own.
NOT_UNITS = r"^tps|_tps|cells?(\d|$)|bndg?$"
# Fact Sheet numbers mistyped in the summary table: Appalachian 2002 and Eagle Ford 2010.
MISTYPED = {"fs20090003": "fs00903", "fs20112020": "fs20113020"}
# Report of a release whose item page does not link it.
ITEM_PAPERS = {"65c40658d34ef4b119cae97b": {"fs20153078"}}
# Same code and same 2002 assessment, printed under a longer name.
SAME_UNIT = {"50650281": "Warrior Basin"}
# Still marked CURRENT in the summary table, but FS 2025-3023 says it reassessed these two.
SUPERSEDED = {"50370201": "fs20253023", "50370261": "fs20253023"}
# Four pairs of polygons are filed under each other's code: areas (km2) from the assessment forms.
SWAPPED = ({"38050101": 78452, "38050102": 47903},   # Bintuni, Salawati (also swapped in DDS 69-FF)
           {"31440401": 143046, "31440501": 204187},  # Songliao syn-rift, post-rift
           {"52080106": 136853, "52080107": 143053},  # Southwest and Northwest Greenland
           {"60590101": 138045, "60590102": 47914})  # Magallanes platform, Andean structures
PRODUCTS = (("OIL", "MMB", "oil", "MMBO", "oil_field"), ("AG", "BCF", "gas", "BCFG", "oil_field"),
            ("AGL", "MMB", "ngl", "MMBNGL", "oil_field"), ("NAGAS", "BCF", "gas", "BCFG", "gas_field"),
            ("NAGL", "MMB", "ngl", "MMBNGL", "gas_field"))
TECHNICAL = "아직 찾지 못했고 기술적으로 회수 가능한 양이다. 경제성 있는 매장량이 아니다"


# ---------------------------------------------------------------- download

def curl(url, path, good=lambda p: p.stat().st_size > 0, seconds=240):
    """ScienceBase often stalls, so try several times and check what arrived."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    for attempt in range(8):
        if path.exists() and good(path):
            return
        done = subprocess.run(["curl", "-sfgL", "-C", "-", "-m", str(seconds), "-o", str(part), url])
        if done.returncode == 0:
            part.replace(path)
        time.sleep(0 if path.exists() else 3 * attempt)
    if not (path.exists() and good(path)):
        raise RuntimeError(f"Download failed: {url}")


def is_json(path):
    try:
        return bool(json.loads(path.read_text(encoding="utf-8")))
    except ValueError:
        return False


def item_files(item):
    files = item.get("files", []) + [f for x in item.get("facets", []) for f in x.get("files", [])]
    return {Path(f["name"]).name: f for f in files}


def fetch_items(cache):
    """Every item with unit polygons. Files missing from the public bucket are listed."""
    ids = {SUMMARY}
    for folder in FOLDERS:
        offset, total = 0, 1
        while offset < total:
            page = cache / f"lists/{folder}_{offset}.json"
            curl(f"{BASE}/items?parentId={folder}&format=json&max=50&offset={offset}&fields=title", page, is_json)
            data = json.loads(page.read_text(encoding="utf-8"))
            total, offset = data["total"], offset + 50
            ids |= {i["id"] for i in data["items"]
                    if WANTED.search(i["title"]) and not UNWANTED.search(i["title"])}
    skipped = []
    for key in sorted(ids | {PLAYS_1995}):
        info = cache / f"items/{key}/item.json"
        curl(f"{BASE}/item/{key}?format=json", info, is_json)
        files = item_files(json.loads(info.read_text(encoding="utf-8")))
        shapes = any(n.lower().endswith(".shp") for n in files)
        for name, f in files.items():
            if not re.search(r"\.(shp|shx|dbf|prj|csv|xlsx" + ("" if shapes else "|zip") + r")$", name, re.I):
                continue
            # Newer files sit in the public USGS bucket; their item address only opens a web page.
            url = f["url"] if f["url"].startswith(BASE) and not f["url"].endswith("__s3__") else f"{BUCKET}/{key}/{name}"
            try:
                curl(url, info.parent / name, seconds=1500 if f["size"] > 1e8 else 240)
            except RuntimeError:
                if not url.startswith(BUCKET):
                    raise
                skipped.append(f"{key}/{name}")
    write(cache / "skipped.json", skipped)


def fetch(cache):
    fetch_items(cache)
    for folder, files in (("dds", DDS_MAPS), ("coal", COAL_FILES)):
        for name, url in files.items():
            curl(url, cache / folder / name)
    curl(EIA_XLSX, cache / "eia.xlsx")
    curl(EEZ_URL, cache / "eez.zip", seconds=1500)


# ---------------------------------------------------------------- polygons

@functools.lru_cache
def transformer(crs):
    return pyproj.Transformer.from_crs(crs, "EPSG:4326", always_xy=True)


def lonlat(geom, crs):
    """WGS 84. NAD 83 is left as it is: the difference is about a metre."""
    if crs in ("EPSG:4326", "EPSG:4269"):
        return geom
    to = transformer(crs)
    return clean(shapely.transform(geom, lambda p: np.column_stack(to.transform(p[:, 0], p[:, 1]))))


def unit_code(value):
    code = re.sub(r"\.0$", "", str(value)).strip()
    return "50" + code if len(code) == 6 else code


def read_units(path):
    """(code, name) -> row numbers in a shapefile. Polygons are read only when used."""
    meta, _, rows = table(path, None, read_geometry=False)
    fields = {f.upper(): f for f in meta["fields"]}
    code = next((fields[f] for f in CODE_FIELDS if f in fields), None)
    name = next((fields[f] for f in NAME_FIELDS if f in fields), None)
    if not code or "Polygon" not in (meta["geometry_type"] or ""):
        return {}
    units = {}
    for i, row in enumerate(rows):
        label = " ".join(str(row[name] or "").split()) if name else ""
        units.setdefault((unit_code(row[code]), label), []).append(i)
    return units


def read_polygon(unit):
    """A unit may come in several rows."""
    meta, wkb, _ = table(unit["path"], None, columns=[])
    parts = [lonlat(clean(g), meta["crs"]) for g in shapely.from_wkb(wkb[unit["rows"]]) if g is not None and not g.is_empty]
    return shapely.union_all(parts) if len(parts) > 1 else parts[0]


def shapefiles(folder):
    for archive in folder.glob("*.zip"):
        if archive.name != "noga95.zip" and not archive.name.endswith(".gdb.zip"):
            unzip(archive)
    # One release (Bighorn 50340264) lacks an index file; the national maps have that unit.
    found = sorted(p for p in folder.rglob("*.shp") if not re.search(NOT_UNITS, p.stem, re.I)
                   and all(any(p.with_suffix(e).exists() for e in (x, x.upper())) for x in (".shx", ".dbf")))
    return found or [f"/vsizip/{p}" for p in sorted(folder.glob("*.gdb.zip"))]


def polygons(cache):
    """Unit code -> list of {item, papers, name, path, rows}, the separate releases first."""
    found = {}
    folders = sorted((cache / "items").iterdir(),
                     key=lambda p: (json.loads((p / "item.json").read_text())["parentId"] != FOLDERS[0], p.name))
    sources = []
    for folder in folders:
        item = json.loads((folder / "item.json").read_text(encoding="utf-8"))
        papers = {link["uri"].rsplit("/", 1)[-1] for link in item.get("webLinks", [])}
        papers |= ITEM_PAPERS.get(folder.name, set())
        sources += [(folder.name, papers, p) for p in shapefiles(folder)]
    sources += [("dds", set(), p) for p in shapefiles(cache / "dds")]
    for key, papers, path in sources:
        for (code, name), rows in read_units(path).items():
            found.setdefault(code, []).append({"item": key, "papers": papers, "name": name,
                                               "path": path, "rows": rows})
    return found


def plain(name):
    name = re.sub(r"[^a-z0-9]+", " ", name.lower())
    return re.sub(r"\b(au|assessment unit)\b", "", name).strip()


def same_name(a, b):
    a, b = plain(a), plain(b)
    # GIS names are often cut short.
    return bool(a and b) and (difflib.SequenceMatcher(None, a, b).ratio() >= 0.85
                              or min(len(a), len(b)) >= 25 and (a.startswith(b) or b.startswith(a)))


def paper(remarks):
    """Publication index id from a remark such as 'FS2018-3019'."""
    found = re.search(r"FS ?(\d{4})-(\d{4,5})\b", remarks)
    if not found:
        return None
    year, rest = found.groups()
    key = "fs" + (rest if len(rest) == 5 else year + rest)
    return MISTYPED.get(key, key)


# ---------------------------------------------------------------- results

def result_rows(path):
    if path.suffix == ".xlsx":
        # One sheet has a million formatted but empty rows: stop at the first empty one.
        sheet = openpyxl.load_workbook(path, data_only=True, read_only=True).worksheets[0]
        rows = [["" if v is None else str(v) for v in r]
                for r in itertools.takewhile(any, sheet.iter_rows(values_only=True))]
    else:
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("cp1252")
        rows = list(csv.reader(io.StringIO(text)))
    head = [h.strip() for h in rows[0]]
    return [{k: v.strip() for k, v in zip(head, r)} for r in rows[1:] if any(r)]


def amount(text):
    text = (text or "").replace(",", "").strip()
    return number(round(float(text), 6)) if text else None


def estimates(row):
    found = []
    for prefix, suffix, commodity, unit, field in PRODUCTS:
        mean = amount(row.get(f"{prefix}_MN_{suffix}"))
        if mean is not None:
            q = {k: amount(row.get(f"{prefix}_{f}_{suffix}")) for k, f in (("p95", "F95"), ("p50", "F50"), ("p5", "F5"))}
            found.append({"commodity": commodity, "mean": mean, "p95": q["p95"], "p90": None, "p50": q["p50"],
                          "p10": None, "p5": q["p5"], "unit": unit, "field_type": field})
    # The summary table also writes 0 where the Fact Sheet shades a cell as not applicable: gas-field
    # columns of an oil unit and the reverse. Those go; every other 0 is a printed result and stays.
    absent = {"Oil": "gas_field", "Gas": "oil_field"}.get(row.get("ACCUMTYPE"))
    return [e for e in found if e["field_type"] != absent or any(e[k] for k in ("mean", "p95", "p50", "p5"))]


def is_continuous(row):
    if row["RESERVOIRTYPE"] or row["ASSESSMETHOD"]:
        return row["ASSESSMETHOD"] == "Continuous" or row["RESERVOIRTYPE"] not in ("Conventional", "")
    # Not assessed and no type given: USGS numbers continuous units from 61 up.
    return len(row["ASSESSAREACODE"]) == 8 and int(row["ASSESSAREACODE"][-2:]) >= 61


def unit_properties(row, iso3, url, offshore=None):
    values = estimates(row)
    reason = None
    if not values:
        said = "Not quantitatively assessed" in row.get("REMARKS", "")
        reason = ("정량 평가를 하지 않은 구역 (원문 Not quantitatively assessed)" if said
                  else "원문 결과표에 추정치가 없는 구역 (사유 없음)")
    name = re.sub(r" (AU|Assessment Unit)$", "", " ".join(row["ASSESSAREANAME"].split()))
    return {"name": name, "iso3": iso3,
            "kind": KINDS[row["RESERVOIRTYPE"]] if is_continuous(row) else "petroleum",
            "assessed_year": int(row["ASSESSYEAR"]), "offshore": offshore, "identified": [],
            "undiscovered": values, "not_assessed": reason, "source_url": url}


def latest(rows):
    """One row per code: the summary table keeps 2016 rows whose code was reused in 2025."""
    best = {}
    for row in rows:
        kept = best.get(row["ASSESSAREACODE"])
        if kept is None or int(row["ASSESSYEAR"]) > int(kept["ASSESSYEAR"]):
            best[row["ASSESSAREACODE"]] = row
    return list(best.values())


def us_units(cache, shapes):
    """Current United States results joined to polygons; returns features and what has none."""
    rows = latest(result_rows(cache / f"items/{SUMMARY}/Tbl_ResourceSummary_AU.csv"))
    blocked = json.loads((cache / "skipped.json").read_text(encoding="utf-8"))
    pending = set()
    for key in {b.split("/")[0] for b in blocked if b.endswith(".shp")}:
        folder = cache / "items" / key
        if not shapefiles(folder):
            links = json.loads((folder / "item.json").read_text(encoding="utf-8")).get("webLinks", [])
            pending |= {link["uri"].rsplit("/", 1)[-1] for link in links if "/10.3133/" in link["uri"]}
    by_name = {}
    for options in shapes.values():
        for o in options:
            by_name.setdefault(plain(o["name"]), []).append(o)
    found, missing = [], []
    for row in rows:
        code, name, report = row["ASSESSAREACODE"], row["ASSESSAREANAME"], paper(row["REMARKS"])
        if row["STATUS"] != "CURRENT" or code in SUPERSEDED:
            continue
        if row["ASSESSYEAR"] == "1995":
            geom = play_polygon(cache, code)
        else:
            options = shapes.get(code, [])
            pick = next((o for o in options if report and report in o["papers"]), None)
            if pick is None and report not in pending:
                pick = next((o for o in options if same_name(o["name"], SAME_UNIT.get(code, name))), None)
                if pick is None:  # provinces were renumbered: exactly one unit has this name
                    twins = [o for o in by_name.get(plain(name), []) if o["name"]]
                    pick = twins[0] if len({o["item"] for o in twins}) == 1 else None
            geom = pick and read_polygon(pick)
        if geom is None:
            missing.append({"id": code, "name": name, "year": int(row["ASSESSYEAR"]), "report": report,
                            "reason": "host" if report in pending else "no_polygon"})
            continue
        url = PUBS + report if report else "https://doi.org/10.5066/P1S3OZWX"
        found.append((code, geom, row, unit_properties(row, ["USA"], url)))
    return found, missing


def play_polygon(cache, code):
    archive = cache / f"items/{PLAYS_1995}/noga95.zip"
    folder = cache / "plays1995"
    path = folder / f"pr{code}g.shp"
    if not path.exists():
        folder.mkdir(exist_ok=True)
        with zipfile.ZipFile(archive) as z:
            for name in z.namelist():
                if re.fullmatch(rf"pr{code}g\.(shp|shx|dbf|prj)", name.rsplit("/", 1)[-1]):
                    (folder / name.rsplit("/", 1)[-1]).write_bytes(z.read(name))
    if not path.exists():
        return None
    meta, wkb, _ = table(path, None)
    return shapely.union_all([lonlat(clean(g), meta["crs"] or "EPSG:4269") for g in shapely.from_wkb(wkb)])


def printed_row(code, unit, year, name):
    """A Fact Sheet transcription in the shape of a results table row."""
    row = {"ASSESSAREACODE": code, "ASSESSAREANAME": name, "ASSESSYEAR": str(year), "REMARKS": "",
           "ASSESSMETHOD": "Continuous" if int(code[-2:]) >= 61 else "Conventional"}
    row["RESERVOIRTYPE"] = "Conventional"
    if row["ASSESSMETHOD"] == "Continuous":
        row["RESERVOIRTYPE"] = next((k for k in KINDS if k and k in name), "Continuous Oil" if "Oil" in name else "")
    for key, (prefix, suffix, *_) in zip(("oil", "ag", "agl", "gas", "ngl"), PRODUCTS):
        for field, value in zip(("F95", "F50", "F5", "MN"), unit.get(key, ())):
            row[f"{prefix}_{field}_{suffix}"] = str(value)
    return row


def unswap(units):
    """Exchange polygons filed under the wrong code; stop if the source has been corrected."""
    geod = pyproj.Geod(ellps="WGS84")
    place = {u[0]: i for i, u in enumerate(units)}
    for pair in SWAPPED:
        a, b = (place[c] for c in pair)
        for i, expected in ((b, pair[units[a][0]]), (a, pair[units[b][0]])):
            if abs(abs(geod.geometry_area_perimeter(units[i][1])[0]) / 1e6 / expected - 1) > 0.07:
                raise ValueError(f"The source no longer swaps {tuple(pair)}")
        units[a], units[b] = ((units[a][0], units[b][1], *units[a][2:]), (units[b][0], units[a][1], *units[b][2:]))
    return units


def once(units):
    """Brazil and Cuba are in two releases of 2025-2026: keep the first when the results agree."""
    best = {}
    for unit in units:
        same = best.setdefault(unit[0], unit)
        if estimates(same[2]) != estimates(unit[2]):
            raise ValueError(f"Two different results for {unit[0]}")
    return list(best.values())


def world_units(cache, shapes):
    """Units outside the United States whose results and polygons were published together."""
    found, missing, inside = [], [], {}
    for o in (o for options in shapes.values() for o in options):
        inside.setdefault(o["item"], []).append(o)
    for folder in sorted((cache / "items").iterdir()):
        item = json.loads((folder / "item.json").read_text(encoding="utf-8"))
        papers = sorted(link["uri"].rsplit("/", 1)[-1] for link in item.get("webLinks", [])
                        if "/10.3133/fs" in link["uri"])
        sheet = next((k for k, v in INPUTS["fact_sheets"].items() if v["item"] == folder.name), None)
        if sheet:
            data = INPUTS["fact_sheets"][sheet]
            rows = [printed_row(c, u, data["year"], re.sub(r" AU$", "", u["name"])) for c, u in data["units"].items()]
        else:
            tables = [p for p in sorted(folder.iterdir()) if p.suffix in (".csv", ".xlsx")
                      and re.search(r"FS_Results|ResultsData", p.name) and not re.search("Desc|Province", p.name)]
            rows = result_rows(tables[0]) if tables else []
            sheet = papers[-1] if papers else None
        done = set()  # one table repeats a unit with only its part north of the Arctic Circle
        for row in rows:
            code = row["ASSESSAREACODE"]
            if not code or code in done or code.startswith("50") or folder.name == SUMMARY:
                continue
            done.add(code)
            own = [o for o in shapes.get(code, []) if o["item"] == folder.name]
            if not own:  # Zagros: 2030010x in the shapefile, 2030030x in the results
                own = [o for o in inside.get(folder.name, []) if same_name(o["name"], row["ASSESSAREANAME"])]
            if own:
                found.append((code, read_polygon(own[0]), row, sheet))
            else:
                missing.append({"id": code, "name": row["ASSESSAREANAME"], "year": number(row["ASSESSYEAR"] or None),
                                "report": sheet, "reason": "no_polygon" if shapefiles(folder) else "host"})
    return unswap(once(found)), missing


# ---------------------------------------------------------------- countries and seas

# Spellings in the coal and shale sources that the repository crosswalk does not carry.
MORE_NAMES = {"Haiti": "HTI", "French Guiana": "GUF", "Uraguay": "URY", "UK": "GBR", "Kaliningrad": "RUS"}


def named_countries(text):
    """Codes of the countries named in a cell such as 'Argentina Chile' or 'Ukraine/Romania'."""
    names = json.loads((base.ROOT / "resource_monitor/country_crosswalk.json").read_text(encoding="utf-8"))
    names |= MORE_NAMES
    left, found = text, {}
    for name in sorted(names, key=len, reverse=True):
        if (at := re.search(rf"\b{re.escape(name)}\b", left)):
            found[text.index(name)] = names[name]
            left = left.replace(at[0], " ")
    if left.strip(" /") or not found:
        raise KeyError(text)  # an unknown name must fail
    return [found[k] for k in sorted(found)]


def with_norway(codes):
    """Svalbard and Jan Mayen (SJM) are Norwegian, so choosing Norway must find them too."""
    return list(dict.fromkeys(c for code in codes for c in ((code, "NOR") if code == "SJM" else (code,))))


class Seas:
    """Land of each country and exclusive economic zones (VLIZ Marine Regions v12)."""

    def __init__(self, cache):
        self.codes, self.land = base.country_shapes()
        meta, wkb, self.rows = table(next(unzip(cache / "eez.zip").glob("*.shp")), None)
        self.zones = [clean(g) for g in shapely.simplify(shapely.from_wkb(wkb), 0.005, preserve_topology=False)]
        self.tree = shapely.STRtree(self.zones)

    @staticmethod
    def claimants(row):
        # A territory without a code of its own goes by its sovereign state. Where several states
        # claim one territory, the source repeats the territory: then every claimant is listed too.
        pairs = [(row[f"iso_ter{i}"], row[f"iso_sov{i}"]) for i in (1, 2, 3)]
        pairs = [(t or s, s) for t, s in pairs if t or s]
        one_territory = len(pairs) > 1 and len({t for t, _ in pairs}) == 1
        return list(dict.fromkeys([t for t, _ in pairs] + ([s for _, s in pairs] if one_territory else [])))

    def at_sea(self, geom, share=0.005):
        """Zones covering at least this share: (row, share), largest first."""
        area = geom.area
        hits = [(self.rows[i], self.zones[i].intersection(geom).area / area)
                for i in self.tree.query(geom, predicate="intersects")]
        return sorted((h for h in hits if h[1] >= share), key=lambda h: -h[1])

    def codes_at_sea(self, geom):
        return with_norway(c for row, _ in self.at_sea(geom) for c in self.claimants(row))

    def all_codes(self, geom):
        return list(dict.fromkeys(base.overlapping(geom, self.codes, self.land) + self.codes_at_sea(geom)))

    def claims(self, geom):
        return [{"area": row["geoname"], "iso3": self.claimants(row),
                 "status": "joint" if row["pol_type"] == "Joint regime" else "disputed",
                 "share_percent": round(100 * share, 1)}
                for row, share in self.at_sea(geom) if row["pol_type"] != "200NM"]


def fill_offshore(seas):
    """Fill empty iso3 in oil_gas.json. Nothing else in the file changes."""
    path = OUT / "oil_gas.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    record = OUT / "maritime_claims.json"
    filled = json.loads(record.read_text(encoding="utf-8"))["filled"]["oil_gas"] if record.exists() else []
    claims = {}
    for f in data["features"]:
        geom = shapely.geometry.shape(f["geometry"])
        if not f["properties"]["iso3"] or f["id"] in filled:
            f["properties"]["iso3"] = seas.codes_at_sea(geom)
            if f["id"] not in filled:
                filled.append(f["id"])
        found = seas.claims(geom)
        if found:
            claims[f["id"]] = found
    write(path, data)
    return filled, claims


# ---------------------------------------------------------------- coal

def coal_groups(cache, codes, land):
    """Yield (id, name, kind, rank, age, codes or None, polygons, report) with source names only."""
    folder = cache / "coal"

    def rows(path, keys, crs=None):
        meta, wkb, records = table(path, None)
        groups = {}
        for r, g in zip(records, shapely.from_wkb(wkb)):
            if g is not None and not g.is_empty:
                key = tuple(" ".join(str(r[k] or "").split()) for k in keys)
                groups.setdefault(key, []).append(lonlat(clean(g), crs or meta["crs"] or "EPSG:4326"))
        return sorted(groups.items())

    def shp(archive, name):
        return next(p for p in unzip(folder / archive).rglob("*.shp") if p.stem == name)

    fields = rows(shp("us.zip", "Coal_Fields"), ("PROVINCE", "NAME", "RANK", "AGE"))
    for i, ((province, name, rank, age), g) in enumerate(fields, 1):
        yield f"us-{i:03}", f"{name} ({province})", "coal_field", rank, age, ["USA"], g, "ofr20121205"
    n = 0
    for (country, rank, age), g in rows(shp("americas.zip", "Americas_coalply"), ("country", "rank", "age")):
        named = named_countries(country)
        if named == ["USA"]:  # the conterminous states come from the newer report
            g = [p for p in g if p.centroid.y > 50]
            country = "Alaska"
        if g:
            n += 1
            yield f"am-{n:03}", f"{country}: {rank}", "coal_bearing_area", rank, age, named, g, "ofr20081257"
    tree = shapely.STRtree(land)
    for path, prefix, report in ((shp("africa.zip", "Africa_coal"), "af", "ofr20081258"),):
        groups = {}
        for (rank, age), g in rows(path, ("rank", "age")):
            for p in g:
                near = [codes[i] for i in tree.query(p, predicate="intersects")]
                found = base.overlapping(p, codes, land, 0.05) or near
                groups.setdefault((tuple(sorted(found)), rank, age), []).append(p)
        for i, ((found, rank, age), g) in enumerate(sorted(groups.items()), 1):
            yield (f"{prefix}-{i:03}", f"Africa: {rank}", "coal_bearing_area", rank, age, list(found), g, report)
    for i, ((province, rank), g) in enumerate(
            rows(shp("china.zip", "AllChinaCoalMiningAreas"), ("Province", "Rank")), 1):
        code = "TWN" if province == "Taiwan" else "CHN"
        yield f"cn-{i:03}", f"{province}: {rank}", "coal_mining_area", rank, None, [code], g, "ofr20141219"
    for i, ((state, name), g) in enumerate(rows(shp("india.zip", "IndiaCoalfields"), ("State", "Coalfield")), 1):
        yield f"in-{i:03}", f"{name} ({state})", "coal_field", None, None, ["IND"], g, "ofr20111296"
    for i, ((name,), g) in enumerate(rows(shp("india.zip", "BangladeshCoalfields"), ("Coalfield",)), 1):
        yield f"bd-{i:03}", name, "coal_field", None, None, ["BGD"], g, "ofr20111296"
    for i, ((name, code), g) in enumerate(
            rows(shp("mongolia.zip", "MongoliaCoalAreasBasinsProvinces"), ("NAME", "Code")), 1):
        yield f"mn-{i:03}", name, "coal_basin", None, None, ["MNG"], g, "ofr20151144"
    # Longitudes run past 180 there; the documentation gives geographic coordinates on Krasovsky.
    for name, key, age, kind in (("terr", "TERRITORY", "TERR_AGE", "coal_bearing_area"),
                                 ("deposit", "DEPOSIT", "DEP_AGE", "coal_field")):
        for i, ((label, a), g) in enumerate(rows(folder / f"fsu/{name}.shp", (key, age), "EPSG:4284"), 1):
            yield f"su-{name[0]}{i:03}", label, kind, None, a, None, [split_180(p) for p in g], "ofr01104"


def split_180(geom):
    west = shapely.intersection(geom, shapely.box(180, -90, 360, 90))
    if west.is_empty or west.area == 0:
        return geom
    parts = [shapely.intersection(geom, shapely.box(-180, -90, 180, 90)),
             shapely.transform(west, lambda p: p - [360, 0])]
    return shapely.union_all([clean(p) for p in parts if p.area > 0], grid_size=1e-6)


def build_coal(cache, seas):
    units = []
    land = [clean(g) for g in shapely.simplify(seas.land, 0.01)]  # the source is at 1:5,000,000
    for key, name, kind, rank, age, codes, geoms, report in coal_groups(cache, seas.codes, land):
        geom = clean(shapely.union_all(geoms, grid_size=1e-6))
        units.append((key, geom, {
            "name": name, "iso3": codes if codes is not None else base.overlapping(geom, seas.codes, land, 0.01),
            "kind": kind, "assessed_year": None, "offshore": None, "identified": [], "undiscovered": [],
            "not_assessed": "경계만 있는 자료. 원문에 구역별 매장량이 없다",
            "source_url": PUBS + report, "coal_rank": rank or None, "geologic_age": age or None}))
    return units


# ---------------------------------------------------------------- shale table

def shale_table(cache):
    """EIA/ARI Attachment A by country, basin and formation. No boundaries and no sums."""
    sheet = openpyxl.load_workbook(cache / "eia.xlsx", data_only=True).worksheets[0]
    region = country = basin = None
    rows = []
    for line in list(sheet.iter_rows(min_row=3, values_only=True)):
        cells = [c.strip() if isinstance(c, str) else c for c in line[:8]]
        if cells[1]:
            country, basin = cells[1], None
        region, basin = cells[0] or region, cells[2] or basin
        if not cells[3] or not any(isinstance(c, (int, float)) for c in cells[4:]):
            continue
        rows.append((region, country, basin, *cells[3:]))
    keys = (("gas", "risked_in_place", "Tcf"), ("gas", "technically_recoverable", "Tcf"),
            ("oil", "risked_in_place", "billion bbl"), ("oil", "technically_recoverable", "billion bbl"))
    return [{"region": r, "country": c, "iso3": named_countries(c), "basin": b, "formation": f,
             "resources": [{"commodity": k, "measure": m, "value": number(round(v, 6)), "unit": u}
                           for (k, m, u), v in zip(keys, values) if isinstance(v, (int, float))]}
            for r, c, b, f, *values in rows]


# ---------------------------------------------------------------- output

def features(units, tolerance, island=0.002, hole=0.004):
    shapes = base.simplify([g for _, g, _ in units], tolerance, island, hole)
    return [{"type": "Feature", "id": key, "geometry": geojson(s), "properties": p}
            for (key, _, p), s in zip(units, shapes)]


def years(units):
    found = [p["assessed_year"] for _, _, p in units if p["assessed_year"]]
    return f"{min(found)}~{max(found)}"


def coverage(units):
    return sorted({c for _, _, p in units for c in p["iso3"]})


def simplified(tolerance):
    return f"경계를 단순화하고(약 {tolerance}도) 아주 작은 섬과 구멍을 뺐다. USGS가 승인한 가공이 아니다"


def save(entry, units, tolerance, **sizes):
    rows = features(units, tolerance, **sizes)
    write(OUT / entry["file"], {"schema_version": VERSION, "type": "FeatureCollection", "features": rows})
    entry.update(count=len(rows), coverage=coverage(units), processing_ko=simplified(tolerance))
    print(entry["key"], len(rows), "features", (OUT / entry["file"]).stat().st_size, "bytes")
    return entry


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fetch", action="store_true", help="download the originals first")
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args()
    if args.fetch:
        fetch(args.cache)
    seas = Seas(args.cache)
    shapes = polygons(args.cache)
    home, home_missing = us_units(args.cache, shapes)
    world, world_missing = world_units(args.cache, shapes)

    conventional = [(c, g, p) for c, g, row, p in home if not is_continuous(row)]
    continuous = [(c, g, p) for c, g, row, p in home if is_continuous(row)]
    updates = []
    for code, geom, row, report in world:
        unit = (code, geom, unit_properties(row, seas.all_codes(geom), PUBS + report))
        (continuous if is_continuous(row) else updates).append(unit)

    old = {f["id"]: shapely.geometry.shape(f["geometry"])
           for f in json.loads((OUT / "oil_gas.json").read_text(encoding="utf-8"))["features"]}
    new = [clean(shapely.simplify(g, 0.01)) for _, g, _ in updates]
    replaced = sorted(set(old) & {c for c, _, _ in updates})
    tree = shapely.STRtree(new)
    covered = sorted(c for c, g in old.items() if c not in replaced
                     and any(g.intersection(new[i]).area > g.area / 2 for i in tree.query(g)))
    filled, claims = fill_offshore(seas)
    all_claims = {"oil_gas": claims}
    for key, units in (("oil_gas_update", updates), ("unconventional", continuous)):
        all_claims[key] = {c: found for c, g, p in units if p["iso3"] != ["USA"] and (found := seas.claims(g))}
    write(OUT / "maritime_claims.json", {
        "schema_version": VERSION,
        "source": {"title": "Maritime Boundaries Geodatabase: Exclusive Economic Zones (200NM), version 12",
                   "publisher": "Flanders Marine Institute (VLIZ)", "url": "https://doi.org/10.14284/632",
                   "date": "2023"},
        "filled": {"oil_gas": sorted(filled)}, "claims": all_claims})

    usgs = "USGS, CC0 또는 이용 제한 없음. 출처 표시 권장"
    entries = [
        save({"key": "oil_gas_us", "commodities": ["oil_gas", "oil", "gas"], "file": "oil_gas_us.json",
              "title_ko": "미국 석유·가스 유망 구역 (재래형)", "assessed": years(conventional), "license": usgs,
              "resource_ko": TECHNICAL,
              "source": {"title": "USGS National Oil and Gas Assessment Resource Summary and Federal Land Allocations",
                         "publisher": "USGS", "url": "https://doi.org/10.5066/P1S3OZWX", "date": "2026"}},
             conventional, 0.03),
        save({"key": "oil_gas_update", "commodities": ["oil_gas", "oil", "gas"], "file": "oil_gas_update.json",
              "title_ko": "석유·가스 유망 구역 (다시 평가한 해외 구역)", "assessed": years(updates), "license": usgs,
              "resource_ko": TECHNICAL,
              # Same unit code in both files: draw the new one only. The others lie mostly under a new
              # unit, but the source does not say that they were replaced.
              "replaces": {"oil_gas": replaced}, "overlaps": {"oil_gas": covered},
              "source": {"title": "USGS National and Global Oil and Gas Assessment Project data releases",
                         "publisher": "USGS", "url": f"{BASE}/item/{FOLDERS[0]}", "date": "2016~2026"}},
             updates, 0.02),
        save({"key": "unconventional", "commodities": ["oil_gas", "oil", "gas"], "file": "unconventional.json",
              "title_ko": "셰일 등 비재래형 석유·가스 구역", "assessed": years(continuous), "license": usgs,
              "resource_ko": TECHNICAL,
              "source": {"title": "USGS continuous and gas hydrate assessment units",
                         "publisher": "USGS", "url": "https://doi.org/10.5066/P1S3OZWX", "date": "2026"}},
             continuous, 0.03)]
    coal = build_coal(args.cache, seas)
    entries.append(save({
        "key": "coal_basins", "commodities": ["coal"], "file": "coal_basins.json",
        "title_ko": "석탄 분포 지역", "assessed": "2001~2015 (경계 자료 발간 연도)",
        "license": "USGS, 접근 제한 없음. 아프리카와 남북 아메리카는 1:5,000,000보다 큰 축척으로 쓰지 않는다",
        "resource_ko": "경계만 있고 매장량은 없다",
        "source": {"title": "USGS GIS representations of coal-bearing areas (OFR 01-104, 2008-1257, 2008-1258, "
                            "2011-1296, 2012-1205, 2014-1219, 2015-1144)",
                   "publisher": "USGS", "url": PUBS + "ofr20121205", "date": "2001~2015"}},
        coal, 0.03, island=0.001))
    rows = shale_table(args.cache)
    write(OUT / "shale_eia_2013.json", {
        "schema_version": VERSION, "rows": rows,
        "note_ko": "위험을 반영한 원시 부존량과 기술적으로 회수 가능한 양이다. 경제성 있는 매장량이 아니다"})
    write(OUT / "index.energy.json", {
        "schema_version": VERSION, "layers": entries,
        "tables": [{"key": "shale_eia_2013", "file": "shale_eia_2013.json", "count": len(rows),
                    "commodities": ["oil_gas", "oil", "gas"], "title_ko": "세계 셰일 평가 (경계 없는 표)",
                    "assessed": "2013~2014", "coverage": sorted({c for r in rows for c in r["iso3"]}),
                    "license": "EIA, 퍼블릭 도메인. 출처 표시",
                    "source": {"title": "World Shale Resource Assessments, Attachment A", "publisher": "EIA/ARI",
                               "url": EIA_PAGE, "date": "2014-12-29"}}]})
    write(args.cache / "missing.json", {"us": home_missing, "world": world_missing})


if __name__ == "__main__":
    main()
