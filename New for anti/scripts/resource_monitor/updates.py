"""Check the regional update files and write the index the page reads.

updates/<region>.json holds statuses, output, reserves and power-sector fuel use that a person or session
checked in company reports and official statistics. They are inputs, not products of build.py, and they never
change the facility files. This script only checks them and records which countries each file covers.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from build import encode
from fetch_gem import DATA
from regional import REGIONS
import shards

FOLDER = "updates"
INDEX = "index.json"
SCOPES = {
    "cis": ("cis_central_asia", "ukraine", "mongolia"), "mena": ("mena", "saudi_arabia"),
    **{name: (name,) for name in ("europe", "north_america", "northeast_asia", "south_asia", "southeast_asia",
                                  "latin_america", "africa", "russia", "oceania")},
}
STATUSES = {"operating", "development", "shut_in", "closed"}
SCOPE_WORDS = {"mine", "operator", "project", "plant"}
# Capacity, sales targets and forecasts are not output.
NOT_OUTPUT = re.compile(r"guidance|forecast|nameplate|설계 ?능력|목표|전망치", re.I)


def require(ok, context):
    if not ok:
        raise ValueError(context)


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def check_source(source, context):
    require(isinstance(source, dict) and source.get("title") and source.get("publisher")
            and str(source.get("url", "")).startswith(("https://", "http://")), (context, "source"))


def check_output(rows, context):
    seen = set()
    for m in rows:
        require(number(m["value"]) and m["value"] >= 0 and m["unit"] and m["basis"] and m["commodity"], (context, m))
        require(type(m["year"]) is int and 2020 <= m["year"] <= 2026 and m["scope"] in SCOPE_WORDS, (context, m))
        require(not NOT_OUTPUT.search(m["basis"]), (context, "not output", m["basis"]))
        key = (m["commodity"], m["year"], m["reporting_period"], m["basis"], m["scope"], m["unit"])
        require(key not in seen, (context, "duplicate", key))
        seen.add(key)
        if m.get("source"):
            check_source(m["source"], context)


def check_reserves(rows, context):
    for m in rows:
        require(m["kind"] in ("reserves", "resources") and m["quantity"] in ("ore", "contained_metal"), (context, m))
        require(number(m["value"]) and m["value"] > 0 and m["unit"] and m["commodity"], (context, m))
        # Without a date and a reporting standard a reserve figure cannot be compared with anything.
        require(re.fullmatch(r"\d{4}-\d{2}", str(m["as_of"])) and m["standard"] and m["category"] and m["basis"], (context, m))
        require(m["scope"] in SCOPE_WORDS, (context, m))
        if m.get("source"):
            check_source(m["source"], context)


def check(name, data, sites, plants):
    require(name in SCOPES and data["region"] == name and data["schema_version"] == "region_updates_v1", name)
    allowed = {iso for region in SCOPES[name] for iso in REGIONS[region]}
    for field, known in (("facilities", sites), ("power_plants", plants)):
        ids = Counter(x["id"] for x in data[field])
        require(not ids or max(ids.values()) == 1, (name, field, "duplicate id"))
        for x in data[field]:
            context = (name, x["id"])
            require(x["iso3"] in allowed and known.get(x["id"]) == x["iso3"], (context, "country"))
            require(x["status"] in STATUSES and re.fullmatch(r"\d{4}-\d{2}", str(x["status_as_of"])), (context, "status"))
            check_source(x["source"], context)
            check_output(x["production"], context)
            check_reserves(x.get("reserves") or [], context)
    seen = set()
    for x in data["power_fuel"]:
        context = (name, x["iso3"], x["fuel"], x["period"])
        require(x["iso3"] in allowed and x["fuel"] in ("coal", "gas", "oil") and number(x["value"]) and x["value"] >= 0
                and x["unit"] and x["coverage"], context)
        key = (*context, x["coverage"], x["unit"])
        require(key not in seen, (context, "duplicate"))
        seen.add(key)
        check_source(x["source"], context)
    require(all(x["reason"] for x in data["not_confirmed"]), (name, "not_confirmed"))


def known_ids(root=DATA):
    sites = {f["id"]: iso for iso, rows in shards.load_shards(root).items() for f in rows}
    plants = {p["id"]: path.stem for path in (root.parent / "power_plants/countries").glob("*.json")
              for p in json.loads(path.read_bytes())}
    return sites, plants


def index(root=DATA):
    sites, plants = known_ids(root)
    regions, summary = {}, {}
    for path in sorted((root / FOLDER).glob("*.json")):
        if path.name == INDEX:
            continue
        data = json.loads(path.read_bytes())
        check(path.stem, data, sites, plants)
        regions[path.stem] = [iso for region in SCOPES[path.stem] for iso in REGIONS[region]]
        summary[path.stem] = dict(facilities=len(data["facilities"]), power_plants=len(data["power_plants"]),
                                  with_output=sum(bool(x["production"]) for x in data["facilities"]),
                                  with_reserves=sum(bool(x.get("reserves")) for x in data["facilities"]),
                                  power_fuel=len(data["power_fuel"]), not_confirmed=len(data["not_confirmed"]))
    return dict(schema_version="region_updates_index_v1", regions=regions, summary=summary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    result = index()
    for name, row in result["summary"].items():
        print(name, row)
    if args.write:
        name = f"{FOLDER}/{INDEX}"
        (DATA / name).write_bytes(encode(name, result))


if __name__ == "__main__":
    main()
