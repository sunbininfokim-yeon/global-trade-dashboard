#!/usr/bin/env python3
"""Regional resource potential (assessed geologic tracts, not mines) for the resource monitor.

Identified resources and undiscovered estimates come from different methods and
are written to separate lists. Nothing here adds them, adds percentiles, or sums
means. A value missing in the source stays null or is left out; 0 means the
source says 0. Percentiles are exceedance probabilities (p90 = 90 percent chance
of at least that amount), so p95 <= p90 <= p50 <= p10 <= p5.

    python prospective.py --fetch            download the originals, then write both layers
    python prospective.py copper             rebuild one layer from the cache
"""
import argparse
import csv
import json
import re
import subprocess
import warnings
import zipfile
from pathlib import Path

import numpy as np
import pyproj
import shapely
from pyogrio.raw import read

ROOT = Path(__file__).resolve().parents[2] / "public/data"
OUT = ROOT / "resource_prospective"
CACHE = Path.home() / ".cache/resource_monitor/prospective"
VERSION = "prospective_v1"
QUANTILES = ("p95", "p90", "p50", "p10", "p5")

COPPER_ZIP = "https://pubs.usgs.gov/sir/2010/5090/z/sir20105090z_gis.zip"
COPPER_PAGE = "https://pubs.usgs.gov/publication/sir20105090Z"
OIL_FILES = "https://pubs.usgs.gov/dds/dds-069/dds-069-ff/"
OIL_PAGE = "https://pubs.usgs.gov/publication/ds69FF"
# VLIZ Marine Regions, exclusive economic zones (CC BY 4.0). A review aid, not a legal boundary.
ZONES_URL = ("https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0"
             "&request=GetFeature&typeName=eez&outputFormat=")

# Names used by the copper source that the repository crosswalk does not carry.
EXTRA_NAMES = {
    "Antigua and Barbuda": ["ATG"], "Democratic Peoples Republic of Korea": ["PRK"],
    "Dominica": ["DMA"], "Greenland": ["GRL"], "Haiti": ["HTI"], "Macedonia": ["MKD"],
    "Puerto Rico": ["PRI"], "Saint Kitts and Nevis": ["KNA"], "Saint Lucia": ["LCA"],
    "Saint Vincent and the Grenadines": ["VCT"], "Vanuatu": ["VUT"],
    # One tract (003pCu4001); its polygon covers both territories.
    "Virgin Islands": ["VGB", "VIR"],
}
# Names in the oil and gas tables that the crosswalk does not carry.
OIL_NAMES = {
    "Bahamas": ["BHS"], "Belize": ["BLZ"], "Democratic Republic of Congo": ["COD"],
    "Gambia": ["GMB"], "Guinea-Bissau": ["GNB"], "Israel and Palestinian Territories": ["ISR", "PSE"],
    "Papua-New Guinea": ["PNG"], "Phillipines": ["PHL"], "San Marino": ["SMR"],
    "Sao Tome and Principe": ["STP"], "Seychelles": ["SYC"], "The Gambia": ["GMB"],
    "U.S.A.": ["USA"], "Western Sahara": ["ESH"],
}
# Product tables: file suffix, commodity, unit, and the field type the estimate covers.
OIL_PRODUCTS = (
    ("ROO", "oil", "MMBO", "oil_field"), ("RGO", "gas", "BCFG", "oil_field"),
    ("RNO", "ngl", "MMBNGL", "oil_field"), ("RGG", "gas", "BCFG", "gas_field"),
    ("RLG", "ngl", "MMBL", "gas_field"),
)

# The source GIS has these polygons under each other's code. The assessment forms,
# which carry the estimates, give areas that fit only after the swap; for two of
# the pairs the offshore share says the same. corrected() checks this every build.
SWAPPED_POLYGONS = (("38050101", "38050102"), ("60350101", "60350102"), ("71920101", "71920102"))


# ---------------------------------------------------------------- geometry

def clean(geom):
    """Valid polygons only: repair can leave stray lines, which carry no area."""
    if not geom.is_valid:
        geom = shapely.make_valid(geom)
    parts = [p for p in shapely.get_parts(shapely.get_parts(geom)) if p.geom_type == "Polygon"]
    return shapely.union_all(parts) if len(parts) > 1 else parts[0]


def drop_specks(geom, island, hole):
    """Drop islands and holes too small to see; the largest part always stays."""
    parts = sorted(shapely.get_parts(geom), key=lambda p: -p.area)
    kept = [p for i, p in enumerate(parts) if i == 0 or p.area >= island]
    kept = [shapely.Polygon(p.exterior, [r for r in p.interiors if shapely.Polygon(r).area >= hole])
            for p in kept]
    return shapely.multipolygons(kept) if len(kept) > 1 else kept[0]


def groups_without_overlap(geoms):
    """Split into sets whose members only touch, so each set is a coverage."""
    tree = shapely.STRtree(geoms)
    a, b = tree.query(geoms, predicate="intersects")
    pairs = [(i, j) for i, j in zip(a.tolist(), b.tolist()) if i < j]
    conflicts = {i: set() for i in range(len(geoms))}
    for i, j in pairs:
        if shapely.area(shapely.intersection(geoms[i], geoms[j])) > 0:
            conflicts[i].add(j)
            conflicts[j].add(i)
    groups = []
    for i in range(len(geoms)):
        for group in groups:
            if not conflicts[i].intersection(group):
                group.append(i)
                break
        else:
            groups.append([i])
    return groups


def simplify(geoms, tolerance, island, hole):
    """Simplify and snap to 0.001 degree. Shared borders inside a group move together."""
    geoms = [drop_specks(clean(g), island, hole) for g in geoms]
    result = [None] * len(geoms)
    for group in groups_without_overlap(geoms):
        for i, g in zip(group, shapely.coverage_simplify([geoms[i] for i in group], tolerance)):
            g = clean(shapely.set_precision(clean(g), 0.001))
            result[i] = drop_specks(g, island, hole)
    return result


def geojson(geom):
    def rounded(node):
        return [rounded(x) for x in node] if isinstance(node, (list, tuple)) else round(node, 3)
    raw = shapely.geometry.mapping(shapely.orient_polygons(geom))
    return {"type": raw["type"], "coordinates": rounded(raw["coordinates"])}


# ---------------------------------------------------------------- values

def number(value):
    """Source number, or None for blank and the -9999 'no data' code."""
    if value is None or value == "" or (isinstance(value, float) and np.isnan(value)):
        return None
    value = float(value)
    if value == -9999:
        return None
    return int(value) if value.is_integer() else value


def table(path, layer, **options):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        meta, _, geometry, columns = read(str(path), layer=layer, **options)
    rows = [dict(zip(meta["fields"], v)) for v in zip(*columns)]
    return meta, geometry, rows


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n",
                    encoding="utf-8")


def download(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", str(path), url], check=True)


def unzip(path):
    target = path.with_suffix("")
    if not target.exists():
        with zipfile.ZipFile(path) as z:
            z.extractall(target)
    return target


def country_codes(text):
    crosswalk = json.loads((ROOT / "resource_monitor/country_crosswalk.json").read_text(encoding="utf-8"))
    codes = []
    for name in (n.strip() for n in text.split("-")):
        found = EXTRA_NAMES.get(name) or [crosswalk[name]]  # an unknown name must fail
        codes += [c for c in found if c not in codes]
    return codes


# ---------------------------------------------------------------- copper

def report_links(gdb):
    links = {}
    for r in table(gdb, "pCu_tracts_references", read_geometry=False)[2]:
        if r["web_link"]:
            links[r["short_ref"]] = r["web_link"]
    for r in table(gdb, "sedCu_references", read_geometry=False)[2]:
        found = re.findall(r"https?://\S*usgs\.gov\S*|https?://dx\.doi\.org/\S+", r["Full_ref"])
        if found:
            links.setdefault(r["Ref_short"], found[-1].rstrip(".,"))
    # Listed only as "in press" in the table; the layer metadata names report 5090-Y.
    links["Zientek and others (in press)"] = "https://doi.org/10.3133/sir20105090Y"
    return {k: re.sub(r"^http://(dx\.)?", "https://", v) for k, v in links.items()}


def near(codes, geom, land):
    """Drop listed countries over a degree away: sub-tracts repeat the whole tract's list."""
    return [c for c in codes if c not in land or land[c].distance(geom) <= 1]


def copper_feature(row, geom, land, main_tract, links):
    code = row["Coded_ID"]
    values = {k: number(row[f]) for k, f in
              (("mean", "Mean_Cu_t"), ("p95", "Cu_95"), ("p90", "Cu_90"), ("p50", "Cu_50"),
               ("p10", "Cu_10"), ("p5", "Cu_05"))}
    known = number(row["Ident_Cu"])
    reason = None
    if row["Quant"] == "No":
        reason = "정량 평가를 하지 않은 구역 (원문 Quant=No, 사유는 표에 없음)"
    elif values["mean"] is None:
        reason = f"나뉜 구역의 일부. 원문은 수치를 주 구역 {main_tract}에만 적었다"
    return {
        "name": row["Tract_name"].strip(),
        "iso3": near(country_codes(row["Country"]), geom, land),
        "kind": "porphyry_copper" if "pCu" in code else "sediment_hosted_copper",
        "assessed_year": number(row["Asmt_date"]),
        "offshore": None,
        "identified": [] if known is None else [{
            "commodity": "copper", "value": known, "unit": "t",
            "note": "Known copper resources, in metric tons (t). 평가 당시 알려진 광상의 구리 함유량"}],
        "undiscovered": [] if values["mean"] is None else [{"commodity": "copper", **values, "unit": "t"}],
        "not_assessed": reason,
        # Two references have no web address: the compiled database is the source then.
        "source_url": links.get(row["Short_ref"], COPPER_PAGE),
    }


def build_copper(cache):
    gdb = next(unzip(cache / "sir20105090z_gis.zip").rglob("*.gdb"))
    links = report_links(gdb)
    rows, geoms = [], []
    for layer in ("pCu_tracts", "sedCu_tracts"):
        meta, wkb, part = table(gdb, layer)
        if meta["crs"] != "EPSG:4326":
            raise ValueError(f"Unexpected CRS in {layer}")
        rows += part
        geoms += list(shapely.from_wkb(wkb))
    mains = {r["Coded_ID"][:-1]: r["Coded_ID"] for r in rows
             if r["Coded_ID"][-1] in "abcd" and number(r["Mean_Cu_t"]) is not None}
    land = dict(zip(*country_shapes()))
    shapes = simplify(geoms, 0.03, island=0.002, hole=0.004)
    features = [{"type": "Feature", "id": r["Coded_ID"], "geometry": geojson(g),
                 "properties": copper_feature(r, g, land, mains.get(r["Coded_ID"][:-1]), links)}
                for r, g in zip(rows, shapes)]
    years = [f["properties"]["assessed_year"] for f in features]
    return features, {
        "key": "copper", "commodities": ["copper"], "file": "copper.json",
        "title_ko": "구리 유망 구역", "assessed": f"{min(years)}~{max(years)}",
        "count": len(features),
        "license": "USGS, 이용·접근 제한 없음. 출처 표시 권장, 가공 내용 표시 필요, "
                   "1:1,000,000보다 큰 축척으로 표시하지 않는다",
        "processing_ko": "경계를 단순화하고(약 0.03도) 아주 작은 섬과 구멍을 뺐다. USGS가 승인한 가공이 아니다",
        "source": {"title": "Spatial database for a global assessment of undiscovered copper resources "
                            "(SIR 2010-5090-Z)",
                   "publisher": "USGS", "url": COPPER_PAGE, "date": "2016"}}


def fetch_copper(cache):
    download(COPPER_ZIP, cache / "sir20105090z_gis.zip")


# ---------------------------------------------------------------- oil and gas

def tab(folder, name):
    text = next(folder.rglob(f"{name}.txt")).read_bytes().decode("cp1252")
    head, *rows = csv.reader(text.splitlines(), delimiter="\t")
    return [dict(zip(head, r)) for r in rows if r and r[0]]


def amount(text):
    return number(float(text.replace(",", ""))) if text else None


def polar_to_lonlat(geom, crs):
    """Reproject a north polar polygon, cutting it at the 180 degree meridian.

    Each half is transformed on its own, so a vertex on the cut gets the sign of
    its half, and the pole becomes an edge along latitude 90.
    """
    to_lonlat = pyproj.Transformer.from_crs(crs, "EPSG:4326", always_xy=True)
    to_polar = pyproj.Transformer.from_crs("EPSG:4326", crs, always_xy=True)
    pole = np.array(to_polar.transform(0, 90))
    axis = np.array(to_polar.transform(0, 80)) - pole
    east = np.array(to_polar.transform(90, 80)) - pole
    geom = geom.difference(shapely.Point(pole).buffer(50))
    halves = []
    for sign in (1, -1):
        side = shapely.Polygon([pole + 9 * axis, pole + 9 * axis + 9 * sign * east,
                                pole - 9 * axis + 9 * sign * east, pole - 9 * axis])
        half = geom.intersection(side)
        if half.is_empty or half.area == 0:
            continue

        def convert(points, sign=sign):
            lon, lat = to_lonlat.transform(points[:, 0], points[:, 1])
            lon = np.where(np.abs(lon) > 179.9999, 180.0 * sign, lon)
            lon = np.where(np.abs(lon) < 0.0001, 0.0, lon)
            if (lon * sign < 0).any():
                raise ValueError("Vertex on the wrong side of the cut")
            return np.column_stack([lon, np.where(lat > 89.999, 90.0, lat)])
        # Straight polar edges are curves in longitude and latitude.
        halves.append(clean(shapely.transform(shapely.segmentize(clean(half), 20_000), convert)))
    return shapely.union_all(halves, grid_size=1e-6)


def country_shapes():
    codes, shapes = [], []
    for path in sorted((ROOT / "resource_provinces").glob("???.json")):
        parts = json.loads(path.read_text(encoding="utf-8"))["features"]
        parts = [shapely.make_valid(shapely.geometry.shape(f["geometry"])) for f in parts]
        if parts:
            codes.append(path.stem)
            shapes.append(shapely.union_all(parts))
    return codes, shapes


def zone_countries(props):
    """Every party to a zone: the territory, both sides of a joint area, all claimants."""
    codes = [props[f"iso_ter{i}"] for i in (1, 2, 3)]
    if props["pol_type"] != "200NM" or not any(codes):
        # For a claim over one territory the second claimant is only named as sovereign.
        codes += [props[f"iso_sov{i}"] for i in (1, 2, 3)]
    # The country files hold Svalbard and Jan Mayen under Norway.
    return list(dict.fromkeys({"SJM": "NOR"}.get(c, c) for c in codes if c))


def sea_zones(cache):
    zones = []
    for path in sorted((cache / "eez").glob("part-*.json")):
        for f in json.loads(path.read_text(encoding="utf-8"))["features"]:
            # Only shares of area are read from these. Keeping topology would take minutes.
            shape = shapely.simplify(shapely.geometry.shape(f["geometry"]), 0.01,
                                     preserve_topology=False)
            zones.append((shape if shape.is_valid else shapely.make_valid(shape),
                          zone_countries(f["properties"])))
    if len(zones) < 280:
        raise ValueError(f"Only {len(zones)} maritime zones in the cache")
    return zones


def zones_under(geom, zones, share=0.005):
    """Countries of the zones that cover at least this share of the polygon, largest first."""
    found = []
    for shape, codes in zones:
        part = shapely.clip_by_rect(shape, *geom.bounds)
        if not part.is_empty:
            area = shapely.make_valid(part).intersection(geom).area
            if area >= geom.area * share:
                found.append((area, codes))
    found.sort(key=lambda x: -x[0])
    return list(dict.fromkeys(c for _, codes in found for c in codes))


def overlapping(geom, codes, shapes, share=0.005):
    """Countries whose land covers at least this share of the polygon."""
    least = geom.area * share
    return [c for c, s in zip(codes, shapes) if s.intersects(geom) and s.intersection(geom).area >= least]


def oil_countries(record, geom, codes, shapes, zones):
    """Onshore countries listed by the source; else land overlap; else maritime zones."""
    crosswalk = json.loads((ROOT / "resource_monitor/country_crosswalk.json").read_text(encoding="utf-8"))
    names = [record[f"Country {i}"].strip() for i in range(1, 8) if record.get(f"Country {i}", "").strip()]
    if not names:
        return overlapping(geom, codes, shapes) or zones_under(geom, zones)
    found, land = [], overlapping(geom, codes, shapes)
    for name in names:
        listed = OIL_NAMES.get(name) or [crosswalk[name]]
        if name == "Sudan":  # assessed before South Sudan became independent in 2011
            listed = [c for c in ("SDN", "SSD") if c in land] or listed
        found += [c for c in listed if c not in found]
    if land and not set(land) & set(found):  # 52080103: form says Greenland, polygon is on Canada
        found += land
    return found


def corrected(geoms, records):
    """Exchange the polygons that the source filed under the wrong code."""
    geod = pyproj.Geod(ellps="WGS84")

    def fits(geom, code):
        area = abs(geod.geometry_area_perimeter(geom)[0]) / 1e6
        return abs(area / amount(records[code]["Area"]) - 1) < 0.01
    for a, b in SWAPPED_POLYGONS:
        if fits(geoms[a], a) or fits(geoms[b], b) or not (fits(geoms[a], b) and fits(geoms[b], a)):
            raise ValueError(f"The source no longer swaps {a} and {b}")
        geoms[a], geoms[b] = geoms[b], geoms[a]
    return geoms


def oil_feature(code, name, sheet, record, products, iso3):
    estimates = []
    for suffix, commodity, unit, field in OIL_PRODUCTS:
        r = products[suffix].get(code)
        if r and r["Mean"]:
            estimates.append({"commodity": commodity, "mean": amount(r["Mean"]),
                              **{q: amount(r["F" + q[1:]]) for q in QUANTILES},
                              "unit": unit, "field_type": field})
    reason = None
    if not estimates:
        if record["Notes1"].startswith("Not quantitatively assessed"):
            reason = "정량 평가를 하지 않은 구역 (원문 Not quantitatively assessed)"
        else:
            reason = f"원문에 추정치가 없는 구역 (사유 없음, 평가 단위 확률 {record['AU Probability']})"
    offshore = amount(record["Offshore Area %"])
    return {
        "name": " ".join(name.split()), "iso3": iso3, "kind": "petroleum",
        "assessed_year": int(record["Date"].rsplit("/", 1)[1]) if record["Date"] else None,
        # Partly offshore units, and units without the share, are neither.
        "offshore": {100: True, 0: False}.get(offshore),
        "identified": [], "undiscovered": estimates, "not_assessed": reason,
        "source_url": sheet.strip().replace("http://", "https://"),
    }


def build_oil(cache):
    gdb = next(unzip(cache / "dds69ff/GIS.zip").rglob("*.gdb"))
    tables = unzip(cache / "dds69ff/tabtables.zip")
    records = {}
    for r in tab(tables, "AU Input"):  # two units have a row per scenario; shared fields repeat
        records.setdefault(r["AU Code"], r)
    products = {p[0]: {r["AU Code"]: r for r in tab(tables, f"AU Fractiles {p[0]}")} for p in OIL_PRODUCTS}
    units = {}
    for layer, code, name in (("WEP_AU", "AU_CODE", "AU_NAME"), ("CARA_AU", "ASSESSCODE", "ASSESSNAME")):
        meta, wkb, rows = table(gdb, layer)
        for r, g in zip(rows, shapely.from_wkb(wkb)):
            if meta["crs"] != "EPSG:4326":
                g = polar_to_lonlat(clean(g), meta["crs"])
            unit = units.setdefault(r[code], (r[name], r["FactSheet"], []))
            unit[2].append(clean(g))  # one Arctic unit comes as two rows
    geoms = corrected({code: shapely.union_all(u[2]) for code, u in units.items()}, records)
    geoms = list(geoms.values())
    codes, shapes = country_shapes()
    zones = sea_zones(cache)
    features = [
        {"type": "Feature", "id": code, "geometry": geojson(s),
         "properties": oil_feature(code, name, sheet, records[code], products,
                                   oil_countries(records[code], g, codes, shapes, zones))}
        for (code, (name, sheet, _)), g, s in
        zip(units.items(), geoms, simplify(geoms, 0.02, island=0.002, hole=0.004))]
    years = [f["properties"]["assessed_year"] for f in features if f["properties"]["assessed_year"]]
    return features, {
        "key": "oil_gas", "commodities": ["oil_gas", "oil", "gas"], "file": "oil_gas.json",
        "title_ko": "석유·가스 유망 구역", "assessed": f"{min(years)}~{max(years)}",
        "count": len(features),
        "license": "USGS, 이용·접근 제한 없음. 출처 표시 권장. "
                   "해상 구역의 나라: Flanders Marine Institute (VLIZ) Marine Regions, CC BY 4.0",
        "processing_ko": "경계를 단순화하고(약 0.02도) 아주 작은 섬과 구멍을 뺐다. USGS가 승인한 가공이 아니다",
        "source": {"title": "Supporting data for the U.S. Geological Survey 2012 world assessment of "
                            "undiscovered oil and gas resources (DDS 69-FF)",
                   "publisher": "USGS", "url": OIL_PAGE, "date": "2013"}}


def fetch_oil(cache):
    for name in ("GIS.zip", "tabtables.zip"):
        download(OIL_FILES + name, cache / "dds69ff" / name)
    # The whole layer is too large for one request, so take it a few zones at a time.
    listing = cache / "eez/list.csv"
    download(ZONES_URL + "csv&propertyName=mrgid", listing)
    with listing.open(encoding="utf-8") as f:
        ids = [r["mrgid"] for r in csv.DictReader(f)]
    for i in range(0, len(ids), 6):
        download(f"{ZONES_URL}application/json&CQL_FILTER=mrgid%20IN%20({','.join(ids[i:i + 6])})",
                 cache / f"eez/part-{i:03}.json")


LAYERS = {"copper": (fetch_copper, build_copper), "oil_gas": (fetch_oil, build_oil)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("layers", nargs="*", help=f"default: all of {', '.join(LAYERS)}")
    parser.add_argument("--fetch", action="store_true", help="download the originals first")
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args()
    index_path = OUT / "index.json"
    entries = {}
    if index_path.exists():
        entries = {e["key"]: e for e in json.loads(index_path.read_text(encoding="utf-8"))["layers"]}
    for key in args.layers or LAYERS:
        fetch, build = LAYERS[key]
        if args.fetch:
            fetch(args.cache)
        features, entry = build(args.cache)
        write(OUT / entry["file"], {"schema_version": VERSION, "type": "FeatureCollection",
                                    "features": features})
        entries[key] = entry
        print(key, len(features), "features", (OUT / entry["file"]).stat().st_size, "bytes")
    write(index_path, {"schema_version": VERSION, "layers": [entries[k] for k in LAYERS if k in entries]})


if __name__ == "__main__":
    main()
