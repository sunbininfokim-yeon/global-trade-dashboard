#!/usr/bin/env python3
"""Regional resource potential (assessed geologic tracts, not mines) for the resource monitor.

Identified resources and undiscovered estimates come from different methods and
are written to separate lists. Nothing here adds them, adds percentiles, or sums
means. A value missing in the source stays null or is left out; 0 means the
source says 0. Percentiles are exceedance probabilities (p90 = 90 percent chance
of at least that amount), so p95 <= p90 <= p50 <= p10 <= p5.

    python prospective.py --fetch copper     download the originals to the cache
    python prospective.py copper             write public/data/resource_prospective/
"""
import argparse
import json
import re
import subprocess
import warnings
import zipfile
from pathlib import Path

import numpy as np
import shapely
from pyogrio.raw import read

ROOT = Path(__file__).resolve().parents[2] / "public/data"
OUT = ROOT / "resource_prospective"
CACHE = Path.home() / ".cache/resource_monitor/prospective"
VERSION = "prospective_v1"
QUANTILES = ("p95", "p90", "p50", "p10", "p5")

COPPER_ZIP = "https://pubs.usgs.gov/sir/2010/5090/z/sir20105090z_gis.zip"
COPPER_PAGE = "https://pubs.usgs.gov/publication/sir20105090Z"

# Names used by the copper source that the repository crosswalk does not carry.
EXTRA_NAMES = {
    "Antigua and Barbuda": ["ATG"], "Democratic Peoples Republic of Korea": ["PRK"],
    "Dominica": ["DMA"], "Greenland": ["GRL"], "Haiti": ["HTI"], "Macedonia": ["MKD"],
    "Puerto Rico": ["PRI"], "Saint Kitts and Nevis": ["KNA"], "Saint Lucia": ["LCA"],
    "Saint Vincent and the Grenadines": ["VCT"], "Vanuatu": ["VUT"],
    # One tract (003pCu4001); its polygon covers both territories.
    "Virgin Islands": ["VGB", "VIR"],
}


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


def copper_feature(row, main_tract, links):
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
        "iso3": country_codes(row["Country"]),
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
    shapes = simplify(geoms, 0.03, island=0.002, hole=0.004)
    features = [{"type": "Feature", "id": r["Coded_ID"], "geometry": geojson(g),
                 "properties": copper_feature(r, mains.get(r["Coded_ID"][:-1]), links)}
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


LAYERS = {"copper": (fetch_copper, build_copper)}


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
