"""Stage CIS, Ukraine and Mongolia historical drilling sites and EIA monthly crude and NGPL. No forecast and no publication."""
import argparse
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from africa_monthly import CODES, liquids, outlook
from africa_wells import CITATION, LICENCE, ocean
from extra_sources import marine_digest
from fetch_gem import CACHE, DATA, SOURCES, public_file, verify
from geo import World, boundaries
from refresh_latin import classify, historical
from regional import CIS, MONGOLIA, UKRAINE

ROOT = DATA.parent
# Published separately: Ukraine and Mongolia are not CIS members. STEO codes exist only for two CIS producers.
GROUPS = {"cis": (CIS, ("AJ", "KZ")), "ukr_mng": (UKRAINE + MONGOLIA, ())}


def places(group):
    return Path("wells") / group, Path(f"energy_production/{group}_monthly_v1.json")


BBOX = (20, 34, 125, 57)
# Black Sea, Azov and Caspian. The Caspian lines are a cartographic reference, not a legal boundary.
SEA = ("https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0"
       "&request=GetFeature&typeName=eez&outputFormat=application/json&bbox=27,36,56,48")
# IHFC notes that Caspian coordinates were read from a map to 0.083 degrees.
MAP_ERROR = 0.083
SCHEMA = {"cis": ("cis-ihfc-v1", "cis-monthly-v1"), "ukr_mng": ("ukr-mng-ihfc-v1", "ukr-mng-monthly-v1")}


def read(path):
    return json.loads(path.read_bytes())


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def surrounded(site, maps, zones, scope):
    """Accept an offshore site only when every position within the stated map error has the same country."""
    loc, iso = site["location"], site["country_iso3"]
    for dx in (-MAP_ERROR, 0, MAP_ERROR):
        for dy in (-MAP_ERROR, 0, MAP_ERROR):
            x, y = loc["lon"] + dx, loc["lat"] + dy
            if iso not in (classify(x, y, True, maps, zones, scope), classify(x, y, False, maps, zones, scope)):
                # One map can put a shore position on land and the other at sea.
                if any(m.check(iso, dict(lon=x, lat=y, setting="offshore"), 15)[0] != "offshore_ok" for m in maps):
                    return False
    return True


def wells(folder, cache, group):
    WELLS, SCOPE = places(group)[0], GROUPS[group][0]
    verify("africa_ihfc", (folder / "heat.zip").read_bytes())
    verify("world", (cache / "world.json").read_bytes())
    raw = (folder / "cis_sea.json").read_bytes()
    marine = dict(dataset="VLIZ Marine Regions EEZ WFS, Black Sea and Caspian", url=SEA, bytes=len(raw),
                  sha256=sha256(raw).hexdigest(), marine_sha256=marine_digest(raw),
                  license_url="https://www.marineregions.org/disclaimer.php", collected=date.today().isoformat())
    if (ROOT / WELLS / "index.json").exists():
        prior = read(ROOT / WELLS / "index.json")["marine"]
        if prior["marine_sha256"] != marine["marine_sha256"] or prior["url"] != SEA:
            raise ValueError("Review Caspian or Black Sea boundaries")
        marine = prior
    maps = boundaries(cache), World(read(cache / "world.json"))
    zones = ocean(folder / "cis_sea.json", minimum=10)
    sites, held = historical(folder / "heat.zip", maps, zones, bbox=BBOX, scope=SCOPE, existing={})
    files = {}
    for name, rows in sites.items():
        kept = [r for r in rows if r["location"]["setting"] == "onshore" or surrounded(r, maps, zones, SCOPE)]
        held["offshore_position_uncertain"] = held.get("offshore_position_uncertain", 0) + len(rows) - len(kept)
        if kept:
            files[WELLS / name] = kept
    files[WELLS / "index.json"] = dict(
        schema=SCHEMA[group][0], marine=marine,
        source=dict(citation=CITATION, license="CC BY 4.0", license_url=LICENCE, input="../IHFC/index.json",
                    sha256=SOURCES["africa_ihfc"]["sha256"]),
        changes="Historical hydrocarbon drilling observations. Rounded coordinates checked on two maps and offshore "
                "against VLIZ. IHFC gives no country, so the country is a geographic match and not a legal claim. "
                "Not a count of current wells.",
        position_error_deg=MAP_ERROR, excluded=held,
        shards={k.relative_to(WELLS).as_posix(): len(v) for k, v in sorted(files.items())})
    return files


def monthly(folder, group):
    SCOPE, CRUDE = GROUPS[group]
    verify("monthly_eiao", (folder / "eiao").read_bytes())
    verify("africa_steo", (folder / "STEO.zip").read_bytes())
    receipt = lambda key: dict(url=SOURCES[key]["download"], sha256=SOURCES[key]["sha256"],
                               bytes=SOURCES[key]["bytes"], collected=SOURCES[key]["release"])
    crude = outlook(folder / "STEO.zip", SOURCES["africa_steo"]["release"], CRUDE) if CRUDE else {}
    for item in crude.values():
        del item["outlook_only"]
    inputs = {"steo": receipt("africa_steo")} if CRUDE else {}
    steo = {"steo": dict(commodity="oil", columns=["value", "raw"], countries=crude)} if CRUDE else {}
    return dict(schema=SCHEMA[group][1], source="U.S. Energy Information Administration",
                license_url="https://www.eia.gov/about/copyrights_reuse.php",
                inputs=dict(**inputs, eiao=receipt("monthly_eiao")), **steo,
                ngpl=dict(basis="Natural gas plant liquids / production", unit="thousand barrels per day",
                          columns=["value", "raw", "CSV record"], countries=liquids(folder / "eiao", SCOPE)))


def validate(files, group):
    (WELLS, MONTHLY), (SCOPE, CRUDE) = places(group), GROUPS[group]
    info = files[WELLS / "index.json"]
    shards = {k: v for k, v in files.items() if k.parent.parent == WELLS}
    if (info["schema"] != SCHEMA[group][0] or info["marine"]["url"] != SEA
            or info["source"]["sha256"] != SOURCES["africa_ihfc"]["sha256"]
            or info["shards"] != {k.relative_to(WELLS).as_posix(): len(v) for k, v in shards.items()}):
        raise ValueError("Drilling inputs: " + group)
    seen, coords = set(), set()
    for path, rows in shards.items():
        iso = path.parent.name
        for r in rows:
            loc = r["location"]
            xy = loc["lon"], loc["lat"]
            if (iso not in SCOPE or r["country_iso3"] != iso or r["id"] in seen or xy in coords
                    or not re.fullmatch("ihfc:R24-P[0-9]{6}", r["id"]) or not r["reference_ids"]
                    or r["status_raw"] is not None or r["operator"] is not None
                    or not (BBOX[0] <= xy[0] <= BBOX[2] and BBOX[1] <= xy[1] <= BBOX[3])
                    or (loc["setting"], r["geo_check"]) not in (("onshore", "ok"), ("offshore", "offshore_ok"))):
                raise ValueError(r["id"])
            seen.add(r["id"])
            coords.add(xy)
    doc = files[MONTHLY]
    steo = doc.get("steo", {}).get("countries", {})
    if (doc["schema"] != SCHEMA[group][1] or doc["inputs"]["eiao"]["sha256"] != SOURCES["monthly_eiao"]["sha256"]
            or bool(CRUDE) != ("steo" in doc)
            or CRUDE and doc["inputs"]["steo"]["sha256"] != SOURCES["africa_steo"]["sha256"]
            or steo.keys() != {CODES[k][0] for k in CRUDE}
            or not doc["ngpl"]["countries"] or not doc["ngpl"]["countries"].keys() <= set(SCOPE)):
        raise ValueError("Monthly coverage: " + group)
    for iso, r in steo.items():
        if "outlook_only" in r or max(r["history"]) != r["last_historical"] or r["unit"] != "million barrels per day":
            raise ValueError(("STEO history", iso))
    for node in (*(r["history"] for r in steo.values()), *doc["ngpl"]["countries"].values()):
        for month, (value, raw, *_) in node.items():
            if (not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month) or value != float(raw)
                    or not math.isfinite(value) or value < 0):
                raise ValueError(("Monthly observation", month))


def validate_public():
    for group in GROUPS:
        folder, series = places(group)
        paths = [series, *(p.relative_to(ROOT) for p in (ROOT / folder).rglob("*.json"))]
        validate({p: read(ROOT / p) for p in paths}, group)


def stage(folder, cache, online):
    if online:
        for name, url in (("heat.zip", SOURCES["africa_ihfc"]["download"]), ("cis_sea.json", SEA),
                          ("eiao", SOURCES["monthly_eiao"]["download"]), ("STEO.zip", SOURCES["africa_steo"]["download"])):
            (folder / name).write_bytes(public_file({"download": url}))
    files = {}
    for group in GROUPS:
        part = {**wells(folder, cache, group), places(group)[1]: monthly(folder, group)}
        validate(part, group)
        files.update(part)
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="folder with heat.zip, cis_sea.json, eiao and STEO.zip")
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        files = stage(args.offline or Path(tmp), args.cache, args.offline is None)
    removed = {p.relative_to(ROOT) for g in GROUPS for p in (ROOT / places(g)[0]).rglob("*.json")} - files.keys()
    if removed:
        raise SystemExit(f"Review removed drilling shards: {sorted(removed)}")
    for group in GROUPS:
        info = files[places(group)[0] / "index.json"]
        print("IHFC", group, info["shards"], info["excluded"])
    for path, obj in files.items():
        raw, dest = encode(obj), ROOT / path
        if not dest.exists() or dest.read_bytes() != raw:
            print("changed", path)
            if args.write_draft:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw)


if __name__ == "__main__":
    main()
