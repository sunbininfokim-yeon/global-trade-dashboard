"""Thermal power plants for the consumption tab of the resource monitor, from two GEM workbooks.

Reads the Global Coal Plant Tracker and the Global Oil and Gas Plant Tracker and writes one file per country with
the units that are operating or under construction. Capacity in MW is what a unit can deliver. It is not fuel use,
and nothing here turns it into fuel use: the capacity factor, heat rate and CO2 columns of the coal workbook are
GEM estimates and are left out. The two trackers have different size limits, so they are never added together.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "resource_monitor"))
PUBLIC = HERE.parents[1] / "public/data"
DATA = PUBLIC / "power_plants"
CROSSWALK = PUBLIC / "resource_monitor/country_crosswalk.json"
CACHE = Path.home() / ".cache/resource_monitor"

WIKI = "https://www.gem.wiki/"
LICENSE = "Creative Commons Attribution 4.0 International License"
SOURCES = {
    "gcpt": dict(dataset="GEM GCPT", release="2026-07", file="gcpt.xlsx", sheet="Units", intro="About",
                 bytes=3478379, sha256="621b86568996b8c50724fa3d61acbbd833b796144be7d0e6ce8e411c8dd16a30",
                 license="CC BY 4.0", url="https://globalenergymonitor.org/projects/global-coal-plant-tracker/",
                 citation="Global Energy Monitor, Global Coal Plant Tracker, July 2026 release.",
                 scope="30MW 이상 석탄 발전 설비"),
    "gogpt": dict(dataset="GEM GOGPT", release="2026-08", file="gogpt.xlsx", sheet="Gas & Oil Units", intro="About",
                  bytes=3290318, sha256="920dcf34c6bfc60fa95ba84a8a82e6fd9eb484ee920e3828a9cdb47b2f70b316",
                  license="CC BY 4.0", url="https://globalenergymonitor.org/projects/global-oil-gas-plant-tracker/",
                  citation="Global Energy Monitor, Global Oil and Gas Plant Tracker, August 2026 release.",
                  scope="50MW 이상 석유·가스 발전 설비(EU·영국은 20MW 이상)"),
}
STATUSES = ("operating", "construction")
# Units the release still lists as operating although the operator has announced their closure. They are left out
# and named in index.json. A release that catches up stops the build, so that the entry is removed here.
JERA_2025 = "https://www.jera.co.jp/en/news/information/20250930_2275"
RETIRED = {
    "G100000403929": dict(plant="gogpt:L100000405145", name="5", mw=600, retired="2025-09", source=JERA_2025),
    "G100000403930": dict(plant="gogpt:L100000405145", name="6", mw=600, retired="2025-09", source=JERA_2025),
    "G100000404110": dict(plant="gogpt:L100000405186", name="1", mw=600, retired="2025-09", source=JERA_2025),
}
# One fuel family each, or several. Works-gas units burn blast furnace or coke oven gas, not natural gas.
FAMILIES = {"fossil gas": "gas", "fossil liquids": "oil", "industrial by-product": "byproduct", "coal": "coal",
            "bioenergy": "bio", "other": "other"}
CATEGORIES = ("coal", "gas", "oil", "byproduct", "other", "multi")
# Labels of the oil and gas tracker that the facility crosswalk has no row for.
EXTRA_COUNTRIES = {
    "Aruba": "ABW", "Bahamas": "BHS", "Bermuda": "BMU", "Cayman Islands": "CYM", "Djibouti": "DJI", "Gibraltar": "GIB",
    "Guadeloupe": "GLP", "Guam": "GUM", "Isle of Man": "IMN", "Lithuania": "LTU", "Macao": "MAC", "Maldives": "MDV",
    "Malta": "MLT", "Martinique": "MTQ", "Mauritius": "MUS", "Puerto Rico": "PRI", "Réunion": "REU",
    "Seychelles": "SYC", "Western Sahara": "ESH",
}
BORDER_KM = 15
PLANT_FIELDS = ("owner", "owner_imputed", "parent", "parent_imputed", "operator", "captive", "coal_type", "coal_source", "fuel",
                "alt_fuel", "tech")


def text(value):
    value = " ".join(str(value).split()) if value is not None else ""
    return value if value and value.lower() not in ("unknown", "not found", "none") else None


def year(value):
    if value is None:
        return None
    if not isinstance(value, (int, float)) or value != int(value) or not 1890 <= value <= 2100:
        raise ValueError(("Unexpected year", value))
    return int(value)


def names_only(value):
    """Shares that GEM imputed itself are estimates. Keep who owns the unit, not how much."""
    return re.sub(r"\s*\[[\d.]+%\]", "", value) if value else value


def wiki_page(url):
    if not url or not url.startswith(WIKI):
        raise ValueError(("Wiki page", url))
    return url[len(WIKI):]


def families(fuel):
    found = []
    for part in fuel.split(", "):
        head = part.split(":")[0].strip()
        if head not in FAMILIES:
            raise ValueError(("New fuel family", fuel))
        if FAMILIES[head] not in found:
            found.append(FAMILIES[head])
    return found


def category(found):
    if len(found) > 1:
        return "multi"
    if found[0] not in CATEGORIES:
        raise ValueError(("Not a coal, oil or gas unit", found))
    return found[0]


def rows(key, cache):
    from openpyxl import load_workbook
    src = SOURCES[key]
    path = cache / src["file"]
    raw = path.read_bytes()
    if len(raw) != src["bytes"] or sha256(raw).hexdigest() != src["sha256"]:
        raise ValueError(f"{key}: not the pinned release")
    book = load_workbook(path, data_only=True, read_only=True)
    try:
        if not any(LICENSE in str(c) for row in book[src["intro"]].iter_rows(max_row=8, values_only=True) for c in row):
            raise ValueError(f"{key}: license_pending")
        sheet = book[src["sheet"]].iter_rows(values_only=True)
        head = next(sheet)
        for row in sheet:
            if row[0]:
                yield dict(zip(head, row))
    finally:
        book.close()


def coal_unit(r):
    found = ["coal"]
    return dict(
        plant=r["GEM location ID"], id=r["GEM unit/phase ID"], country=r["Country/Area"], iso=r["Country ISO 3"],
        plant_name=text(r["Plant name"]), name_local=text(r["Plant name (local)"]), url=text(r["Wiki URL"]),
        place=text(r["Location"]), region=text(r["Subnational unit (province, state)"]),
        name=text(r["Unit name"]), category=category(found), mw=r["Capacity (MW)"], status=r["Status"],
        year=year(r["Start year"]), retire=year(r["Planned retirement"]), tech=text(r["Combustion technology"]),
        coal_type=text(r["Coal type"]), coal_source=text(r["Coal source"]), alt_fuel=text(r["Alternate Fuel"]),
        chp=r["CHP"] == "yes", captive=text(r["Captive"]), owner=text(r["Owner"]), parent=text(r["Parent"]),
        lon=r["Longitude"], lat=r["Latitude"], accuracy=r["Location accuracy"])


def gas_unit(r):
    fuel = text(r["Fuel"])
    found = families(fuel)
    imputed, parent_imputed = r["Owner Share Imputed"] == "Y", r["Parent Share Imputed"] == "Y"
    owner, parent = text(r["Owner(s)"]), text(r["Parent(s)"])
    return dict(
        plant=r["GEM location ID"], id=r["GEM unit ID"], country=r["Country/Area"], iso=None,
        plant_name=text(r["Plant name"]), name_local=text(r["Plant Name in Local Language / Script"]),
        url=text(r["Wiki URL"]), place=text(r["City"]), region=text(r["State/Province"]),
        name=text(r["Unit name"]), category=category(found), families=found if len(found) > 1 else None, fuel=fuel,
        mw=r["Capacity (MW)"], status=r["Status"], year=year(r["Start year"]), retire=year(r["Planned retire"]),
        tech=text(r["Turbine/Engine Technology"]), chp=r["CHP"] == "yes", captive=text(r["Captive industry type"]),
        operator=text(r["Operator(s)"]), owner=names_only(owner) if imputed else owner, owner_imputed=imputed,
        parent=names_only(parent) if parent_imputed else parent, parent_imputed=parent_imputed,
        lon=r["Longitude"], lat=r["Latitude"], accuracy=r["Location accuracy"])


READERS = {"gcpt": coal_unit, "gogpt": gas_unit}


def iso_of(unit, cross):
    iso = cross.get(unit["country"]) or EXTRA_COUNTRIES.get(unit["country"]) or unit["iso"]
    if not iso or (unit["iso"] and unit["iso"] != iso):
        raise ValueError(("Country label", unit["country"], unit["iso"], iso))
    return iso


def group(key, units):
    """One plant per tracker and GEM location. Values that all units share are stored once."""
    first = units[0]
    if len({(u["plant_name"], u["iso3"]) for u in units}) != 1:
        raise ValueError(("Plant with two names or countries", first["plant"]))
    # Units can carry their own point. Keep the exact point that stands for the most capacity, never an average.
    points = defaultdict(float)
    for u in units:
        points[u["accuracy"] != "exact", u["lon"], u["lat"]] += u["mw"]
    rough, lon, lat = min(points, key=lambda p: (p[0], -points[p], p[1:]))
    plant = dict(id=f"{key}:{first['plant']}", name=first["plant_name"], name_local=first["name_local"],
                 region=first["region"], place=first["place"], lon=lon, lat=lat,
                 accuracy="approximate" if rough else "exact",
                 points=len({p[1:] for p in points}) if len({p[1:] for p in points}) > 1 else None,
                 wiki=wiki_page(first["url"]))
    shared = {k for k in PLANT_FIELDS if len({u.get(k) for u in units}) == 1}
    plant.update({k: first.get(k) for k in PLANT_FIELDS if k in shared})
    keep = ("id", "name", "category", "families", "mw", "status", "year", "retire", "chp",
            *(k for k in PLANT_FIELDS if k not in shared))
    order = sorted(units, key=lambda u: (STATUSES.index(u["status"]), u["year"] or 9999, u["id"]))
    plant["units"] = [{k: u[k] for k in keep if u.get(k)} for u in order]
    return {k: v for k, v in plant.items() if v}


def locate(plant, iso, world):
    # Territories that the boundary file draws as part of another country cannot be checked.
    if iso not in world.countries:
        return "unchecked"
    check, detail = world.check(iso, dict(lon=plant["lon"], lat=plant["lat"], setting="onshore"), BORDER_KM)
    if check == "mismatch":
        plant["map_id"] = detail["map_id"]
    return check


def tally(plants):
    out = {}
    for p in plants:
        for u in p["units"]:
            cell = out.setdefault(u["category"], {}).setdefault(u["status"], dict(mw=0, units=0, plants=set()))
            cell["mw"] += u["mw"]
            cell["units"] += 1
            cell["plants"].add(p["id"])
    return {c: {s: dict(mw=round(v["mw"], 1), units=v["units"], plants=len(v["plants"]))
                for s in STATUSES if (v := out[c].get(s))} for c in CATEGORIES if c in out}


def number(value, low, high):
    value = float(value)
    if not low <= value <= high:
        raise ValueError(("Out of range", value))
    return int(value) if value == int(value) else value


def generate(cache, world):
    cross = json.loads(CROSSWALK.read_bytes())
    countries, seen, left_out, checks, closed = defaultdict(list), set(), {}, Counter(), set()
    for key, read in READERS.items():
        sites, skipped = defaultdict(list), Counter()
        for r in rows(key, cache):
            if r["Status"] not in STATUSES:
                skipped[re.sub(r" - inferred.*", "", r["Status"])] += 1
                continue
            u = read(r)  # a row can be one turbine, a combined cycle block or a whole phase
            if u["id"] in seen or not u["plant_name"]:
                raise ValueError(("Repeated or unnamed unit", u["id"]))
            seen.add(u["id"])
            if fix := RETIRED.get(u["id"]):
                if (f"{key}:{u['plant']}", u["name"], number(u["mw"], 1, 5000), u["status"]) != (fix["plant"], fix["name"], fix["mw"], "operating"):
                    raise ValueError(("Retired unit changed in the release", u["id"]))
                closed.add(u["id"])
                continue
            u.update(iso3=iso_of(u, cross), mw=number(u["mw"], 1, 5000), lon=number(u["lon"], -180, 180),
                     lat=number(u["lat"], -90, 90))
            if u["accuracy"] not in ("exact", "approximate"):
                raise ValueError(("Location accuracy", u["id"]))
            sites[u["plant"]].append(u)
        left_out[key] = dict(sorted(skipped.items()))
        for units in sites.values():
            plant = group(key, units)
            check = locate(plant, units[0]["iso3"], world)
            checks[check] += 1
            if check != "ok":
                plant["geo_check"] = check
            countries[units[0]["iso3"]].append(plant)
    if closed != RETIRED.keys():
        raise ValueError(("The release no longer lists these as operating", sorted(RETIRED.keys() - closed)))
    files = {}
    for iso, plants in sorted(countries.items()):
        files[f"countries/{iso}.json"] = sorted(plants, key=lambda p: p["id"])
    files["index.json"] = dict(
        schema="power-plants-v1", statuses=list(STATUSES), categories=list(CATEGORIES),
        wiki=WIKI, note="Capacity in MW. Not fuel use, and no fuel use is derived from it. Trackers have different size limits: do not add them.",
        sources={k: {f: v for f, v in s.items() if f not in ("sheet", "intro", "file")} for k, s in SOURCES.items()},
        left_out_units=left_out, retired_after_release=[dict(id=i, **f) for i, f in sorted(RETIRED.items())],
        geo_check=dict(sorted(checks.items())),
        countries={iso: tally(plants) for iso, plants in sorted(countries.items())})
    return files


def validate(files):
    index = files["index.json"]
    shards = {k[10:-5]: v for k, v in files.items() if k.startswith("countries/")}
    if index["countries"].keys() != shards.keys() or set(files) != {"index.json", *(f"countries/{i}.json" for i in shards)}:
        raise ValueError("Country files")
    seen = set()
    for iso, plants in shards.items():
        if not re.fullmatch("[A-Z]{3}", iso) or tally(plants) != index["countries"][iso]:
            raise ValueError(("Country totals", iso))
        for p in plants:
            key = p["id"].split(":")[0]
            if p["id"] in seen or key not in SOURCES or not p["units"] or p["accuracy"] not in ("exact", "approximate"):
                raise ValueError(("Plant", p["id"]))
            seen.add(p["id"])
            for u in p["units"]:
                if (u["id"] in seen or u["id"] in RETIRED or u["status"] not in STATUSES or not u["mw"] > 0
                        or (u["category"] == "coal") != (key == "gcpt") or ("families" in u) != (u["category"] == "multi" and key == "gogpt" and len(u.get("families", [])) > 1)):
                    raise ValueError(("Unit", u["id"]))
                seen.add(u["id"])
            if any("%" in str(r.get(f)) for r in (p, *p["units"]) for f in ("owner", "parent") if r.get(f + "_imputed")):
                raise ValueError(("Imputed share published", p["id"]))
    return seen


def encode(name, obj):
    if name == "index.json":
        return (json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=1) + "\n").encode()
    # One plant per line keeps the difference of a new release readable.
    lines = ",\n".join(json.dumps(p, ensure_ascii=False, allow_nan=False, separators=(",", ":")) for p in obj)
    return f"[\n{lines}\n]\n".encode()


def load(folder=DATA):
    return {p.relative_to(folder).as_posix(): json.loads(p.read_bytes()) for p in sorted(folder.rglob("*.json"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE, help="folder with gcpt.xlsx, gogpt.xlsx and the Natural Earth zip")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    from geo import boundaries
    files = generate(args.cache, boundaries(args.cache))
    validate(files)
    old = {p.relative_to(DATA).as_posix() for p in DATA.rglob("*.json")}
    if old - files.keys():
        raise SystemExit(f"Review countries that disappeared: {sorted(old - files.keys())}")
    changed = 0
    for name, obj in files.items():
        raw, dest = encode(name, obj), DATA / name
        if dest.exists() and dest.read_bytes() == raw:
            continue
        changed += 1
        if args.write:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
    print(files["index.json"]["geo_check"], len(files) - 1, "countries")
    print(changed, "files changed" if args.write else "differences (dry run)")


if __name__ == "__main__":
    main()
