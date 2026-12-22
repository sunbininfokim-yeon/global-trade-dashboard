"""Stage Oceanian energy and drilling data from reviewed, external inputs."""
import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
import json
import math
import re
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory

import argentina_wells as ogim
from africa_monthly import liquids
from africa_wells import CITATION, ocean
from extra_sources import marine_digest
from fetch_gem import CACHE, DATA, HERE, SOURCES, public_file, verify
from geo import World, boundaries
from refresh_latin import classify, historical, read
from regional import OCEANIA

sys.path.insert(0, str(HERE.parent / "energy_production"))
import build_csv
import monthly

ROOT = DATA.parent
WELLS = Path("wells/oceania")
ENERGY = Path("energy_production")
NATIONAL = ENERGY / "national_v1.json"
CRUDE = ENERGY / "monthly_v1.json"
NGPL = ENERGY / "oceania_monthly_v1.json"
BBOX = (110, -48, 180, -1)
SEA = ("https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0"
       "&request=GetFeature&typeName=eez&outputFormat=application/json&bbox=" + ",".join(map(str, BBOX)))
PIN = read(HERE / "ogim_oceania.json")
# OGIM supplier, release date and inclusive GeoPackage row bounds.
AGENCIES = {
    108: ("NATIONAL OFFSHORE PETROLEUM TITLES ADMINISTRATOR", "2025-01-01", 140381, 142296),
    240: ("GEOLOGICAL SURVEY OF QUEENSLAND, DEPARTMENT OF RESOURCES", "2025-02-03", 142297, 161863),
    104: ("GOVERNMENT OF SOUTH AUSTRALIA, DEPARTMENT FOR ENERGY AND MINING", "2025-02-01", 161864, 165675),
    107: ("GOVERNMENT OF WESTERN AUSTRALIA, DEPT. OF MINES, INDUSTRY, REGULATION, AND SAFETY",
          "2025-02-04", 165676, 169048),
}
ACCEPT = {
    108: {"APPRAISAL", "DEVELOPMENT", "EXPLORATION"},
    240: {f"{kind} - {use} WELL" for kind in ("PETROLEUM", "COAL SEAM GAS", "UNCONVENTIONAL PETROLEUM")
          for use in ("EXPLORATION", "APPRAISAL", "DEVELOPMENT")},
    104: {"OIL", "GAS", "OIL AND GAS", "GAS WITH OIL SHOWS"},
    107: {"NEW FIELD WILDCAT", "NEW POOL WILDCAT", "DEVELOPMENTAL", "COALBED METHANE WELL", "OIL"},
}


def inventory(folder, maps, zones):
    rows, held = [], Counter()
    with ogim.subset(folder / "parts", PIN) as db:
        for src, (agency, stamp, start, end) in AGENCIES.items():
            ogim.check_source(db, src, agency, "AUSTRALIA")
            stream = db.execute(f"SELECT * FROM {ogim.TABLE} WHERE fid BETWEEN ? AND ? ORDER BY fid",
                                (start - 1, end + 1))
            for n in range(start - 1, end + 2):
                r = next(stream, None)
                if r is None or r["fid"] != n or (r["SRC_REF_ID"] == str(src)) != (start <= n <= end):
                    raise ValueError(("OGIM source boundary", n))
                if n < start or n > end:
                    continue
                if r["SRC_DATE"] != stamp or r["CATEGORY"] != "OIL AND NATURAL GAS WELLS":
                    raise ValueError(("OGIM release", n))
                if src == 108 and r["COUNTRY"] == "PAPUA NEW GUINEA":
                    held["other_source_country"] += 1
                    continue
                if r["COUNTRY"] != "AUSTRALIA":
                    raise ValueError(("OGIM country", n))
                if r["FAC_TYPE"] not in ACCEPT[src]:
                    held["other_or_unclear_type"] += 1
                    continue
                rows.append(r)
    files, excluded = ogim.checked_inventory(rows, *maps, lambda x, y: classify(
        x, y, True, maps, zones, OCEANIA), "AUS", ())
    held.update(excluded)
    return files, dict(held)


def stage_wells(folder, cache):
    verify("africa_ihfc", (folder / "heat.zip").read_bytes())
    verify("world", (cache / "world.json").read_bytes())
    sea = folder / "sea.json"
    raw = sea.read_bytes()
    marine = dict(dataset="VLIZ Marine Regions EEZ WFS, Oceania", url=SEA, bytes=len(raw),
                  sha256=sha256(raw).hexdigest(), marine_sha256=marine_digest(raw),
                  license_url="https://www.marineregions.org/disclaimer.php", collected=date.today().isoformat())
    if (ROOT / WELLS / "index.json").exists():
        prior = read(ROOT / WELLS / "index.json")["marine"]
        if prior["marine_sha256"] != marine["marine_sha256"] or prior["url"] != SEA:
            raise ValueError("Review Oceania maritime boundaries")
        marine = prior
    maps = boundaries(cache), World(read(cache / "world.json"))
    zones = ocean(sea, minimum=17)
    files, held = inventory(folder, maps, zones)
    # Prefer the Australian government inventory over historical measurements.
    old, skipped = historical(folder / "heat.zip", maps, zones, bbox=BBOX, scope=OCEANIA, existing={"AUS"})
    files.update(old)
    files["index.json"] = dict(schema="oceania-wells-v1", marine=marine,
        shards={k: len(v) for k, v in sorted(files.items())},
        ogim=dict(citation=ogim.CITATION, input=PIN, excluded=held,
                  agencies={f"ogim{k}": dict(name=v[0], source_date=v[1]) for k, v in AGENCIES.items()}),
        ihfc=dict(citation=CITATION, license="CC BY 4.0", input="../IHFC/index.json",
                  sha256=SOURCES["africa_ihfc"]["sha256"], excluded=skipped),
        changes="Selected Australian government well records and separate historical IHFC drilling sites. "
                "WGS84 checked on two maps. Offshore sites require a single VLIZ EEZ. No inferred field or status.")
    return files


def validate_wells(files):
    index = files["index.json"]
    if (index["schema"] != "oceania-wells-v1" or index["ogim"]["input"] != PIN
            or index["marine"]["url"] != SEA
            or index["ihfc"]["sha256"] != SOURCES["africa_ihfc"]["sha256"]
            or index["shards"] != {k: len(v) for k, v in files.items() if k != "index.json"}):
        raise ValueError("Oceania well inputs or shards")
    seen, coords, ids, rows = set(), set(), set(), set()
    for src, (agency, stamp, _, _) in AGENCIES.items():
        if index["ogim"]["agencies"][f"ogim{src}"] != dict(name=agency, source_date=stamp):
            raise ValueError("OGIM agency")
    for key in index["shards"]:
        iso = key.split("/")[0]
        for r in files[key]:
            loc = r["location"]
            xy = loc["lon"], loc["lat"]
            if (iso not in {"AUS", "NZL", "PNG"} or r["country_iso3"] != iso or r["id"] in seen
                    or not ogim.known(r["name"]) or xy in coords or r["facility_type"] != "well"
                    or not (110 <= xy[0] <= 180 and -48 <= xy[1] <= -1)
                    or any(round(v, 5) != v for v in xy)
                    or (loc["setting"], r["geo_check"]) not in (("onshore", "ok"), ("offshore", "offshore_ok"))):
                raise ValueError(("Oceania well location", r["id"]))
            if iso == "AUS":
                src = int(r["source_key"].removeprefix("ogim"))
                _, _, start, end = AGENCIES[src]
                if (not r["source_key"].startswith("ogim") or not start <= r["row"] <= end
                        or r["type_raw"] not in ACCEPT[src] or r["row"] in rows
                        or not r["id"].startswith("ogim:") or not r["source_id"] or r["source_id"] in ids
                        or key != f"AUS/inventory-{int(r['id'][5:]) % 16:x}.json"):
                    raise ValueError(("Australian well identity", r["id"]))
                ids.add(r["source_id"])
                rows.add(r["row"])
            elif (key != iso + "/ihfc.json" or r["source_key"] != "ihfc" or not r["reference_ids"]
                  or r["type_raw"] != "Hydrocarbon" or not r["id"].startswith("ihfc:")
                  or r["operator"] is not None or r["status_raw"] is not None):
                raise ValueError("IHFC observation")
            seen.add(r["id"])
            coords.add(xy)
    if (len(rows) + sum(index["ogim"]["excluded"].values()) != 28668
            or len(seen) - len(rows) + sum(index["ihfc"]["excluded"].values()) != 798):
        raise ValueError("Oceania well partition")


def check_months(doc, crude):
    src = SOURCES["monthly_eiao"]
    if (doc["schema"] != "oceania-monthly-v1" or doc["url"] != monthly.URL
            or doc["input"] != {k: src[k] for k in ("sha256", "bytes")}
            or doc["basis"] != "Natural gas plant liquids (NGPL) / production"
            or doc["unit"] != "thousand barrels per day" or doc["frequency"] != "monthly"
            or doc["columns"] != ["value", "raw", "CSV record"]
            or set(doc["countries"]) != set(OCEANIA).intersection(crude["countries"])):
        raise ValueError("Oceania NGPL source or coverage")
    seen = set()
    for months in doc["countries"].values():
        if not months:
            raise ValueError("Empty NGPL series")
        for stamp, (value, raw, line) in months.items():
            if (not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", stamp) or stamp > date.today().isoformat()[:7]
                    or type(value) not in (int, float) or not math.isfinite(value) or value < 0
                    or not isinstance(raw, str) or value != float(raw) or line in seen or type(line) != int or line < 2):
                raise ValueError("Invalid Oceania NGPL observation")
            seen.add(line)


def stage_energy(folder):
    for key, (stem, *_) in build_csv.INPUTS.items():
        verify("eia_" + key, (folder / (stem + ".full")).read_bytes())
    with TemporaryDirectory() as tmp:
        target = Path(tmp) / NATIONAL.name
        shutil.copyfile(ROOT / NATIONAL, target)
        build_csv.build(folder, target)
        national = read(target)
    path = folder / "eiao"
    verify("monthly_eiao", path.read_bytes())
    crude = monthly.production(path)
    src = SOURCES["monthly_eiao"]
    ngpl = dict(schema="oceania-monthly-v1", url=monthly.URL, input={k: src[k] for k in ("sha256", "bytes")},
                source=crude["source"], license_url=crude["license_url"], frequency="monthly",
                unit=crude["unit"], columns=crude["columns"], basis="Natural gas plant liquids (NGPL) / production",
                countries=liquids(path, OCEANIA))
    check_months(ngpl, crude)
    for rel, doc in [(CRUDE, crude), (NGPL, ngpl)]:
        if (ROOT / rel).exists():
            for iso, series in read(ROOT / rel)["countries"].items():
                if not series.keys() <= doc["countries"].get(iso, {}).keys():
                    raise ValueError(("Missing EIA history", iso))
    return {CRUDE: crude, NATIONAL: national, NGPL: ngpl}


def validate_public():
    validate_wells({p.relative_to(ROOT / WELLS).as_posix(): read(p) for p in (ROOT / WELLS).rglob("*.json")})
    check_months(read(ROOT / NGPL), read(ROOT / CRUDE))


def refresh(folder, cache, write):
    if folder is None:
        folder = cache / "oceania"
        if HERE.parents[2] in folder.resolve().parents:
            raise ValueError("Keep raw sources outside New for anti")
        ogim.download(folder / "parts", PIN)
        for key, filename in [("eia_" + k, v[0] + ".full") for k, v in build_csv.INPUTS.items()] + [
                ("monthly_eiao", "eiao"), ("africa_ihfc", "heat.zip"), ("oceania_eez", "sea.json")]:
            raw = public_file(SOURCES[key])
            verify(key, raw)
            (folder / filename).write_bytes(raw)
            if key == "oceania_eez":
                (cache / SOURCES[key]["public_file"]).write_bytes(raw)
    files = stage_wells(folder, cache)
    validate_wells(files)
    for path in (ROOT / WELLS).rglob("*.json"):
        if path.name == "index.json":
            continue
        new = {r["id"]: r["location"] for r in files.get(path.relative_to(ROOT / WELLS).as_posix(), [])}
        if any(new.get(r["id"]) != r["location"] for r in read(path)):
            raise ValueError(("Review moved or removed well", path))
    output = stage_energy(folder)
    output.update({WELLS / k: v for k, v in files.items()})
    changes = {}
    for rel, doc in output.items():
        raw = (json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()
        dest = ROOT / rel
        if dest.exists() and dest.read_bytes() == raw:
            continue
        if WELLS in rel.parents and len(raw) > 2_000_000:
            raise ValueError(("Review well shard size", rel))
        changes[dest] = raw
        print("changed", rel)
    print(len(changes), "Oceania draft differences")
    if write:
        for dest, raw in changes.items():
            dest.parent.mkdir(exist_ok=True, parents=True)
            tmp = dest.with_suffix(".json.tmp")
            tmp.write_bytes(raw)
            tmp.replace(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--offline", type=Path)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    refresh(args.offline, args.cache, args.write_draft)
