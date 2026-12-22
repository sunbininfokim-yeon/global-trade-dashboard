"""Stage reviewed Latin America monthly series and refinery ownership outside the repository."""
import argparse
from copy import deepcopy
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from africa_energy import apply_ownership
from africa_monthly import liquids, OIL
from build import encode
from fetch_gem import DATA, HERE, SOURCES, public_file
from regional import LATAM

MONTHLY = DATA.parent / "energy_production/latin_monthly_v1.json"
BASIS = "Natural gas plant liquids (NGPL) / production"
UNIT = "thousand barrels per day"


def read(path):
    return json.loads(path.read_bytes())


def receipt(raw, previous):
    digest = sha256(raw).hexdigest()
    if digest == previous["sha256"]:
        if len(raw) != previous["bytes"]:
            raise ValueError("Input size mismatch")
        return previous
    return dict(bytes=len(raw), sha256=digest, collected=date.today().isoformat())


def check_history(current, previous):
    for iso, prior in previous.items():
        if not prior.keys() <= current.get(iso, {}).keys():
            raise ValueError(("Missing monthly records", iso))


def check_monthly(doc, *, pinned=True):
    src = SOURCES["monthly_eiao"]
    if (doc["schema"] != "latin-monthly-v1" or doc["url"] != OIL or doc["basis"] != BASIS
            or doc["unit"] != UNIT or doc["columns"] != ["value", "raw", "CSV record"]
            or doc["frequency"] != "monthly" or not doc["countries"]):
        raise ValueError("EIA monthly identity")
    if pinned and any(doc["input"][k] != src[k] for k in ("sha256", "bytes")):
        raise ValueError("Review shared EIA input before adoption")
    if pinned:
        crude = read(MONTHLY.parent / "monthly_v1.json")
        if set(doc["countries"]) != set(crude["countries"]).intersection(LATAM):
            raise ValueError("Missing NGPL country")
    seen = set()
    for iso, months in doc["countries"].items():
        if iso not in LATAM or not months:
            raise ValueError(("Unexpected monthly coverage", iso))
        for month, (value, raw, line) in months.items():
            if (not re.fullmatch(r"20\d\d-(?:0[1-9]|1[0-2])", month) or month > date.today().isoformat()[:7]
                    or type(value) not in (float, int) or not math.isfinite(value) or value < 0
                    or not isinstance(raw, str) or float(raw) != value
                    or type(line) is not int or line < 2 or line in seen):
                raise ValueError(("Invalid EIA monthly value", iso, month))
            seen.add(line)


def monthly(path):
    # Use the existing crude adapter, keeping its national series separate from NGPL.
    sys.path.insert(0, str(HERE.parent / "energy_production"))
    try:
        from monthly import production
    finally:
        sys.path.pop(0)
    crude = production(path)
    prior = read(MONTHLY.parent / "monthly_v1.json")
    check_history(crude["countries"], prior["countries"])
    pin = SOURCES["monthly_eiao"]
    previous = read(MONTHLY) if MONTHLY.is_file() else {}
    old = previous.get("input", dict(bytes=pin["bytes"], sha256=pin["sha256"], collected=pin["release"]))
    doc = dict(schema="latin-monthly-v1", url=OIL, source=crude["source"], license_url=crude["license_url"],
               input=receipt(path.read_bytes(), old), basis=BASIS, unit=UNIT, frequency="monthly",
               columns=crude["columns"], countries=liquids(path, LATAM))
    check_monthly(doc, pinned=False)
    check_history(doc["countries"], previous.get("countries", {}))
    if set(doc["countries"]) != set(crude["countries"]).intersection(LATAM):
        raise ValueError("Review EIA country coverage")
    return doc, {iso: rows for iso, rows in crude["countries"].items() if iso in LATAM}


def candidate(site, raw):
    from validate import validate_record
    result = deepcopy(site)
    apply_ownership(result, json.loads(raw), {})
    validate_record(result, result["country_iso3"])
    return result["owners"]


def stage(folder, online):
    def fetch(key):
        src = SOURCES[key]
        path = folder / src["public_file"]
        if online:
            path.write_bytes(public_file(src))
        return path

    series, crude = monthly(fetch("monthly_eiao"))
    pins = read(HERE / "refinery_inputs.json")
    changes = {}
    seen = set()
    for iso in LATAM:
        path = DATA / "countries" / (iso + ".json")
        for site in read(path) if path.exists() else ():
            if site["facility_type"] != "oil_refinery":
                continue
            uid = site["id"][3:]
            raw = fetch("ct_owner_" + uid).read_bytes()
            owners = candidate(site, raw)
            new = receipt(raw, pins[uid])
            if new != pins[uid] or owners != site["owners"]:
                changes[site["id"]] = dict(country=iso, previous=site["owners"], owners=owners, pin=new)
            seen.add(uid)
    if len(seen) != 61:
        raise ValueError("Review Latin refinery coverage")
    return {MONTHLY.name: series, "crude_review.json": dict(input=series["input"], countries=crude,
            basis=read(MONTHLY.parent / "monthly_v1.json")["basis"], unit=UNIT, url=OIL),
            "ownership_review.json": dict(checked=len(seen), changes=changes)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="directory with eiao and ct-owner-<id>.json")
    parser.add_argument("--out", type=Path, required=True, help="new draft folder outside the repository")
    args = parser.parse_args()
    dest = args.out.resolve()
    repo = HERE.parents[2]
    if dest.exists() or dest == repo or repo in dest.parents:
        parser.error("Use a new external draft directory")
    with TemporaryDirectory() as tmp:
        files = stage(args.offline or Path(tmp), args.offline is None)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        for name, obj in files.items():
            (Path(tmp) / name).write_bytes(encode(name, obj))
        Path(tmp).rename(dest)
    print(len(files[MONTHLY.name]["countries"]), "NGPL countries,",
          len(files["ownership_review.json"]["changes"]), "refinery input changes")


if __name__ == "__main__":
    main()
