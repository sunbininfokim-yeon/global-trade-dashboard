"""Rebuild reviewed MENA and Southeast Asian drilling and monthly production layers."""
import argparse
import csv
import json
import math
import re
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory

from shapely import Point

from africa_monthly import CODES, liquids, outlook
from africa_wells import CITATION, ocean
from fetch_gem import CACHE, DATA, HERE, SOURCES, public_file, verify
from geo import World, boundaries
from refresh_africa import encode, read
from refresh_latin import historical, classify
import mena_sea
from regional import MENA, SEA

SCOPE = MENA + ("SAU",) + SEA
BBOX = (-18, -12, 142, 39)
ROOT = DATA.parent
WELLS = Path("wells/mena_sea")
ENERGY = Path("energy_production")
NGPL = ENERGY / "mena_sea_monthly_v1.json"
STEO = Path(mena_sea.STEO_PATH)
# STEO.COPR_BA.M says Bahrain but carries BIH. It is deliberately absent.
CRUDE = ("AG", "BX", "IR", "IZ", "KU", "LY", "MU", "MY", "SA")
PINS = read(HERE / "mena_sea_inputs.json")
THAI = {"thoil": ("OIL", "barrels"), "thgas": ("GAS", "million cubic feet"),
        "thcond": ("CONDENSATE", "barrels")}
# Reference the source group by its exact local name. Combined groups stay unlinked.
GROUPS = {"เอราวัณ": "L100000305078", "ฟูนาน": "L100000305079",
          "สตูล": "L100000305098", "บัวหลวง": "L100000305131"}

# Reviewed Thai names. A match applies only to CSV rows with the stated block.
BLOCKS = {
    "ไพลิน": ("305087", "Pailin Oil and Gas", "B12/27"),
    "ไพลินเหนือ": ("305088", "North Pailin Oil and Gas", "B12/27"),
    "มโนราห์": ("305129", "Manora Oil", "G1/48"),
    "นงเยาว์": ("305130", "Nong Yao Oil and Gas", "G11/48"),
    "วาสนา": ("305133", "Wassana Oil", "G10/48"),
    "รสสุคนธ์": ("305134", "Rossukon Oil", "G6/48"),
    "วังไผ่สูง": ("305155", "Wang Pai Sung Oil", "L22/43"),
}


def block_refs(groups):
    result = {}
    for name, (suffix, _, block) in BLOCKS.items():
        setting = "บนบก" if block.startswith("L") else "ในทะเล"
        records = []
        for row in groups[name]:
            if row[2] is None:
                continue
            if row[2:4] != [block, setting]:
                raise ValueError(("Review Thai block", name, row[-1]))
            records.append(row[-1])
        if not records:
            raise ValueError(name)
        result[name] = dict(id="gem-goget:L100000" + suffix, block=block, csv_records=sorted(records))
    return result


def steo_doc(countries):
    meta = SOURCES["africa_steo"]
    return dict(schema="mena-sea-steo-crude-v1", source="U.S. Energy Information Administration, STEO",
                license_url="https://www.eia.gov/about/copyrights_reuse.php",
                input=dict(url=meta["download"], sha256=meta["sha256"], bytes=meta["bytes"],
                           collected=meta["release"]), commodity="oil", frequency="monthly",
                columns=["value", "raw"], countries=countries)


def validate_steo(doc):
    countries = doc["countries"]
    if doc != steo_doc(countries) or countries.keys() != {CODES[k][0] for k in CRUDE}:
        raise ValueError("STEO crude coverage")
    for code in CRUDE:
        iso, country = CODES[code]
        r = countries[iso]
        h = r["history"]
        if (set(r) != {"series", "basis", "unit", "unit_raw", "release", "last_historical", "history"}
                or r["series"] != f"STEO.COPR_{code}.M" or r["basis"] != f"Crude Oil Production, {country}, Monthly"
                or r["unit"] != r["unit_raw"] or r["unit"] != "million barrels per day"
                or not h or max(h) != r["last_historical"] or max(h) >= doc["input"]["collected"][:7]):
            raise ValueError(("STEO metadata", iso))
        for month, (v, raw) in h.items():
            if (not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month)
                    or not isinstance(raw, str) or v != float(raw) or not math.isfinite(v) or v < 0):
                raise ValueError(("STEO observation", iso, month))


def thai_series(path, key):
    column, unit = THAI[key]
    groups = defaultdict(list)
    missing = []
    with path.open(encoding="cp874", newline="") as stream:
        for n, row in enumerate(csv.DictReader(stream), 2):
            # The calendar in DMF files is Buddhist Era.
            year = int(row["YEAR"]) - 543
            month = int(row["MONTH"])
            days = int(row["DAYSOFPRODUCE"])
            name, raw = row["SOURCE_GROUP"], row[column]
            if not (2000 <= year <= 2100 and 1 <= month <= 12 and 1 <= days <= 31):
                raise ValueError((key, n))
            if not raw and not name:
                missing.append(n)
                continue
            if not name or not raw or not math.isfinite(float(raw)) or float(raw) < 0:
                raise ValueError((key, n))
            groups[name].append([f"{year}-{month:02}", raw, row["BLOCK"] or None,
                                 row["BLOCK_TYPE"], days, n])
    return dict(country_iso3="THA", source=PINS[key], basis=column + " / SOURCE_GROUP",
                unit=unit, frequency="monthly", rate_basis=None, omitted_blank_records=missing,
                columns=["period", "raw", "block", "block_type", "days_of_production", "CSV record"],
                groups={name: sorted(rows, key=lambda r: (r[0], r[-1])) for name, rows in sorted(groups.items())},
                field_refs={k: "gem-goget:" + v for k, v in GROUPS.items()}, block_refs=block_refs(groups))


def review(zones):
    tree, props = zones
    result = {}
    for iso in SCOPE:
        path = DATA / "countries" / (iso + ".json")
        for field in read(path) if path.exists() else []:
            if field["facility_type"] != "oil_gas_field" or field["geo_check"] not in (None, "mismatch"):
                continue
            loc = field["location"]
            row = dict(country_iso3=iso, location=loc, geo_check=field["geo_check"], single_eez=None)
            if field["geo_check"] and loc["setting"] == "offshore":
                hits = tree.query(Point(loc["lon"], loc["lat"]), predicate="intersects")
                if len(hits) == 1:
                    zone = props[hits[0]]
                    if zone["pol_type"] == "200NM" and not zone["iso_ter2"] and not zone.get("iso_ter3"):
                        row["single_eez"] = dict(iso3=zone["iso_ter1"], mrgid=zone["mrgid"])
            result[field["id"]] = row
    return result


def offshore_wells(cache, maps, zones, sites):
    cross = read(DATA / "country_crosswalk.json")
    taken = {(r["location"]["lon"], r["location"]["lat"]) for rows in sites.values() for r in rows}
    accepted, held = [], []
    for key, layer, iso, row in mena_sea.layers(cache, cross):
        if layer != "Exploration" or key != "indopac" or iso != "MYS" or row["ADM1"] != "Offshore":
            continue
        if not re.search(r"\bWell\b", row["FeatureNam"]) or row["DsgAttr01"] not in ("Natural Gas", "Petroleum"):
            continue
        uid = row["FeatureUID"]
        loc = mena_sea.location(row)
        xy = loc["lon"], loc["lat"]
        if (xy in taken or classify(*xy, True, maps, zones, SCOPE) != iso
                or classify(row["Longitude"], row["Latitude"], True, maps, zones, SCOPE) != iso):
            held.append(uid)
            continue
        taken.add(xy)
        accepted.append(dict(id="indopac:" + uid, source_key=key, layer=layer, country_iso3=iso,
                             name=row["FeatureNam"], location=loc, geo_check="offshore_ok",
                             operator=row["OperateNam"], status_raw=row["LocOpStat"].strip(),
                             type_raw=row["DsgAttr01"], source_year=int(row["DsgAttr09"])))
    return accepted, held


def stage(folder, cache, online):
    for key in THAI:
        ident = "ms_catalog_" + key
        raw = public_file(SOURCES[ident]) if online else (folder / (key + "-catalog.json")).read_bytes()
        verify(ident, raw)
    for key, name in [("africa_ihfc", "heat.zip"), ("monthly_eiao", "eiao"),
                      ("africa_steo", "STEO.zip"), ("ms_eez", "eez.json"), *(("ms_" + k, k) for k in THAI)]:
        path = folder / name
        if online:
            path.write_bytes(public_file(SOURCES[key]))
        verify(key, path.read_bytes())
    raw = (cache / "world.json").read_bytes()
    verify("world", raw)
    maps = boundaries(cache), World(json.loads(raw))
    zones = ocean(folder / "eez.json")
    # A quoted tab occurs in the Vietnamese observation notes.
    sites, held = historical(folder / "heat.zip", maps, zones, bbox=BBOX, scope=SCOPE,
                             existing=(), quoted=True)
    named, skipped = offshore_wells(cache, maps, zones, sites)
    for fid in mena_sea.FIELDS:
        iso = {"MY": "MYS", "TL": "TLS", "VN": "VNM"}[mena_sea.FIELDS[fid][0][:2]]
        field, = [r for r in read(DATA / "countries" / (iso + ".json")) if r["id"] == fid]
        loc = field["location"]
        if classify(loc["lon"], loc["lat"], True, maps, zones, SCOPE) != iso:
            raise ValueError(("Review supplementary field", fid))
    files = {WELLS / key: rows for key, rows in sites.items()}
    files[WELLS / "MYS/indopac.json"] = named
    files[WELLS / "index.json"] = dict(schema="mena-sea-ihfc-v1", marine=PINS["eez"],
        source=dict(citation=CITATION, license="CC BY 4.0", input="../IHFC/index.json",
                    sha256=SOURCES["africa_ihfc"]["sha256"]),
        changes="Historical hydrocarbon drilling observations. Rounded coordinates checked on two maps and offshore against VLIZ.",
        named_wells=dict(path="MYS/indopac.json", source_key="indopac", count=len(named), excluded=skipped,
                         sha256=SOURCES["indopac"]["sha256"]),
        excluded=held, shards={k: len(v) for k, v in sorted(sites.items())}, field_review=review(zones))
    crude = outlook(folder / "STEO.zip", SOURCES["africa_steo"]["release"], CRUDE)
    for item in crude.values():
        del item["outlook_only"]
    files[STEO] = steo_doc(crude)
    files[NGPL] = dict(schema="mena-sea-ngpl-v1", dataset="U.S. EIA International",
        source=read(ROOT / "wells/coverage_v1.json")["inputs"]["eiao"],
        basis="NGPL / production", unit="thousand barrels per day", frequency="monthly",
        columns=["value", "raw", "CSV record"], countries=liquids(folder / "eiao", SCOPE))
    for key in THAI:
        files[ENERGY / (key + "_v1.json")] = thai_series(folder / key, key)
    return files


def validate(files):
    info = files[WELLS / "index.json"]
    if info["marine"] != PINS["eez"] or info["source"]["sha256"] != SOURCES["africa_ihfc"]["sha256"]:
        raise ValueError("MENA/SEA drilling inputs")
    if sum(info["shards"].values()) + sum(info["excluded"].values()) != 3415:
        raise ValueError("IHFC parent site coverage")
    seen, coords = set(), set()
    for name, count in info["shards"].items():
        iso = name.partition("/")[0]
        records = files[WELLS / name]
        if iso not in SCOPE or name != iso + "/ihfc.json" or len(records) != count or not count:
            raise ValueError(name)
        for r in records:
            loc = r["location"]
            xy = loc["lon"], loc["lat"]
            if (r["country_iso3"] != iso or r["id"] in seen or xy in coords or
                    not re.fullmatch("ihfc:R24-P[0-9]{6}", r["id"]) or not r["reference_ids"]
                    or not (-18 <= xy[0] <= 142 and -12 <= xy[1] <= 39)
                    or any(round(v, 5) != v for v in xy) or r["status_raw"] is not None
                    or (loc["setting"], r["geo_check"]) not in (("onshore", "ok"), ("offshore", "offshore_ok"))):
                raise ValueError(r["id"])
            seen.add(r["id"])
            coords.add(xy)
    named = info["named_wells"]
    wells = files[WELLS / "MYS/indopac.json"]
    if (named["sha256"] != SOURCES["indopac"]["sha256"] or named["count"] != len(wells)
            or len(wells) + len(named["excluded"]) != 10):
        raise ValueError("Named offshore well coverage")
    for site in wells:
        xy = site["location"]["lon"], site["location"]["lat"]
        if (site["country_iso3"] != "MYS" or site["geo_check"] != "offshore_ok" or xy in coords
                or site["source_key"] != "indopac" or site["id"] in seen):
            raise ValueError(site["id"])
        seen.add(site["id"])
        coords.add(xy)
    fields = {r["id"]: r for iso in SCOPE if (p := DATA / "countries" / (iso + ".json")).exists()
              for r in read(p) if r["facility_type"] == "oil_gas_field"}
    held = {i for i, r in fields.items() if r["geo_check"] in (None, "mismatch")}
    if held != info["field_review"].keys():
        raise ValueError("Review updated field IDs")
    for uid, item in info["field_review"].items():
        if any(item[k] != fields[uid][k] for k in ("location", "country_iso3", "geo_check")):
            raise ValueError(uid)
    validate_steo(files[STEO])
    monthly = files[NGPL]
    if (set(monthly["countries"]) != set(SCOPE) or monthly["source"]["sha256"] != SOURCES["monthly_eiao"]["sha256"]
            or monthly["basis"] != "NGPL / production"):
        raise ValueError("EIA NGPL coverage")
    for iso, months in monthly["countries"].items():
        if not months or any(v != float(raw) or not math.isfinite(v) or v < 0 or n < 2
                             for v, raw, n in months.values()):
            raise ValueError(iso)
    for key, (column, unit) in THAI.items():
        series = files[ENERGY / (key + "_v1.json")]
        if series["source"] != PINS[key] or series["unit"] != unit or series["basis"] != column + " / SOURCE_GROUP":
            raise ValueError(key)
        if (series["field_refs"] != {k: "gem-goget:" + v for k, v in GROUPS.items()}
                or series["block_refs"] != block_refs(series["groups"])):
            raise ValueError("DMF references")
        for name, link in series["block_refs"].items():
            field = fields[link["id"]]
            _, label, block = BLOCKS[name]
            if (field["country_iso3"] != "THA" or field["name"] != label + " Field (Thailand)"
                    or block not in field["detail"]["blocks"].split("; ")
                    or field["location"]["setting"] != ("onshore" if block.startswith("L") else "offshore")):
                raise ValueError(name)
        for name, uid in series["field_refs"].items():
            if fields[uid]["detail"]["local_name"] != name or name not in series["groups"]:
                raise ValueError(name)
        numbers = set(series["omitted_blank_records"])
        for rows in series["groups"].values():
            for month, raw, block, setting, days, n in rows:
                if (not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month) or n in numbers or
                        not math.isfinite(float(raw)) or float(raw) < 0 or not 1 <= days <= 31):
                    raise ValueError((key, n))
                numbers.add(n)
        if numbers != set(range(2, 11637)):
            raise ValueError("DMF row coverage")


def validate_public():
    paths = [NGPL, STEO, *(ENERGY / (k + "_v1.json") for k in THAI)]
    paths.extend(p.relative_to(ROOT) for p in (ROOT / WELLS).rglob("*.json"))
    validate({p: read(ROOT / p) for p in paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path)
    parser.add_argument("--cache", default=CACHE, type=Path)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        files = stage(args.offline or Path(tmp), args.cache, args.offline is None)
    validate(files)
    if {p.relative_to(ROOT) for p in (ROOT / WELLS).rglob("*.json")} - files.keys():
        raise ValueError("Review obsolete drilling shards")
    changes = {path: encode(doc) for path, doc in files.items()
               if not (ROOT / path).exists() or read(ROOT / path) != doc}
    if args.write_draft:
        for path, data in changes.items():
            dest = ROOT / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    print(len(changes), "draft differences")


if __name__ == "__main__":
    main()
