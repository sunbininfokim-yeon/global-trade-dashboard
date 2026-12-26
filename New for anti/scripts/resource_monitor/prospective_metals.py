#!/usr/bin/env python3
"""Metal and mineral layers for the resource potential map (all but copper).

Same rules as prospective.py: identified and undiscovered amounts stay apart,
nothing is summed or estimated here, and a missing value is null or an empty
list. Two fields are added to every feature: `commodities`, and `rating`, the
source's own qualitative class or model threshold with its definition.

Layers are listed in index.metals.json; index.json belongs to the other layers.

    python prospective_metals.py --fetch        download the originals, then write every layer
    python prospective_metals.py pge potash     rebuild some layers from the cache

Needs pdftotext for the printed deposit tables and, for lead_zinc only, the
rasterio package and about 25 GB of free disk while each grid is read.
"""
import argparse
import csv
import json
import re
import subprocess
import unicodedata
from functools import partial
from pathlib import Path

import shapely

import deposit_tables
import prospective as base
from prospective import geojson, number, simplify, table, unzip, write

OUT = base.OUT
CACHE = base.CACHE / "metals"
GEOD = base.pyproj.Geod(ellps="WGS84")
INDEX = "index.metals.json"
SIR = "https://pubs.usgs.gov/sir/2010/5090/"
SB = "https://www.sciencebase.gov/catalog/file/get/"
USGS_TERMS = "USGS, 이용·접근 제한 없음. 출처 표시 권장"

# Country names used by the sources that the repository crosswalk does not carry.
NAMES = {
    "Djibouti": ["DJI"], "Lao Peoples Democratic Republic": ["LAO"], "West Bank": ["PSE"],
    "Zaire": ["COD"],
}


# ---------------------------------------------------------------- shared

def crosswalk():
    found = json.loads((base.ROOT / "resource_monitor/country_crosswalk.json").read_text(encoding="utf-8"))
    return {**found, **base.EXTRA_NAMES, **base.OIL_NAMES, **NAMES}


def codes_for(names, lookup):
    codes = []
    for name in names:
        found = lookup[name]  # an unknown name must fail
        codes += [c for c in ([found] if isinstance(found, str) else found) if c not in codes]
    return codes


def feature(key, geom, name, iso3, kind, commodities, year, source_url, *, identified=(),
            undiscovered=(), reason=None, rating=None, offshore=None):
    if bool(undiscovered) == bool(reason):
        raise ValueError(f"{key}: needs estimates or a reason for having none")
    return {"type": "Feature", "id": key, "geometry": geojson(geom), "properties": {
        "name": " ".join(name.split()), "iso3": iso3, "kind": kind, "commodities": commodities,
        "assessed_year": year, "offshore": offshore, "identified": list(identified),
        "undiscovered": list(undiscovered), "not_assessed": reason, "rating": rating,
        "source_url": source_url}}


def estimate(commodity, unit, mean, p95=None, p90=None, p50=None, p10=None, p5=None, method=None):
    row = {"commodity": commodity, "mean": mean, "p95": p95, "p90": p90, "p50": p50, "p10": p10,
           "p5": p5, "unit": unit}
    return {**row, "method": method} if method else row


def polygons(path, layer, crs="EPSG:4326"):
    meta, wkb, rows = table(path, layer)
    geoms = shapely.force_2d(shapely.from_wkb(wkb))
    if meta["crs"] != "EPSG:4326":
        to_lonlat = base.pyproj.Transformer.from_crs(meta["crs"], crs, always_xy=True)
        geoms = shapely.transform(geoms, to_lonlat.transform, interleaved=False)
    return rows, list(geoms)


# ---------------------------------------------------------------- platinum group (SIR 2010-5090-Q)

PGE_PAGE = "https://pubs.usgs.gov/publication/sir20105090Q"
# Tables G4 and G5, in metric tons: p95, p90, p50, p10, p5, mean.
PGE_SIMULATED = {
    "002conPGE0001": {"copper": (0, 30_000, 520_000, 2_600_000, 3_500_000, 980_000),
                      "nickel": (0, 42_000, 570_000, 2_400_000, 3_100_000, 970_000),
                      "platinum": (0, 14, 280, 1_500, 2_100, 550),
                      "palladium": (0, 26, 390, 1_800, 2_400, 710)},
    "002conPGE0002": {"copper": (0, 53_000, 700_000, 2_900_000, 3_800_000, 1_200_000),
                      "nickel": (0, 78_000, 770_000, 2_800_000, 3_600_000, 1_200_000),
                      "platinum": (0, 28, 380, 1_700, 2_400, 660),
                      "palladium": (0, 47, 530, 2_100, 2_700, 850)},
}
PGE_KNOWN = {"002conPGE0001": 525, "002conPGE0002": 9_900}  # table G1, platinum plus palladium
# Table 14, in metric tons: platinum, palladium, gold, rhodium. None is "not reported".
GREAT_DYKE = {
    "Hartley": ((3_400, 2_700, 510, 290), (2_200, 1_700, 880, 190)),
    "Selukwe": ((400, 310, 70, 33), (230, 180, 41, 19)),
    "Wedza": ((250, 190, 43, 22), (120, 91, 21, 10)),
    "Musengezi": ((None,) * 4, (1_200, 910, None, None)),
}
DYKE_METALS = ("platinum", "palladium", "gold", "rhodium")


def build_pge(cache):
    folder = unzip(cache / "q_gis.zip") / "sir2010-5090-Q_gis"
    features = []
    rows, geoms = polygons(folder / "SEAF_permissive_tracts.shp", "SEAF_permissive_tracts")
    for r, g in zip(rows, simplify(geoms, 0.003, 0, 0)):
        key = r["Coded_ID"]
        features.append(feature(
            key, g, {"002conPGE0001": "Bushveld Mineral Range", "002conPGE0002": "Bushveld Northern Limb"}[key],
            ["ZAF"], "contact_type_pge", ["platinum", "palladium", "nickel", "copper"],
            int(r["Asmt_date"]), PGE_PAGE,
            identified=[{"commodity": "platinum_palladium", "value": PGE_KNOWN[key], "unit": "t",
                         "note": "Known Pt and Pd resources (표 G1). 백금과 팔라듐을 합쳐 적은 원문 값"}],
            undiscovered=[estimate(m, "t", v[5], *v[:5]) for m, v in PGE_SIMULATED[key].items()]))
    rows, geoms = polygons(folder / "SEAF_GreatDyke_geology.shp", "SEAF_GreatDyke_geology")
    names = list(GREAT_DYKE)
    # The report takes the mapped Mafic Sequence as the surface projection of the ore zone.
    parts = [shapely.union_all([base.clean(g) for r, g in zip(rows, geoms)
                                if r["Unit"] == "Mafic Sequence" and r["Complex"].startswith(n)]) for n in names]
    for name, g in zip(names, simplify(parts, 0.003, 0, 0)):
        known, unknown = GREAT_DYKE[name]
        features.append(feature(
            f"GreatDyke-{name}", g, f"Great Dyke {name} Complex", ["ZWE"], "reef_type_pge",
            [m for m, v in zip(DYKE_METALS, unknown) if v is not None], 2014, PGE_PAGE,
            identified=[{"commodity": m, "value": v, "unit": "t",
                         "note": "Identified resources (표 14), Main Sulphide Zone"}
                        for m, v in zip(DYKE_METALS, known) if v is not None],
            undiscovered=[{**estimate(m, "t", None), "value": v,
                           "method": "단일 추정값. 자원 구역 밖 면적에 평균 금속 밀도를 곱했다. 확률 분포가 없다"}
                          for m, v in zip(DYKE_METALS, unknown) if v is not None]))
    return features, {
        "key": "pge", "commodities": ["platinum"], "file": "pge.json",
        "title_ko": "백금족 유망 구역 (남아공·짐바브웨)", "assessed": "2006~2014", "coverage": ["ZAF", "ZWE"],
        "license": f"{USGS_TERMS}. 1:1,000,000보다 큰 축척으로 표시하지 않는다",
        "processing_ko": "경계를 단순화했다(약 0.003도). USGS가 승인한 가공이 아니다",
        "source": {"title": "Platinum-group elements in southern Africa: mineral inventory and an assessment "
                            "of undiscovered mineral resources (SIR 2010-5090-Q)",
                   "publisher": "USGS", "url": PGE_PAGE, "date": "2014"}}


# ---------------------------------------------------------------- potash (SIR 2010-5090-S, AA, BB)

POTASH_PAGE = "https://pubs.usgs.gov/publication/sir20105090S"
POTASH_PAGES = {"AA": "https://pubs.usgs.gov/publication/sir20105090AA",
                "BB": "https://pubs.usgs.gov/publication/sir20105090BB"}
POTASH_RANKS = {
    "R1": ("Tract contains undiscovered resources with potential for economic development.",
           "아직 찾지 못한 자원이 있고 경제적으로 개발할 가능성이 있다"),
    "R2": ("Tract contains undiscovered potash resources, but some mineral economic factors are negative",
           "아직 찾지 못한 자원이 있으나 전력, 운송 같은 경제 여건이 불리하다"),
    "R3": ("Tract contains undiscovered potash resources, but one or more significant geologic factors may "
           "prevent economic development", "아직 찾지 못한 자원이 있으나 지질 조건이 개발을 막을 수 있다"),
    "R4": ("Tract probably contains undiscovered potash resources, but both mineral economic and geologic "
           "issues are present that would inhibit development.",
           "아직 찾지 못한 자원이 있을 것으로 보이나 경제와 지질 여건이 모두 불리하다"),
    "R5": ("Tract may contain undiscovered potash resources, but information is inadequate for further "
           "evaluation.", "자원이 있을 수 있으나 정보가 부족해 더 평가하지 못했다"),
    "R6": ("Tract may contain potash occurrences, but resources are probably not significant.",
           "칼륨 산출이 있을 수 있으나 의미 있는 자원은 아닐 것이다"),
}
AGE = "층상 광상, 기하 추정법(AGE). 보고서는 과대 추정일 수 있다고 적었다"
# Reports AA (tables 1-3 and 2-7) and BB (table 9-5). The global report has no amounts.
POTASH_ESTIMATES = {
    "142mxK0005a": [estimate("potash", "Bt K2O", 27.9, p50=25.3, method=AGE),
                    estimate("potash", "Mt K2O", 470, 0, 18, 390, 1_200, 1_400,
                             method="암염 구조 광상, 3단계 추정법. 보고서의 합의 범위는 1~16 Bt K2O")],
    "142sbK0005b": [estimate("potash", "Bt K2O", 41.1, p50=37.8, method="층상 광상, 기하 추정법(AGE)")],
    "150haK0042b": [estimate("potash", "Mt K2O", 840, 40, 120, 700, 1_800, 2_100,
                             method="암염 구조 광상, 3단계 추정법")],
}
POTASH_KNOWN = {"142mxK0005a": [{"commodity": "potash", "value": 1.63, "unit": "Bt K2O",
                                 "note": "Known potash resource (보고서 AA 표 1-3)"}],
                "142sbK0005b": [{"commodity": "potash", "value": 0, "unit": "Bt K2O",
                                 "note": "Known potash resource (보고서 AA 표 1-3). 원문 값 0"}]}


def potash_kind(code):
    return {"sb": "stratabound_potash", "ha": "halokinetic_potash", "mx": "mixed_potash",
            "br": "potash_brine", "un": "potash_type_unknown"}[code[3:5]]


def build_potash(cache):
    rows, geoms = polygons(next(unzip(cache / "potash_gis.zip").rglob("USGS_Global_Potash.gdb")), "Potash_Tracts")
    shapes = {r["Coded_ID"]: g for r, g in zip(rows, geoms)}
    newer = {}
    # Two later reports assessed seven of these tracts again, with their own boundaries.
    for report, archive, gdb, layer in (("AA", "aa_gis.zip", "CentralAsia_potash.gdb", "CentralAsia_tracts"),
                                        ("BB", "bb_gis.zip", "DDPripyat.gdb", "DDP_Tracts")):
        for r, g in zip(*polygons(next(unzip(cache / archive).rglob(gdb)), layer)):
            if r["Coded_ID"] not in shapes:
                raise ValueError(f"{r['Coded_ID']} is not in the global report")
            shapes[r["Coded_ID"]] = g
            newer[r["Coded_ID"]] = (report, int(r["Asmt_date"]))
    lookup, land = crosswalk(), dict(zip(*base.country_shapes()))
    features = []
    for r, g in zip(rows, simplify([shapes[r["Coded_ID"]] for r in rows], 0.008, 0.0001, 0.0005)):
        key = r["Coded_ID"]
        report, year = newer.get(key, (None, int(r["Asmt_year"])))
        text, korean = POTASH_RANKS[r["R_rank"]]
        found = POTASH_ESTIMATES.get(key, [])
        features.append(feature(
            key, g, r["Tract_name"], base.near(codes_for(r["Country"].split("-"), lookup), g, land),
            potash_kind(key), ["potash"], year, POTASH_PAGES.get(report, POTASH_PAGE),
            identified=POTASH_KNOWN.get(key, []), undiscovered=found,
            reason=None if found else "정량 평가를 하지 않은 구역. 원문은 정성 등급만 적었다",
            rating={"scheme": "Resource rank (정성 등급, 양이 아니다)", "value": r["R_rank"],
                    "definition": text, "definition_ko": korean,
                    "identified_reported": {"Yes": True, "No": False}[r["Resources"]]}))
    years = [f["properties"]["assessed_year"] for f in features]
    return features, {
        "key": "potash", "commodities": ["potash"], "file": "potash.json", "title_ko": "칼륨 유망 구역",
        "assessed": f"{min(years)}~{max(years)}", "coverage": "world", "license": USGS_TERMS,
        "processing_ko": "경계를 단순화하고(약 0.008도) 아주 작은 섬과 구멍을 뺐다. USGS가 승인한 가공이 아니다",
        "source": {"title": "Potash: a global overview of evaporite-related potash resources "
                            "(SIR 2010-5090-S), with reports AA and BB",
                   "publisher": "USGS", "url": POTASH_PAGE, "date": "2014"}}


# ---------------------------------------------------------------- model grids

def grid_shape(geom, least, tolerance):
    """Drop patches and holes under `least` and simplify, in the units of the geometry."""
    parts = [p for p in shapely.get_parts(geom) if p.area >= least]
    parts = [shapely.Polygon(p.exterior, [r for r in p.interiors if shapely.Polygon(r).area >= least])
             for p in parts]
    return shapely.simplify(shapely.multipolygons(parts), tolerance)


def snapped(geom):
    return base.clean(shapely.set_precision(base.clean(geom), 0.001))


CANADA = ("https://ftp.maps.canada.ca/pub/nrcan_rncan/Geology_Geologie/critical_mineral-mineraux_critiques/")
CANADA_PAGE = "https://open.canada.ca/data/en/dataset/"
# key: archive, layer file, value column, lowest value of the publisher's top legend class,
#      Korean name, commodities, kind, title, page, date
CANADA_GRIDS = {
    "canada_nickel": (
        "ca_ni.zip", "magmatic_nickel.gpkg", "magmatic_nickel", 0.98, "마그마성 니켈", ["nickel"],
        "magmatic_nickel", "Updated magmatic nickel national prospectivity",
        "2b2a4b5f-46bf-b535-bb97-e849f879c21f", "2026-08-01",
        "magmatic_nickel-nickel_magmatique/magmatic_nickel_data-donnees_nickel_magmatique.zip"),
    "canada_lead_zinc": (
        "ca_mvt.zip", "lead_zinc.gpkg", "lead_zinc", 0.90, "미시시피 밸리형 납·아연", ["lead", "zinc"],
        "mvt_lead_zinc", "Updated Mississippi Valley-type lead-zinc national prospectivity",
        "a80d8df7-0f44-c350-ed6d-005eb00b6b1e", "2026-08-01",
        "mvt_lead_zinc-plomb_zinc_vtm/lead_zinc_data-donnees_plomb_zinc.zip"),
    "canada_graphite": (
        "ca_graphite.zip", "graphite.gpkg", "graphite", 0.96, "인상 흑연", ["graphite"],
        "flake_graphite", "Updated flake graphite national prospectivity",
        "b9c088d0-d514-bca5-afff-89d246b4913e", "2026-08-01",
        "flake_graphite-graphite_paillettes/graphite_data-donnees_graphite.zip"),
    "canada_lithium": (
        "ca_li.gpkg", None, "PROSPECTIVITY_PEGMATITE_LITHIUM", 0.950001, "페그마타이트 리튬", ["lithium"],
        "pegmatite_lithium", "Predictive model of Li-Cs-Ta pegmatite deposits",
        "b4d667c1-27db-d36a-e038-f8d93309b15f", "2024-12-19",
        "lithium_prospectivity-prospectivite_lithium/2024_Pegmatite_Lithium_H3_Top20_EPSG3979.gpkg"),
    "canada_rare_earths": (
        "ca_ree.gpkg", None, "PROSPECTIVITY_CARBONATITE_REE", 0.9972063, "카보나타이트 희토류", ["rare_earths"],
        "carbonatite_rare_earths", "Pan-Canadian predictive model of Carbonatite-hosted REE and Nb deposits",
        "3d1019fd-ced9-f38e-7c36-b4e5bbdb57ab", "2025-01-10",
        "carbonate_ree_nb_prospectivity-prospectivite_carbonate_etr_nb/2024_Carbonatite_REE_H3_Top20_3979.gpkg"),
}
NOT_AN_AMOUNT = "격자 모델의 확률이다. 매장량이나 자원량이 아니다"


def build_canada(key, cache):
    archive, name, column, top, korean, commodities, kind, title, page, date, file = CANADA_GRIDS[key]
    path = cache / archive if name is None else next(unzip(cache / archive).rglob(name))
    layer = base.read(str(path), read_geometry=False, max_features=1)[0]
    if layer["crs"] not in ("EPSG:3978", "EPSG:3979"):
        raise ValueError(f"{key}: unexpected projection")
    _, wkb, rows = table(path, None)
    values = [r[column] for r in rows]
    cells = shapely.get_parts(shapely.from_wkb(wkb))
    if len(cells) != len(values):
        raise ValueError(f"{key}: a cell has more than one part")
    # Neighbouring cells share corners to within rounding; on a 1 m grid they match exactly.
    cells = shapely.transform(cells, lambda xy: xy.round())
    to_lonlat = base.pyproj.Transformer.from_crs(layer["crs"], "EPSG:4326", always_xy=True)
    low = float(min(values))
    named = "Top20" in file
    classes = (("published", low, "배포 자료에 든 격자 전체",
                "Top20 (file name)" if named else
                "Higher probability values highlight areas with an increased probability",
                "캐나다 전체 격자 가운데 유망도 상위 20% (원문 파일 이름의 Top20)" if named else
                "배포 자료에 든 격자 전체. 몇 %를 골랐는지는 원문에 없다. 격자 수는 상위 20%라고 적힌 다른 모델과 같다"),
               ("top-class", top, "원문 범례의 가장 높은 등급", f"Highest class of the published legend, from {top:.3f}",
                f"원문 범례에서 가장 높은 등급. 모델 확률 {top:.3f} 이상"))
    features = []
    for suffix, least, label, text, meaning in classes:
        chosen = cells[[v >= least for v in values]]
        shape = grid_shape(shapely.coverage_union_all(chosen), 15e6, 2000)
        shape = snapped(shapely.transform(shape, to_lonlat.transform, interleaved=False))
        features.append(feature(
            f"{key}-{suffix}", shape, f"캐나다 {korean} {label}", ["CAN"], kind, commodities, int(date[:4]),
            CANADA_PAGE + page, reason=NOT_AN_AMOUNT,
            rating={"scheme": "Model prospectivity (격자 유망도, 양이 아니다)", "value": f">= {least:.3f}",
                    "definition": text, "definition_ko": meaning, "cells": len(chosen)}))
    return features, {
        "key": key, "commodities": commodities, "file": f"{key}.json", "title_ko": f"캐나다 {korean} 유망도",
        "assessed": date[:4], "coverage": ["CAN"],
        "license": "Contains information licensed under the Open Government Licence – Canada. "
                   "https://open.canada.ca/en/open-government-licence-canada",
        "processing_ko": "육각 격자(약 5㎢)를 등급별로 합치고 15㎢보다 작은 조각과 구멍을 뺀 뒤 경계를 약 2km로 "
                         "단순화했다. 두 등급은 겹친다(높은 등급은 전체 안에 있다)",
        "source": {"title": title, "publisher": "Natural Resources Canada", "url": CANADA_PAGE + page,
                   "date": date}}


# National grids of the Tri-National Critical Minerals Mapping Initiative.
TRI = "https://www.sciencebase.gov/catalog/file/get/619552fbd34eb622f6906b26?f=__disk__"
TRI_PAGE = "https://doi.org/10.5066/P970GDD5"
TRI_GRIDS = (  # archive, countries, kind, Korean name. Canada's MVT model has a newer version above.
    ("na_mvt.zip", ("USA",), "mvt_lead_zinc", "미시시피 밸리형 납·아연"),
    ("aus_mvt.zip", ("AUS",), "mvt_lead_zinc", "미시시피 밸리형 납·아연"),
    ("na_cd.zip", ("USA", "CAN"), "clastic_dominated_lead_zinc", "쇄설암형 납·아연"),
    ("aus_cd.zip", ("AUS",), "clastic_dominated_lead_zinc", "쇄설암형 납·아연"),
)
KOREAN = {"USA": "미국", "CAN": "캐나다", "AUS": "호주"}


def coarse_grid(path, step=0.02):
    """Nearest sample every `step` degrees. The originals unpack to as much as 25 GB."""
    import numpy as np
    import rasterio  # only this layer needs it: pip install rasterio
    saved = path.with_suffix(".npz")
    if not saved.exists():
        with base.zipfile.ZipFile(path) as z:
            name = next(n for n in z.namelist() if n.endswith(".tif"))
            z.extract(name, path.parent)
        try:
            with rasterio.open(path.parent / name) as r:
                k = round(step / r.res[0])
                size = (r.height // k, r.width // k)
                a = r.read(1, out_shape=size).astype("float32")
                t = r.transform * r.transform.scale(r.width / size[1], r.height / size[0])
        finally:
            (path.parent / name).unlink()
        a[~((a >= 0) & (a <= 1))] = np.nan
        np.savez_compressed(saved, a=a, t=np.array(t)[:6])
    found = np.load(saved)
    return found["a"], rasterio.Affine(*found["t"])


def build_lead_zinc(cache):
    import numpy as np
    from rasterio import features as raster
    land = dict(zip(*base.country_shapes()))
    result = []
    for archive, countries, kind, korean in TRI_GRIDS:
        values, transform = coarse_grid(cache / archive)
        lat = transform.f + transform.e * (np.arange(values.shape[0]) + 0.5)
        weight = np.repeat(np.cos(np.radians(lat))[:, None], values.shape[1], 1)
        for iso in countries:
            inside = raster.geometry_mask([land[iso]], values.shape, transform, invert=True)
            inside &= np.isfinite(values)
            order = np.argsort(-values[inside])
            covered = np.cumsum(weight[inside][order]) / weight[inside].sum()
            for share in (20, 5):
                least = float(values[inside][order][np.searchsorted(covered, share / 100)])
                mask = (inside & (values >= least)).astype("uint8")
                mask = raster.sieve(mask, 20, connectivity=4)
                parts = [shapely.geometry.shape(g) for g, v in raster.shapes(mask, mask > 0, 4, transform)]
                # Patches under about 80 square kilometers are too small to see and too many to send.
                shape = snapped(grid_shape(shapely.union_all(parts), 0.008, 0.035))
                own = "" if share == 20 else " 이 5% 기준은 원문이 아니라 이 저장소가 정했다"
                result.append(feature(
                    f"{kind}-{iso}-top{share}", shape, f"{KOREAN[iso]} {korean} 유망도 상위 {share}%", [iso],
                    kind, ["lead", "zinc"], 2023, TRI_PAGE, reason=NOT_AN_AMOUNT,
                    rating={"scheme": "Model prospectivity (격자 유망도, 양이 아니다)", "value": f">= {least:.4f}",
                            "definition": "Prospectivity values range between zero and one. Values closer to one "
                                          "are interpreted as being more prospective for the presence of a "
                                          "mineral system",
                            "definition_ko": f"그 나라 면적 가운데 모델 값이 높은 {share}%. 경계 값은 {least:.4f}다."
                                             f"{own}"}))
    return result, {
        "key": "lead_zinc", "commodities": ["lead", "zinc"], "file": "lead_zinc.json",
        "title_ko": "납·아연 유망도 (미국·캐나다·호주)", "assessed": "2023", "coverage": ["USA", "CAN", "AUS"],
        "license": f"{USGS_TERMS}. 미국·캐나다·호주 지질조사 기관 공동 자료",
        "processing_ko": "격자를 약 0.02도 간격으로 뽑아 나라별 상위 20%와 5%를 계산하고, 80㎢쯤보다 작은 조각과 구멍을 "
                         "뺀 뒤 약 0.035도로 단순화했다. 두 등급은 겹친다. USGS가 승인한 가공이 아니다",
        "source": {"title": "Prospectivity models: clastic-dominated and Mississippi Valley-type GeoTIFF grids for "
                            "the United States, Canada, and Australia", "publisher": "USGS", "url": TRI_PAGE,
                   "date": "2023"}}


# ---------------------------------------------------------------- United States

LITHIUM_SOUTH = "https://doi.org/10.5066/P13VBE4Q"
LITHIUM_NORTH = "https://doi.org/10.5066/P1B8UATM"
LITHIUM_RANKS = {
    "Very High": "Similar geologic setting to the Carolina tin-spodumene belt",
    "High": "Pegmatites are present and there is indirect evidence of lithium-cesium-tantalum pegmatites",
    "Medium": "Indirect evidence of lithium-cesium-tantalum pegmatites",
}
LITHIUM_RANKS_KO = {"Very High": "캐롤라이나 주석·스포듀민대와 지질 환경이 비슷하다",
                    "High": "페그마타이트가 있고 리튬 페그마타이트의 간접 증거가 있다",
                    "Medium": "리튬 페그마타이트의 간접 증거가 있다"}
# Northern release: simulation folder and Korean name of each domain polygon.
NORTH_DOMAINS = {"1": ("Domain4", "북부 (메인·뉴햄프셔·버몬트)"), "2": ("Domain5", "중부 (코네티컷~뉴욕)"),
                 "3": ("Domain6", "남부 (델라웨어·뉴저지·펜실베이니아)")}


def simulated_row(path, name):
    """One line of a MapMark4 summary: quantiles 0.05 to 0.95, then the mean, in metric tons."""
    line = next(x for x in path.read_text(encoding="utf-8").splitlines() if x.startswith(name + " "))
    v = [number(x) for x in line.split()[1:9]]
    return estimate("lithium", "t Li2O", v[7], v[0], v[1], v[3], v[5], v[6])


def build_lithium_us(cache):
    south = unzip(cache / "li_sapp.zip") / "Assessment_products"
    north = unzip(cache / "li_napp.zip") / "NorthernAppalachianShapefiles"
    simulations = cache / "li_napp_sim.zip"
    texts = unzip_only(simulations, "_summary.txt")
    parts = []  # geometry and the remaining arguments of feature()
    for r, g in zip(*polygons(south / "domains_with_results.shp", "domains_with_results")):
        n = r["Domain"].split()[1]
        parts.append((g, (f"lithium-south-domain-{n}", f"남부 애팔래치아 리튬 평가 영역 {n}"), LITHIUM_SOUTH, dict(
            undiscovered=[estimate("lithium", "kt Li2O", *(number(r[f"cLi2O_{q}"]) for q in
                                                         ("mean", "P95", "P90", "P50", "P10", "P05")))])))
    for r, g in zip(*polygons(north / "All3NorthernDomains.shp", "All3NorthernDomains")):
        folder, name = NORTH_DOMAINS[str(r["Domain"])]
        summary = next(p for p in texts.rglob("*_summary.txt") if p.parent.name == folder)
        parts.append((g, (f"lithium-north-domain-{r['Domain']}", f"북부 애팔래치아 리튬 평가 영역 {name}"),
                      LITHIUM_NORTH, dict(undiscovered=[simulated_row(summary, "Li2O")])))
    ranked = {}
    for r, g in zip(*polygons(south / "ranked_tracts.shp", "ranked_tracts")):
        ranked.setdefault(("south", r["Rank"].title()), []).append(g)
    for rank in ("High", "Medium"):
        name = f"{rank}NorthernAppLiPegTract"
        ranked[("north", rank)] = polygons(north / f"{name}.shp", name)[1]
    for (side, rank), geoms in ranked.items():
        if rank not in LITHIUM_RANKS:  # low and unranked ground covers most of the study area
            continue
        whole = shapely.union_all([base.clean(g) for g in geoms])
        parts.append((whole, (f"lithium-{side}-{rank.lower().replace(' ', '-')}",
                              f"{'남부' if side == 'south' else '북부'} 애팔래치아 리튬 유망 구역 ({rank})"),
                      LITHIUM_SOUTH if side == "south" else LITHIUM_NORTH, dict(
                          reason="추정치는 등급별이 아니라 평가 영역 전체로 냈다",
                          rating={"scheme": "Tract rank (정성 등급, 양이 아니다)", "value": rank,
                                  "definition": LITHIUM_RANKS[rank], "definition_ko": LITHIUM_RANKS_KO[rank]})))
    features = []
    for g, (key, name), url, rest in parts:
        shape = simplify([g], 0.01, 0.0003, 0.001)[0]
        features.append(feature(key, shape, name, ["USA"], "pegmatite_lithium", ["lithium"], 2024, url,
                                **rest))
    return features, {
        "key": "lithium_us", "commodities": ["lithium"], "file": "lithium_us.json",
        "title_ko": "미국 애팔래치아 리튬 유망 구역", "assessed": "2024", "coverage": ["USA"],
        "license": "USGS, CC0 1.0 (퍼블릭 도메인)",
        "processing_ko": "경계를 단순화하고(약 0.01도) 작은 섬과 구멍을 뺐다. Low와 Unranked 등급은 연구 지역 대부분이라 뺐다",
        "source": {"title": "Quantitative mineral resource assessments of lithium pegmatite deposits in the southern "
                            "and northern Appalachian orogen (data releases)", "publisher": "USGS",
                   "url": LITHIUM_SOUTH, "date": "2026"}}


def unzip_only(path, ending):
    target = path.with_suffix("")
    if not target.exists():
        with base.zipfile.ZipFile(path) as z:
            z.extractall(target, [n for n in z.namelist() if n.endswith(ending)])
    return target


FOCUS_PAGE = "https://doi.org/10.5066/P9DIZ9N8"
MONITOR_NAMES = {"REE": "rare_earths", "REE (yttrium)": "rare_earths", "PGE": "platinum", "iron": "iron_ore",
                 "magnetite": "iron_ore", "uranium": "uranium_ore", "aluminum (bauxite)": "bauxite",
                 "graphite (amorphous and flake)": "graphite"}


def commodity_list(text):
    names = [n.strip() for n in re.split(r"[,;](?![^(]*\))", text)]
    names = [MONITOR_NAMES.get(n, n.lower().replace(" ", "_")) for n in names if n and n.lower() != "none"]
    return list(dict.fromkeys(names))


US_HALVES = {"us_critical_west": (("West",), "서부"),
             "us_critical_east": (("Alaska", "Central", "East"), "알래스카·중부·동부")}  # one file would be 5 MB


def build_us_critical(key, cache):
    regions, korean = US_HALVES[key]
    path = next(unzip(cache / "emri_gdb.zip").rglob("*.gdb"))
    rows, geoms = polygons(path, "focusAreas_emri_v2")
    features = []
    if {r["Region"] for r in rows} != {"Alaska", "West", "Central", "East"}:
        raise ValueError("Unexpected region in the focus areas")
    for r, g in zip(rows, geoms):
        if r["Region"] not in regions:
            continue
        known = commodity_list(r["KnownCrit"] or "")
        listed = commodity_list(f"{r['CritMin'] or ''}, {r['OtherComm'] or ''}")
        # The areas overlap by design, so each is simplified on its own.
        # Some have over a million vertices: thin them first without the slow topology check.
        whole = base.clean(shapely.simplify(g, 0.002, preserve_topology=False))
        for tolerance, island in ((0.02, 0.004), (0.01, 0.0008), (0.005, 0.0002), (0.002, 0)):
            shape = snapped(shapely.simplify(base.drop_specks(whole, island, island * 2.5), tolerance))
            if abs(shape.area / whole.area - 1) < 0.05:  # scattered small areas need a finer outline
                break
        states = [s.strip() for s in r["States"].split(",")]
        iso = (["USA"] if set(states) != {"Puerto Rico"} else []) + (["PRI"] if "Puerto Rico" in states else [])
        features.append(feature(
            r["UID"], shape, r["FocusArea"], iso, "focus_area", listed, 2024, FOCUS_PAGE,
            reason="양을 추정하지 않은 구역. 조사할 곳을 고른 것이다",
            rating={"scheme": "Earth MRI focus area (조사 대상 구역, 양이 아니다)", "value": r["MinSystem"],
                    "definition": r["DepType"] or r["MinSystem"],
                    "definition_ko": "새 지질 조사 대상으로 고른 넓은 구역. 매장지 경계가 아니다",
                    "documented": known}))
    names = {c for f in features for c in f["properties"]["commodities"]}
    monitored = ("lithium", "cobalt", "graphite", "rare_earths", "nickel", "manganese", "tin", "zinc", "lead", "gold",
                 "iron_ore", "bauxite", "platinum")
    return features, {
        "key": key, "commodities": [c for c in monitored if c in names], "file": f"{key}.json",
        "title_ko": f"미국 핵심 광물 집중 조사 구역 ({korean})", "assessed": "2024",
        "coverage": sorted({c for f in features for c in f["properties"]["iso3"]}, reverse=True),
        "license": USGS_TERMS,
        "processing_ko": "구역마다 면적이 5% 넘게 달라지지 않게 경계를 단순화하고(0.002~0.02도) 작은 조각과 구멍을 뺐다. USGS가 "
                         "승인한 가공이 아니다",
        "source": {"title": "Focus areas of potential domestic resources of critical minerals and related commodities "
                            "in the United States and Puerto Rico (ver. 2.0)", "publisher": "USGS",
                   "url": FOCUS_PAGE, "date": "2024"}}


# ---------------------------------------------------------------- known deposits

DEPOSIT_SOURCES = {
    "major": ("https://pubs.usgs.gov/of/2005/1294/", "주요 광상 (USGS OFR 2005-1294)", 2005),
    "critical": ("https://doi.org/10.5066/F7GH9GQR", "핵심 광물 광상 (USGS PP 1802 자료)", 2017),
    "rare_earths": ("https://doi.org/10.5066/F7DR2TN4", "희토류 산출지 (USGS)", 2018),
    "laterite": ("https://pubs.usgs.gov/of/2011/1058/", "니켈·코발트 라테라이트 (USGS OFR 2011-1058)", 2011),
    "sediment_lead_zinc": ("https://pubs.usgs.gov/of/2009/1297/", "퇴적암 납·아연 (USGS OFR 2009-1297)", 2009),
    "lithium_pegmatite": ("https://doi.org/10.5066/P13YWFSF", "리튬 페그마타이트 (USGS)", 2026),
}
TARGETS = ("lithium", "cobalt", "graphite", "rare_earths", "nickel", "iron_ore", "bauxite", "aluminum", "lead",
           "zinc", "gold", "manganese", "tin", "platinum")
WORDS = (("lithium", "lithium"), ("cobalt", "cobalt"), ("graphite", "graphite"), ("nickel", "nickel"),
         (r"rare.earths?|ree", "rare_earths"), ("iron", "iron_ore"), ("lead", "lead"), ("zinc", "zinc"), ("gold", "gold"),
         ("manganese", "manganese"), ("tin", "tin"), ("platinum|platinum.group elements|pge|palladium", "platinum"))
# Spellings in the printed tables and shapefiles.
DEPOSIT_NAMES = {
    "Congo (Kinshasa)": ["COD"], "Congo (Brazzaville)": ["COG"], "Côte D’Ivoire": ["CIV"], "Kalaallit Nunaat": ["GRL"],
    "Surinam": ["SUR"], "Pueblo Viejo": ["DOM"], "Bosnia-Herzeg ovina": ["BIH"], "Luxenbourg": ["LUX"],
    "Slovakia?": ["SVK"], "Serbia and Montenegro": ["SRB", "MNE"], "Swaziland": ["SWZ"], "The Gambia": ["GMB"],
    "Korean Peninsula": ["PRK", "KOR"], "New Caledonia": ["NCL"], "Pacific Ocean": [],
    "Indian Ocean": [], "Atlantic Ocean": [], "Tibet": ["CHN"], "England": ["GBR"], "Burkina Fasso": ["BFA"],
    "Côte d\x92Ivoire (Ivory  Coast)": ["CIV"], "Kosovo (Serbia)": ["XKX"], "Myanmar (Burma)": ["MMR"],
    "Russia (Buryatia Republic)": ["RUS"], "Kirghistan": ["KGZ"],
    "China\x10": ["CHN"], "Union of Myanmar": ["MMR"],
}


def deposit_commodities(text, kind=""):
    text = text.lower()
    found = [name for word, name in WORDS if re.search(rf"\b(?:{word})\b", text)]
    if re.search(r"\b(aluminium|aluminum|bauxite)\b", text):
        # The tables print the metal. Bauxite is a weathering product; igneous ore is nepheline or alunite.
        weathered = re.search("bauxite|surficial|sedimentary|weathering|laterit", f"{text} {kind}".lower())
        found.append("bauxite" if weathered else "aluminum")
    return found


def filled(value):
    return "" if value is None or str(value).strip() in ("", "None", "nan", "n.d.", "0", "0.0") else str(value).strip()


def major_deposits(cache):
    for part, options in (("a", {"name_first": True}), ("b", {"centred": True}), ("d", {"name_first": True}), ("e", {})):
        for r in deposit_tables.rows(pdf_text(cache / f"ofr1294{part}.pdf"), **options):
            place = "United States" if part == "a" else r["place"]
            name = r["name"] or r["place"]  # Pueblo Viejo stands in the country column
            yield name, place, r["lon"], r["lat"], deposit_commodities(r["commodities"], r["type"]), r["type"], None, None
    rows = table(next(unzip(cache / "ofc.zip").rglob("*.shp")), None, read_geometry=False)[2]
    for r in rows:
        yield (r["_DEP_NAME"], r["COUNTRY"], r["LONGITUDE"], r["LATITUDE"],
               deposit_commodities(r["COMMODITY"], r["DEP_TYPE"]), r["DEP_TYPE"], None, None)


def critical_deposits(cache):
    path = next(unzip(cache / "critmin_shp.zip").rglob("*pts.shp"))
    for r in table(path, None, read_geometry=False)[2]:
        yield (r["DEPOSIT_NA"], r["LOCATION"], r["LONGITUDE"], r["LATITUDE"], deposit_commodities(r["CRITICAL_M"]),
               r["DEPOSIT_TY"], None, None)


def rare_earth_deposits(cache):
    for r in table(next(unzip(cache / "ree_shp.zip").rglob("*.shp")), None, read_geometry=False)[2]:
        if not r["Status"].startswith("Deposit"):  # occurrences and showings are not deposits
            continue
        amount = "; ".join(f"{label} {filled(r[key])}" for label, key in
                           (("ore (Mt)", "RR_Ore_Mt"), ("TREO (Mt)", "RR_TREO_Mt"), ("grade", "RR_TREOgrd"),
                            ("year", "RR_Yr_Est"), ("reporting code", "RR_RegCode")) if filled(r[key]))
        yield (r["Name"], r["Country"], r["Longitude"], r["Latitude"], ["rare_earths"], filled(r["Dep_Type"]),
               f"{r['Status']}; {r['P_Status']}", amount)


def laterite_deposits(cache):
    for r, g in zip(*polygons(next(unzip(cache / "nico_shp.zip").rglob("*.shp")), None)):
        # The grades are cut to whole numbers in the shapefile, so they are left out.
        yield (r["Name"], r["Country"], g.x, g.y, ["nickel", "cobalt"], "Ni-Co laterite", None,
               f"tonnage {number(r['Tonnage'])} (million metric tons)" if number(r["Tonnage"]) else None)


def sediment_lead_zinc(cache):
    """Table A1 of the report: a line per deposit, columns found from the header above it."""
    head = {}
    for line in pdf_text(cache / "of1297.pdf").split("\n"):
        if line.startswith("District") and "Latitude" in line:
            head = {t: x for x, t in deposit_tables.chunks(line)}
            continue
        row = re.search(r"\s{2,}(-?\d+\.\d\d)\s{2,}(-?\d+\.\d\d)\s+(MVT|CD|UN)\b", line) if head else None
        if not row:
            continue
        name, country = [t for _, t in deposit_tables.chunks(line[:row.start()])][-2:]
        amount = {}
        for x, text in deposit_tables.chunks(line):
            column = min(head, key=lambda t: abs(head[t] + len(t) / 2 - x - len(text) / 2))
            amount[column] = text
        parts = [f"{t} {amount[t]}" for t in ("Size (Mt)", "Pb (%)", "Zn (%)")
                 if re.fullmatch(r"[\d.,]+", amount.get(t, ""))]
        yield (name, country, float(row[2]), float(row[1]), ["lead", "zinc"],
               {"MVT": "Mississippi Valley-type", "CD": "Clastic-dominated", "UN": "Unclassified"}[row[3]], None,
               "; ".join(parts))


def lithium_pegmatites(cache):
    with open(cache / "lipeg.csv", encoding="latin-1", newline="") as f:
        for r in csv.DictReader(f):
            if not number_or_none(r["Li2O_perc"]):
                continue
            yield (r["Deposit"], r["Country"], float(r["Longitude"]), float(r["Latitude"]), ["lithium"],
                   "Lithium pegmatite", None, f"ore {int(float(r['Ore_tonnage'])):,} t; Li2O {r['Li2O_perc']} %")


def number_or_none(text):
    try:
        return number(float(text))
    except (TypeError, ValueError):
        return None


def pdf_text(path):
    out = path.with_suffix(".txt")
    if not out.exists():
        subprocess.run(["pdftotext", "-layout", str(path), str(out)], check=True)
    return out.read_text(encoding="utf-8")


def plain(name):
    """Name without brackets, marks and generic words, for comparing sources."""
    name = unicodedata.normalize("NFKD", re.sub(r"\(.*?\)?$|\(.*?\)", " ", name)).encode("ascii", "ignore").decode()
    words = re.sub(r"[^a-z0-9 ]", " ", name.lower()).split()
    generic = {"mine", "mines", "deposit", "deposits", "district", "area", "project", "the", "de", "la", "el"}
    return " ".join([w for w in words if w not in generic] or words)


def alike(a, b):
    return bool(a and b) and (a == b or min(len(a), len(b)) >= 5 and (a in b or b in a))


def nearby(points, others, kilometres):
    """For each point, the indexes of `others` in range with distances, nearest first."""
    import numpy as np
    tree = shapely.STRtree(shapely.points(others))
    result = []
    for lon, lat in points:
        reach = kilometres / 111 / max(0.05, np.cos(np.radians(lat)))
        found = tree.query(shapely.box(lon - reach, lat - kilometres / 110, lon + reach, lat + kilometres / 110))
        far = [(GEOD.inv(lon, lat, *others[i])[2] / 1000, int(i)) for i in found]
        result.append(sorted(x for x in far if x[0] <= kilometres))
    return result


def mines():
    found = []
    for path in sorted((base.ROOT / "resource_monitor/countries").glob("*.json")):
        for r in json.loads(path.read_text(encoding="utf-8")):
            here = r["location"] or {}
            if r["facility_type"] in ("metal_mine", "ore_mine") and here.get("lon") is not None:
                found.append((r["id"], r["name"], here["lon"], here["lat"], set(r["commodities"])))
    return list({f[0]: f for f in found}.values())


READERS = {"major": major_deposits, "critical": critical_deposits, "rare_earths": rare_earth_deposits,
           "laterite": laterite_deposits, "sediment_lead_zinc": sediment_lead_zinc,
           "lithium_pegmatite": lithium_pegmatites}


def read_deposits(cache):
    """Rows of every source with a target commodity, and the rows left out for a wrong position."""
    lookup, land = {**crosswalk(), **DEPOSIT_NAMES}, dict(zip(*base.country_shapes()))
    kept, dropped = [], []
    for source, reader in READERS.items():
        for name, place, lon, lat, commodities, kind, status, amount in reader(cache):
            commodities = [c for c in TARGETS if c in commodities]
            if not commodities:
                continue
            words = place.split()
            if len(words) == 2 and words[0] == words[1]:
                place = words[0]
            codes = codes_for([place], lookup)
            point = shapely.Point(lon, lat)
            if len(codes) > 1:  # a name for more than one of today's countries
                codes = sorted(codes, key=lambda c: land[c].distance(point))[:1]
            row = dict(name=" ".join(name.split()), iso3=codes, lon=round(float(lon), 4), lat=round(float(lat), 4),
                       commodities=commodities, deposit_type=kind or None, status=status, amount=amount or None,
                       source=source)
            wrong = codes and codes[0] in land and land[codes[0]].distance(point) > 0.5
            (dropped if wrong else kept).append(row)
    return kept, dropped


def merge_deposits(rows):
    """One point per deposit: same country, like names, within 30 km."""
    merged = []
    close = nearby([(r["lon"], r["lat"]) for r in rows], [(r["lon"], r["lat"]) for r in rows], 30)
    owner = {}
    for i, r in enumerate(rows):
        twin = next((owner[j] for _, j in close[i] if j < i and rows[j]["iso3"] == r["iso3"]
                     and alike(plain(rows[j]["name"]), plain(r["name"]))), None)
        if twin is None:
            twin = len(merged)
            merged.append([])
        owner[i] = twin
        merged[twin].append(r)
    return merged


def build_deposits(cache):
    rows, _ = read_deposits(cache)
    groups = merge_deposits(rows)
    known = mines()
    close = nearby([(g[0]["lon"], g[0]["lat"]) for g in groups], [m[2:4] for m in known], 50)
    features = []
    for g, near in zip(groups, close):
        first = g[0]
        commodities = [c for c in TARGETS if any(c in r["commodities"] for r in g)]
        shared = set(commodities) | ({"bauxite", "aluminum"} if "bauxite" in commodities else set())
        match = next(((km, known[i]) for km, i in near if known[i][4] & shared and
                      (km <= 10 or alike(plain(known[i][1]), plain(first["name"])))), None)
        sources = list(dict.fromkeys(r["source"] for r in g))
        features.append({
            "type": "Feature", "id": f"dep-{len(features) + 1:04d}",
            "geometry": {"type": "Point", "coordinates": [first["lon"], first["lat"]]},
            "properties": {
                "name": first["name"], "iso3": first["iso3"], "commodities": commodities, "kind": "deposit",
                "status_raw": next((r["status"] for r in g if r["status"]), None),
                "deposit_type": next((r["deposit_type"] for r in g if r["deposit_type"]), None),
                "amounts_raw": [{"source": r["source"], "text": r["amount"]} for r in g if r["amount"]],
                "sources": sources, "source_url": DEPOSIT_SOURCES[sources[0]][0],
                "source_year": DEPOSIT_SOURCES[sources[0]][2],
                # Shown already as a mine: the screen can leave this point out.
                "facility": match and {"id": match[1][0], "name": match[1][1], "km": round(match[0], 1)}}})
    years = [v[2] for v in DEPOSIT_SOURCES.values()]
    return features, {
        "key": "deposits_metals", "kind": "deposit", "commodities": list(TARGETS), "file": "deposits_metals.json",
        "title_ko": "알려진 금속 광상", "assessed": f"{min(years)}~{max(years)}", "coverage": "world",
        "license": f"{USGS_TERMS}. 핵심 광물 자료는 지역 축척에서만 쓴다. 리튬 페그마타이트는 CC0 1.0",
        "processing_ko": "여섯 자료에서 대상 품목만 골라 같은 나라, 비슷한 이름, 30km 안이면 한 점으로 합쳤다. 광산 목록과 "
                         "겹치면 facility에 표시했다. 유망 구역이 아니라 이미 알려진 광상 위치이며 몇 km 어긋날 수 있다",
        "sources": {k: {"title_ko": v[1], "url": v[0], "date": str(v[2])} for k, v in DEPOSIT_SOURCES.items()},
        "source": {"title": "Known mineral deposits compiled from six USGS publications", "publisher": "USGS",
                   "url": DEPOSIT_SOURCES["major"][0], "date": "2005~2026"}}


# ---------------------------------------------------------------- layers

FILES = {
    "pge": {"q_gis.zip": SIR + "q/downloads/sir2010-5090Q_GISdata.zip"},
    "potash": {"potash_gis.zip": SIR + "s/PotashGIS.zip", "aa_gis.zip": SIR + "aa/sir20105090aa_gis.zip",
               "bb_gis.zip": SIR + "bb/sir20105090bb_gis.zip"},
    "lithium_us": {
        "li_sapp.zip": SB + "6764c210d34e5335adadf7b7?f=__disk__24%2F8e%2F30%2F"
                            "248e3044061e7ba1b6175668db6eee5fdb57d711",
        "li_napp.zip": SB + "68309f01d4be0269904c2b5c?f=__disk__b5%2Fb0%2F57%2F"
                            "b5b057693868327026d0692ebdcbf7ba6978991e",
        "li_napp_sim.zip": SB + "68309f01d4be0269904c2b5c?f=__disk__1c%2Fb7%2F1a%2F"
                                "1cb71a2fde47aeb5b89fb12190178c6694610192"},
    **{k: {"emri_gdb.zip": SB + "610438e7d34ef8d7055fbcae?f=__disk__75%2Fa5%2Fbe%2F"
                                "75a5bea7c29617f884c795108e10c973b30f1ed4"} for k in US_HALVES},
    "lead_zinc": {
        "aus_cd.zip": TRI + "e9%2F71%2F2a%2Fe9712ae7fbac1c083b3356fbc41257be8e642dbf",
        "aus_mvt.zip": TRI + "67%2F51%2Fea%2F6751eaf5184a636cd1dd2cdc2b83893c3ef0ce30",
        "na_cd.zip": TRI + "d2%2Fa5%2F11%2Fd2a5110d44d5b4ef7eff139e61ce3f8018719392",
        "na_mvt.zip": TRI + "c2%2F1f%2F04%2Fc21f041b16652f81b529a504a7477fad6f3b1d23"},
    "deposits_metals": {
        **{f"ofr1294{p}.pdf": "https://pubs.usgs.gov/of/2005/1294/" + f for p, f in (
            ("a", "a/of2005-1294a.pdf"), ("b", "b/OFR2005-1294B.pdf"), ("d", "d/of2005-1294d.pdf"),
            ("e", "e/OF05-1294-E.pdf"))},
        "ofc.zip": "https://pubs.usgs.gov/of/2005/1294/c/data/of2005-1294c.zip",
        "critmin_shp.zip": SB + "594d3c8ee4b062508e39b332?f=__disk__0a%2Fd5%2F3c%2F"
                                "0ad53ca985bbc6ac61a3587176a0c37b57ac8053",
        "ree_shp.zip": SB + "5a0c5a0de4b09af898cd15d2?f=__disk__6b%2F07%2Fe8%2F"
                            "6b07e8a6370fb4ae453d285302790e951c243ff4",
        "nico_shp.zip": "https://pubs.usgs.gov/of/2011/1058/of2011-1058_shapefile.zip",
        "of1297.pdf": "https://pubs.usgs.gov/of/2009/1297/pdf/OF09-1297.pdf",
        "lipeg.csv": SB + "66db3cb7d34eef5af66d9306?f=__disk__e4%2F40%2F39%2F"
                          "e44039541d9af2fba306150bf738dce1c963936a"},
    **{k: {v[0]: CANADA + v[-1]} for k, v in CANADA_GRIDS.items()},
}
LAYERS = {"pge": build_pge, "potash": build_potash, "lithium_us": build_lithium_us,
          **{k: partial(build_us_critical, k) for k in US_HALVES}, "lead_zinc": build_lead_zinc,
          **{k: partial(build_canada, k) for k in CANADA_GRIDS}, "deposits_metals": build_deposits}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("layers", nargs="*", help=f"default: all of {', '.join(LAYERS)}")
    parser.add_argument("--fetch", action="store_true", help="download the originals first")
    parser.add_argument("--cache", type=Path, default=CACHE)
    args = parser.parse_args()
    path = OUT / INDEX
    entries = {}
    if path.exists():
        entries = {e["key"]: e for e in json.loads(path.read_text(encoding="utf-8"))["layers"]}
    for key in args.layers or LAYERS:
        if args.fetch:
            for name, url in FILES[key].items():
                base.download(url, args.cache / name)
        features, entry = LAYERS[key](args.cache)
        entry["count"] = len(features)
        write(OUT / entry["file"], {"schema_version": base.VERSION, "type": "FeatureCollection",
                                    "features": features})
        entries[key] = entry
        print(key, len(features), "features", (OUT / entry["file"]).stat().st_size, "bytes", flush=True)
    write(path, {"schema_version": base.VERSION, "layers": [entries[k] for k in LAYERS if k in entries]})


if __name__ == "__main__":
    main()
