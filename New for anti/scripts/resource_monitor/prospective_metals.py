#!/usr/bin/env python3
"""Metal and mineral layers for the resource potential map (all but copper).

Same rules as prospective.py: identified and undiscovered amounts stay apart,
nothing is summed or estimated here, and a missing value is null or an empty
list. Two fields are added to every feature: `commodities`, and `rating`, the
source's own qualitative class or model threshold with its definition.

Layers are listed in index.metals.json; index.json belongs to the other layers.

    python prospective_metals.py --fetch        download the originals, then write every layer
    python prospective_metals.py pge potash     rebuild some layers from the cache
"""
import argparse
import json
import re
from pathlib import Path

import shapely

import prospective as base
from prospective import geojson, number, simplify, table, unzip, write

OUT = base.OUT
CACHE = base.CACHE / "metals"
INDEX = "index.metals.json"
SIR = "https://pubs.usgs.gov/sir/2010/5090/"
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


# ---------------------------------------------------------------- layers

FILES = {
    "pge": {"q_gis.zip": SIR + "q/downloads/sir2010-5090Q_GISdata.zip"},
    "potash": {"potash_gis.zip": SIR + "s/PotashGIS.zip", "aa_gis.zip": SIR + "aa/sir20105090aa_gis.zip",
               "bb_gis.zip": SIR + "bb/sir20105090bb_gis.zip"},
}
LAYERS = {"pge": build_pge, "potash": build_potash}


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
