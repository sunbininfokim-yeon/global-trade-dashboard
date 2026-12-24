"""Stage European and Turkish energy series and historical drilling sites. Every other country must stay identical."""
import argparse
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from africa_monthly import liquids
import europe_official
from africa_wells import CITATION, LICENCE, ocean
from extra_sources import marine_digest
from fetch_gem import CACHE, DATA, SOURCES, public_file, verify
from geo import World, boundaries
from refresh_cis import surrounded
from refresh_latin import historical
from refresh_northeast_asia import ANNUAL_FILES, energy
from regional import EUROPE

ROOT = DATA.parent
WELLS = Path("wells/europe")
MONTHLY = Path("energy_production/europe_monthly_v1.json")
BBOX = (-32, 34, 45, 82)
# Disputed and joint zones are separate VLIZ features, and no site inside them is assigned.
SEA = ("https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0"
       "&request=GetFeature&typeName=eez&outputFormat=application/json&bbox=-32,34,45,82")


def read(path):
    return json.loads(path.read_bytes())


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def wells(folder, cache):
    verify("africa_ihfc", (folder / "heat.zip").read_bytes())
    verify("world", (cache / "world.json").read_bytes())
    raw = (folder / "europe_sea.json").read_bytes()
    marine = dict(dataset="VLIZ Marine Regions EEZ WFS, Europe", url=SEA, bytes=len(raw),
                  sha256=sha256(raw).hexdigest(), marine_sha256=marine_digest(raw),
                  license_url="https://www.marineregions.org/disclaimer.php", collected=date.today().isoformat())
    if (ROOT / WELLS / "index.json").exists():
        prior = read(ROOT / WELLS / "index.json")["marine"]
        if prior["marine_sha256"] != marine["marine_sha256"] or prior["url"] != SEA:
            raise ValueError("Review European maritime boundaries")
        marine = prior
    maps = boundaries(cache), World(read(cache / "world.json"))
    # Both land maps must name the same country, so a point on a disputed border is held, never assigned.
    zones = ocean(folder / "europe_sea.json", minimum=30)
    sites, held = historical(folder / "heat.zip", maps, zones, bbox=BBOX, scope=EUROPE, existing={}, quoted=True)
    files, uncertain = {}, 0
    for name, rows in sites.items():
        kept = [r for r in rows if r["location"]["setting"] == "onshore" or surrounded(r, maps, zones, EUROPE)]
        uncertain += len(rows) - len(kept)
        if kept:
            files[WELLS / name] = kept
    held["offshore_position_uncertain"] = uncertain
    files[WELLS / "index.json"] = dict(
        schema="europe-ihfc-v1", marine=marine,
        source=dict(citation=CITATION, license="CC BY 4.0", license_url=LICENCE, input="../IHFC/index.json",
                    sha256=SOURCES["africa_ihfc"]["sha256"]),
        changes="Historical hydrocarbon drilling observations. Rounded coordinates checked on two maps and offshore "
                "against VLIZ. IHFC gives no country, so the country is a geographic match and not a legal claim. "
                "Sites in disputed or joint zones are left out. Not a count of current wells.",
        summaries=europe_official.wellbores(folder), excluded=held, shards={k.relative_to(WELLS).as_posix(): len(v) for k, v in sorted(files.items())})
    return files


def monthly(folder):
    verify("monthly_eiao", (folder / "eiao").read_bytes())
    pin = SOURCES["monthly_eiao"]
    return dict(schema="europe-monthly-v1", source="U.S. Energy Information Administration",
                license_url="https://www.eia.gov/about/copyrights_reuse.php",
                inputs=dict(eiao=dict(url=pin["download"], sha256=pin["sha256"], bytes=pin["bytes"], collected=pin["release"])),
                ngpl=dict(basis="Natural gas plant liquids / production", unit="thousand barrels per day",
                          columns=["value", "raw", "CSV record"], countries=liquids(folder / "eiao", EUROPE)))


def official(folder):
    files = europe_official.production(folder)
    for path, doc in files.items():
        if (ROOT / path).exists():
            europe_official.keep_receipts(doc, read(ROOT / path))
    europe_official.validate(files)
    return {Path(path): doc for path, doc in files.items()}


def validate(files):
    info = files[WELLS / "index.json"]
    shards = {k: v for k, v in files.items() if k.parent.parent == WELLS}
    if (info["schema"] != "europe-ihfc-v1" or info["marine"]["url"] != SEA
            or info["source"]["sha256"] != SOURCES["africa_ihfc"]["sha256"]
            or info["shards"] != {k.relative_to(WELLS).as_posix(): len(v) for k, v in shards.items()}):
        raise ValueError("European drilling inputs")
    dutch = info["summaries"]["NLD"]
    oil_gas = sum(n for kind, n in dutch["counts"]["type_raw"].items() if "hydrocarbon" in kind)
    if info["summaries"].keys() != {"NLD", "NOR"} or any(
            sum(dutch["counts"][k].values()) != dutch["count"] or dutch["count"] != oil_gas
            for k in ("status_raw", "setting_raw", "form_raw")):
        raise ValueError("Dutch borehole summary")
    for iso, item in info["summaries"].items():
        counts = item["counts"]
        if iso != "NLD" and (item["count"] != counts["exploration"]["listed"] + counts["development"]["listed"]
                or any(sum(c["status_raw"].values()) != c["listed"] for c in counts.values() if "status_raw" in c)):
            raise ValueError(("Wellbore summary", iso))
    seen, coords = set(), set()
    for path, rows in shards.items():
        iso = path.parent.name
        for r in rows:
            loc = r["location"]
            xy = loc["lon"], loc["lat"]
            if (iso not in EUROPE or r["country_iso3"] != iso or r["id"] in seen or xy in coords
                    or not re.fullmatch("ihfc:R24-P[0-9]{6}", r["id"]) or not r["reference_ids"]
                    or r["status_raw"] is not None or r["operator"] is not None
                    or not (BBOX[0] <= xy[0] <= BBOX[2] and BBOX[1] <= xy[1] <= BBOX[3])
                    or (loc["setting"], r["geo_check"]) not in (("onshore", "ok"), ("offshore", "offshore_ok"))):
                raise ValueError(r["id"])
            seen.add(r["id"])
            coords.add(xy)
    doc = files[MONTHLY]
    if (doc["schema"] != "europe-monthly-v1" or doc["inputs"]["eiao"]["sha256"] != SOURCES["monthly_eiao"]["sha256"]
            or not doc["ngpl"]["countries"] or not doc["ngpl"]["countries"].keys() <= set(EUROPE)):
        raise ValueError("European monthly coverage")
    for node in doc["ngpl"]["countries"].values():
        for month, (value, raw, _) in node.items():
            if (not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month) or value != float(raw)
                    or not math.isfinite(value) or value < 0):
                raise ValueError(("Monthly observation", month))


def validate_public():
    paths = [MONTHLY, *(p.relative_to(ROOT) for p in (ROOT / WELLS).rglob("*.json"))]
    validate({p: read(ROOT / p) for p in paths})
    europe_official.validate({p.relative_to(ROOT).as_posix(): read(p) for p in (ROOT / europe_official.FOLDER).glob("*.json")})


def stage(folder, cache, online):
    if online:
        for name, url in (("heat.zip", SOURCES["africa_ihfc"]["download"]), ("europe_sea.json", SEA),
                          ("eiao", SOURCES["monthly_eiao"]["download"]),
                          *((s + ".full", "https://www.eia.gov/international/data/csv/" + s + ".csv") for s in ANNUAL_FILES), *europe_official.DOWNLOADS.items()):
            (folder / name).write_bytes(public_file({"download": url}))
    files = {**wells(folder, cache), MONTHLY: monthly(folder)}
    validate(files)
    return {**files, **official(folder), **energy(folder, EUROPE)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="folder with heat.zip, europe_sea.json, eiao, the three EIA annual .full files and europe_official.DOWNLOADS")
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        files = stage(args.offline or Path(tmp), args.cache, args.offline is None)
    removed = {p.relative_to(ROOT) for p in (ROOT / WELLS).rglob("*.json")} - files.keys()
    if removed:
        raise SystemExit(f"Review removed drilling shards: {sorted(removed)}")
    info = files[WELLS / "index.json"]
    print("IHFC", info["shards"], info["excluded"])
    for path, obj in files.items():
        raw, dest = encode(obj), ROOT / path
        if not dest.exists() or dest.read_bytes() != raw:
            print("changed", path)
            if args.write_draft:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw)


if __name__ == "__main__":
    main()
