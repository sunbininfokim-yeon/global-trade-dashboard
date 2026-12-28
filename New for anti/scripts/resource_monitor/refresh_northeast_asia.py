"""Stage Northeast Asia energy series and historical drilling sites. Every other country must stay identical."""
import argparse
import csv
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from africa_monthly import liquids
from africa_wells import CITATION, LICENCE, ocean
from extra_sources import marine_digest
from fetch_gem import CACHE, DATA, HERE, SOURCES, public_file, verify
from geo import World, boundaries
from refresh_cis import encode, read, surrounded
from refresh_latin import historical
from regional import NORTHEAST_ASIA

ROOT = DATA.parent
WELLS = Path("wells/northeast_asia")
MONTHLY = Path("energy_production/northeast_asia_monthly_v1.json")
ANNUAL, CRUDE = Path("energy_production/national_v1.json"), Path("energy_production/monthly_v1.json")
BBOX = (73, 15, 155, 54)
# Overlapping claims and joint regimes are separate VLIZ features, and no site inside them is assigned.
SEA = ("https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0"
       "&request=GetFeature&typeName=eez&outputFormat=application/json&bbox=105,15,150,47")
TAIWAN = "https://www.moeaea.gov.tw/ECW/populace/opendata/wHandOpenData_File.ashx?set_id=27"
TAIWAN_COLUMNS = {"crude": "自產能源_原油(數值)", "natural_gas": "自產能源_(自產)天然氣(數值)"}
ANNUAL_FILES = ("petroleum_annual", "naturalgas_annual", "coal-prod_annual")


def energy(folder, scope=NORTHEAST_ASIA):
    """Rebuild both shared EIA files from the pinned originals and compare every other country."""
    national = read(ROOT / ANNUAL)
    for key, info in national["sources"]["eia_intl"]["inputs"].items():
        path = folder / (info["url"].rsplit("/", 1)[1].removesuffix(".csv") + ".full")
        if sha256(path.read_bytes()).hexdigest() != info["sha256"]:
            raise ValueError("EIA annual release changed, review before import: " + key)
    verify("monthly_eiao", (folder / "eiao").read_bytes())
    with TemporaryDirectory() as tmp:
        out = Path(tmp) / "national.json"
        out.write_bytes((ROOT / ANNUAL).read_bytes())
        subprocess.run([sys.executable, "-B", str(HERE.parent / "energy_production/build_csv.py"),
                        "--offline", str(folder), "--out", str(out)], check=True, stdout=subprocess.DEVNULL)
        annual = read(out)
    sys.path.insert(0, str(HERE.parent / "energy_production"))
    try:
        from monthly import production
    finally:
        sys.path.pop(0)
    crude = production(folder / "eiao")
    for path, new in ((ANNUAL, annual), (CRUDE, crude)):
        for iso, rows in read(ROOT / path)["countries"].items():
            if iso not in scope and new["countries"].get(iso) != rows:
                raise ValueError(("Another country changed", str(path), iso))
    return {ANNUAL: annual, CRUDE: crude}


def wells(folder, cache):
    verify("africa_ihfc", (folder / "heat.zip").read_bytes())
    raw = (folder / "northeast_asia_sea.json").read_bytes()
    marine = dict(dataset="VLIZ Marine Regions EEZ WFS, Northeast Asia", url=SEA, bytes=len(raw),
                  sha256=sha256(raw).hexdigest(), marine_sha256=marine_digest(raw),
                  license_url="https://www.marineregions.org/disclaimer.php", collected=date.today().isoformat())
    if (ROOT / WELLS / "index.json").exists():
        prior = read(ROOT / WELLS / "index.json")["marine"]
        if prior["marine_sha256"] != marine["marine_sha256"] or prior["url"] != SEA:
            raise ValueError("Review Northeast Asia maritime boundaries")
        marine = prior
    maps = boundaries(cache), World(read(cache / "world.json"))
    zones = ocean(folder / "northeast_asia_sea.json", minimum=10)
    sites, held = historical(folder / "heat.zip", maps, zones, bbox=BBOX, scope=NORTHEAST_ASIA, existing={},
                             quoted=True)  # tabs inside quoted comments
    files, uncertain = {}, 0
    for name, rows in sites.items():
        kept = [r for r in rows if r["location"]["setting"] == "onshore" or surrounded(r, maps, zones, NORTHEAST_ASIA)]
        uncertain += len(rows) - len(kept)
        if kept:
            files[WELLS / name] = kept
    held["offshore_position_uncertain"] = uncertain
    files[WELLS / "index.json"] = dict(
        schema="northeast-asia-ihfc-v1", marine=marine,
        source=dict(citation=CITATION, license="CC BY 4.0", license_url=LICENCE, input="../IHFC/index.json",
                    sha256=SOURCES["africa_ihfc"]["sha256"]),
        changes="Historical hydrocarbon drilling observations. Rounded coordinates checked on two maps and offshore "
                "against VLIZ. IHFC gives no country, so the country is a geographic match and not a legal claim. "
                "Sites in overlapping claims or joint regimes are left out. Not a count of current wells.",
        excluded=held, shards={k.relative_to(WELLS).as_posix(): len(v) for k, v in sorted(files.items())})
    return files


def taiwan(folder):
    """Official indigenous output in energy units. Never converted or joined to the EIA volume series."""
    raw = (folder / "taiwan_energy.csv").read_bytes()
    series = {k: {} for k in TAIWAN_COLUMNS}
    for line, row in enumerate(csv.DictReader(raw.decode("utf-8-sig").splitlines()), 2):
        stamp = row["日期(年/月)"]
        if not re.fullmatch(r"20\d\d(0[1-9]|1[0-2])", stamp) or row["單位"] != "千公噸油當量":
            raise ValueError(("Review Taiwan energy supply table", line))
        for key, column in TAIWAN_COLUMNS.items():
            month = stamp[:4] + "-" + stamp[4:]
            if month in series[key]:
                raise ValueError(("Repeated month", month))
            series[key][month] = [float(row[column]), row[column], line]
    info = dict(url=TAIWAN, bytes=len(raw), sha256=sha256(raw).hexdigest(), collected=date.today().isoformat())
    if (ROOT / MONTHLY).exists() and "official" in read(ROOT / MONTHLY):
        old = read(ROOT / MONTHLY)["official"]["TWN"]
        if any(not old["series"][k].keys() <= v.keys() for k, v in series.items()):
            raise ValueError("Taiwan months disappeared")
        if old["input"]["sha256"] == info["sha256"]:
            info = old["input"]
    return dict(TWN=dict(
        source="Energy Administration, Ministry of Economic Affairs (Taiwan), monthly energy supply",
        dataset_url="https://data.gov.tw/dataset/11765", license="Open Government Data License, version 1.0 (CC BY 4.0 compatible)",
        license_url="https://data.gov.tw/license", input=info, unit="thousand tonnes of oil equivalent", unit_raw="千公噸油當量",
        basis=TAIWAN_COLUMNS, columns=["value", "raw", "CSV record"], series=series))


def ngpl(folder):
    info = SOURCES["monthly_eiao"]
    return dict(schema="northeast-asia-monthly-v1", source="U.S. Energy Information Administration",
                license_url="https://www.eia.gov/about/copyrights_reuse.php",
                inputs=dict(eiao=dict(url=info["download"], sha256=info["sha256"], bytes=info["bytes"],
                                      collected=info["release"])),
                steo="No national crude oil series for this region. China only has total liquid fuels supply.",
                ngpl=dict(basis="Natural gas plant liquids / production", unit="thousand barrels per day",
                          columns=["value", "raw", "CSV record"], countries=liquids(folder / "eiao", NORTHEAST_ASIA)),
                official=taiwan(folder))


def validate(files):
    info = files[WELLS / "index.json"]
    shards = {k: v for k, v in files.items() if k.parent.parent == WELLS}
    if (info["schema"] != "northeast-asia-ihfc-v1" or info["marine"]["url"] != SEA
            or info["source"]["sha256"] != SOURCES["africa_ihfc"]["sha256"]
            or info["shards"] != {k.relative_to(WELLS).as_posix(): len(v) for k, v in shards.items()}):
        raise ValueError("Northeast Asia drilling inputs")
    seen, coords = set(), set()
    for path, rows in shards.items():
        for r in rows:
            loc = r["location"]
            xy = loc["lon"], loc["lat"]
            if (path.parent.name not in NORTHEAST_ASIA or r["country_iso3"] != path.parent.name or r["id"] in seen
                    or xy in coords or not re.fullmatch("ihfc:R24-P[0-9]{6}", r["id"]) or not r["reference_ids"]
                    or r["status_raw"] is not None or r["operator"] is not None
                    or not (BBOX[0] <= xy[0] <= BBOX[2] and BBOX[1] <= xy[1] <= BBOX[3])
                    or (loc["setting"], r["geo_check"]) not in (("onshore", "ok"), ("offshore", "offshore_ok"))):
                raise ValueError(r["id"])
            seen.add(r["id"])
            coords.add(xy)
    doc = files[MONTHLY]
    if (doc["schema"] != "northeast-asia-monthly-v1"
            or doc["inputs"]["eiao"]["sha256"] != SOURCES["monthly_eiao"]["sha256"]
            or doc["ngpl"]["countries"].keys() != set(NORTHEAST_ASIA)):
        raise ValueError("Northeast Asia monthly coverage")
    if doc["official"].keys() != {"TWN"} or doc["official"]["TWN"]["basis"] != TAIWAN_COLUMNS:
        raise ValueError("Official monthly series")
    for iso, months in (*doc["ngpl"]["countries"].items(), *doc["official"]["TWN"]["series"].items()):
        for month, (value, raw, _) in months.items():
            if (not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month) or value != float(raw)
                    or not math.isfinite(value) or value < 0):
                raise ValueError(("Monthly observation", iso, month))


def validate_public():
    paths = [MONTHLY, *(p.relative_to(ROOT) for p in (ROOT / WELLS).rglob("*.json"))]
    validate({p: read(ROOT / p) for p in paths})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path,
                        help="folder with heat.zip, northeast_asia_sea.json, taiwan_energy.csv, eiao and the three EIA annual .full files")
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        folder = args.offline or Path(tmp)
        if args.offline is None:
            base = "https://www.eia.gov/international/data/csv/"
            for name, url in (("heat.zip", SOURCES["africa_ihfc"]["download"]), ("northeast_asia_sea.json", SEA), ("taiwan_energy.csv", TAIWAN),
                              ("eiao", SOURCES["monthly_eiao"]["download"]),
                              *((s + ".full", base + s + ".csv") for s in ANNUAL_FILES)):
                (folder / name).write_bytes(public_file({"download": url}))
        files = {**wells(folder, args.cache), MONTHLY: ngpl(folder)}
        validate(files)
        shared = energy(folder)
    removed = {p.relative_to(ROOT) for p in (ROOT / WELLS).rglob("*.json")} - files.keys()
    if removed:
        raise SystemExit(f"Review removed drilling shards: {sorted(removed)}")
    info = files[WELLS / "index.json"]
    print("IHFC", info["shards"], info["excluded"])
    for path, obj in {**files, **shared}.items():
        raw, dest = encode(obj), ROOT / path
        if not dest.exists() or dest.read_bytes() != raw:
            print("changed", path)
            if args.write_draft:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw)


if __name__ == "__main__":
    main()
