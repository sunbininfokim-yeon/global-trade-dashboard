"""Build deterministic, country-keyed resource monitor data from pinned workbooks."""
import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from fetch_gem import BUILD_SOURCES, CACHE, DATA, SOURCES, verify, workbook
from geo import World, boundaries
from review_queue import QUEUE_PATH, review, swap_checks
from shards import SPLIT, split
from usgs import summaries, NATIONAL_PRODUCTS, SCOPE
import africa_energy
import africa_supply
import russia_supply
import latin_locations
import latin_primary
import oceania
import north_america
import prospects
import mena_sea
import site_fixes
import northeast_asia_supply
from usgs_geo import geocoded_sites, WD_POINTS
from metals import EXTRA_PRODUCTS, TYPES, metal_index, mine_sites, refineries, refinery_references
from production import attach_history, regional_metals
from regional import (GEM_PENDING, HISTORIES, HISTORY_REGION, HISTORY, HISTORY_BASIS, QUEUE, REGIONS, SUMMARY_REGIONS,
                      REGIONAL_TYPES, add_detail, add_furnaces, coverage, link_projects, reported_history)

BORDER_KM = 15
# Written by refresh_north_america.py from port statistics, not by this build.
PORT_CARGO = "port_cargo.json"
REFINERY_DETAIL = tuple(iso for name in ("africa", "russia", "latin_america", "cis_central_asia", "ukraine", "northeast_asia",
                                    "south_asia", "europe")
                        for iso in REGIONS[name])
MODULES = {
    "goget": ("oil_gas_field", ["oil", "gas"]),
    "gcmt": ("coal_mine", ["coal"]),
    "giomt": ("ore_mine", ["iron_ore"]),
    "gist": ("steel_plant", ["steel"]),
}
METALS = {}
FUELS = {"oil and gas": ["oil", "gas"], "oil": ["oil"], "gas": ["gas"],
         "gas and condensate": ["gas"]}
STATUS = {
    "operating": "operating", "operating pre-retirement": "operating",
    "proposed": "development", "in-development": "development",
    "construction": "development", "announced": "development",
    "discovered": "discovered", "mothballed": "shut_in",
    "mothballed pre-retirement": "shut_in", "closed": "closed",
    "abandoned": "closed", "retired": "closed",
}
# The workbook lists other countries in the name, not the country field.
SHARED_SUFFIXES = {
    "Saudi Arabia, Bahrain", "Kuwait, Saudi Arabia", "Kuwait, Saudi Arabia, Iran",
    "Thailand, Malaysia", "China, Japan", "Russia, Kazakhstan", "Kazakhstan, Russia",
    "Angola, Republic of the Congo", "United Arab Emirates, Iran", "Iran, Iraq",
    "Vietnam, Malaysia",
}


def shared(name, primary, cross):
    suffix = name.rsplit("(", 1)[-1].rstrip(")").removeprefix("East China Sea, ")
    if suffix in SHARED_SUFFIXES:
        countries = suffix.split(", ")
        if primary not in countries:
            raise ValueError(name)
        return [cross[c] for c in countries if c != primary]
    if len(set(suffix.split(", ")) & cross.keys()) > 1:
        raise ValueError(f"Review new shared area: {name}")
    return []


def rows(book, tab):
    it = book[tab].values
    headers = next(it)
    for n, row in enumerate(it, 2):
        if any(v not in ("", None) for v in row):
            yield n, dict(zip(headers, row))


def owners(value):
    if not value or value.lower() in ("unknown", "n/a"):
        return None
    result = []
    for part in value.split(";"):
        part = part.strip()
        if not part:
            continue
        match = re.fullmatch(r"(.+?)\s*\[(\d+(?:\.\d+)?)%\]", part)
        if match and float(match[2]) <= 100:
            result.append({"name": match[1], "share_pct": float(match[2])})
        else:
            result.append({"name": part, "share_pct": None})
    return result or None


def point(row, audit, fid):
    if "Coordinates" in row:
        lat, lon = row["Coordinates"].split(",")
    else:
        lat, lon = row["Latitude"], row["Longitude"]
    if lat in ("", None) and lon in ("", None):
        lon = lat = None
    else:
        try:
            y, x = float(lat), float(lon)
            if not (-90 <= y <= 90 and -180 <= x <= 180):
                raise ValueError
            lat, lon = round(y, 5), round(x, 5)
        except (ValueError, TypeError):
            audit["invalid_coordinates"].append(dict(id=fid, Latitude=lat, Longitude=lon))
            lon = lat = None
    accuracy = row.get("Coordinate accuracy") or row.get("Location Accuracy") or row.get("Location accuracy")
    return dict(lon=lon, lat=lat, accuracy=(accuracy or "unknown").lower(),
                setting=row.get("Onshore/Offshore", "unknown"))


def add_metric(record, kind, value, unit, year, basis, audit):
    if type(value) not in (int, float):
        return
    if not (type(year) in (int, float) and 1800 <= year <= 2026 and int(year) == year
            and unit and basis and math.isfinite(value)):
        audit["incomplete_metrics"][record["source"]["dataset"]] += 1
        return
    record["metrics"].append(dict(kind=kind, value=value, unit=unit, year=int(year), basis=basis))


def source(key):
    return {k: SOURCES[key][k] for k in ("dataset", "release", "url", "license")}


def facility(key, uid, name, country, row, raw, owner, audit, cross):
    kind, products = MODULES[key]
    fid = f"gem-{key}:{uid}"
    if not uid or not name:
        raise ValueError(fid)
    record = dict(id=fid, name=name, facility_type=kind,
                commodities=FUELS[row["Fuel type"]] if key == "goget" else products,
                country_iso3=cross[country],
                shared_with=shared(name, country, cross) if key == "goget" else [],
                location=point(row, audit, fid), status=STATUS.get((raw or "").lower(), "unknown"),
                status_raw=raw or None, operator=row.get("Operator") or None,
                owners=owners(owner), metrics=[], source=source(key))
    add_detail(record, key, row, audit)
    if key == "goget" and "detail" in record:
        if record["country_iso3"] in REGIONS["latin_america"] + REGIONS["oceania"]:
            record["detail"]["government_unit_id_raw"] = row["Government unit ID"] or None
            if record["location"]["lon"] is None:
                record["detail"]["has_source_outline"] = bool(row["Field outline (WKT)"])
        parent = (row.get("Parent(s)") or "").strip()
        record["detail"]["parents_raw"] = parent if parent.lower() not in ("", "unknown", "n/a") else None
    return record


def oil_gas(book, audit, cross):
    fields = {}
    for _, r in rows(book, "Field-level main data"):
        uid = r["Unit ID"]
        if uid in fields:
            raise ValueError(uid)
        fields[uid] = facility("goget", uid, r["Unit Name"], r["Country/Area"], r,
                               r["Status"], r["Owner(s)"], audit, cross)
        field = fields[uid]
        if field["country_iso3"] in mena_sea.SCOPE and r["Field outline (WKT)"]:
            audit.setdefault("field_outlines", {})[field["id"]] = mena_sea.outline(field, r["Field outline (WKT)"])
    for kind, q, unit in [("production", "Quantity (original)", "Units (original)"),
                          ("reserves", "Quantity", "Units")]:
        for _, r in rows(book, f"Field-level {kind} data"):
            field = fields[r["Unit ID"]]
            if cross[r["Country/Area"]] != field["country_iso3"]:
                raise ValueError(r["Unit ID"])
            fuel = r["Fuel description"]
            classification = r.get("Reserves classification", "production")
            basis = f"{fuel} / {classification}"
            if not fuel or not classification or "[not stated]" in basis:
                basis = None
            add_metric(field, kind, r[q], r[unit], r["Data Year"], basis, audit)
    projects = list(rows(book, "Project-level main data"))
    for region, scope in REGIONS.items():
        if region in GEM_PENDING:
            continue
        link_projects(projects, fields, cross, audit[region], scope)
    return fields.values()


def coal(book, audit, cross):
    mines = defaultdict(list)
    for tab in ("Non-closed mines", "Closed mines"):
        for n, r in rows(book, tab):
            r["row"] = f"{tab}!{n}"
            r.setdefault("Status", "Closed")
            mines[r["GEM Mine ID"]].append(r)
    history = defaultdict(list)
    for region, scope in HISTORIES.items():
        for uid, year, value in reported_history(book[HISTORY], cross, mines, audit[region], scope):
            history[uid].append((year, value))
    priority = ["Operating", "Mothballed", "Proposed", "Shelved", "Cancelled", "Closed"]
    for uid, phases in mines.items():
        if len({cross[r["Country / Area"]] for r in phases}) != 1:
            raise ValueError(uid)
        main = min(phases, key=lambda r: priority.index(r["Status"]))
        f = facility("gcmt", uid, main["Mine Name"], main["Country / Area"], main,
                     main["Status"], main["Owners"], audit, cross)
        if len(phases) > 1:
            f["phase_statuses"] = [r["Status"] for r in phases]
            audit["coal_phases"][uid] = dict(selected=main["row"], rows=[r["row"] for r in phases])
        for r in phases:
            suffix = f" / {r['row']} / {r['Status']}" if len(phases) > 1 else ""
            add_metric(f, "production", r["Production (Mtpa)"], "Mtpa", r["Year of Production"],
                       "Production (Mtpa)" + suffix, audit)
            label = "Total Reserves (Proven and Probable, Mt)"
            add_metric(f, "reserves", r.get(label), "Mt", r.get("Year of Total Reserves Recorded"),
                       label + suffix, audit)
        for year, value in history[uid]:
            # Annual output and the main sheet's rate have different definitions.
            if any(m["kind"] == "production" and m["unit"] == "Mtpa" and
                   m["year"] == year and m["value"] != value for m in f["metrics"]):
                audit[HISTORY_REGION[f["country_iso3"]]]["different_output_and_rate"].append(dict(id=uid, year=year))
            add_metric(f, "production", value, "Mt", year, HISTORY_BASIS, audit)
        yield f


def ore(book, audit, cross):
    for _, r in rows(book, "Main Data"):
        f = facility("giomt", r["GEM asset ID"], r["Asset name (English)"], r["Country/area"],
                     r, r["Operating status"], r["Owner (English)"], audit, cross)
        if f["country_iso3"] in ("GIN", "RUS"):
            f["detail"].update(parents_raw=r["Parent (English)"], parent_entity_ids_raw=r["Parent GEM entity ID"],
                               owner_entity_ids_raw=r["Owner GEM Entity ID"])
        for year in range(2022, 2026):
            label = f"Production {year} (ttpa)"
            add_metric(f, "production", r[label], "ttpa", year, label, audit)
        yield f


def steel(book, audit, cross):
    statuses = defaultdict(list)
    for _, r in rows(book, "Plant capacities and status"):
        statuses[r["GEM plant ID"]].append((cross[r["Country/area"]], r["Status"]))
    plants = {}
    for _, r in rows(book, "Plant data"):
        uid = r["GEM plant ID"]
        if uid in plants or any(i != cross[r["Country/area"]] for i, _ in statuses[uid]):
            raise ValueError(uid)
        raw = sorted({s for _, s in statuses[uid]})
        plants[uid] = facility("gist", uid, r["Plant name (English)"], r["Country/area"],
                               r, "; ".join(raw), r["Owner"], audit, cross)
    if statuses.keys() - plants.keys():
        raise ValueError("unmatched steel status")
    for _, r in rows(book, "Plant production"):
        plant = plants[r["GEM plant ID"]]
        for year in range(2019, 2026):
            add_metric(plant, "production", r[year], "ttpa", year, r["Type of production"], audit)
    return plants.values()


def country_index(shards, countries, covered, references):
    result = {iso: {} for iso in sorted(countries | shards.keys() | SCOPE)}
    for key, (kind, products) in MODULES.items():
        for iso, item in result.items():
            facilities = [r for r in shards.get(iso, []) if r["facility_type"] == kind]
            for product in products:
                count = sum(product in r["commodities"] for r in facilities)
                status = "ok" if count else "none_in_source" if facilities else "not_covered"
                item[product] = {"count": count or None, "status": status}
            if key == "goget" and facilities:
                item["oil"]["field_count"] = len(facilities)
                item["oil"]["both_count"] = sum(len(r["commodities"]) == 2 for r in facilities)
    for iso, item in result.items():
        if iso in SCOPE:
            n = sum(f["facility_type"] == "oil_refinery" for f in shards.get(iso, []))
            item["oil"]["refinery_count"] = n or None
            item["oil"]["refinery_status"] = "ok" if n else "none_in_source"
            if n:
                # The joint oil/gas view falls back to the oil count when
                # field_count is absent. Count the field subset of the shard
                # separately from whether GOGET covers this country.
                if "field_count" not in item["oil"]:
                    item["oil"].update(field_status=item["oil"]["status"], field_count=0)
                item["oil"].update(count=(item["oil"]["count"] or 0) + n, status="ok")
        metal_index(item, iso, shards.get(iso, []), covered)
        if iso in references:
            item["rare_earths"]["refinery_reference"] = True
    return result


def oil_refineries(cache, cross):
    raw = (cache / SOURCES["ct"]["public_file"]).read_bytes()
    verify("ct", raw)
    for row in json.loads(raw):
        iso = row["country"]
        if iso not in SCOPE:
            continue
        loc = row["centroid"]
        if (cross[iso] != iso or row["year"] != 2025 or row["sourceType"] != "point-source"
                or row["subsector"] != "oil-and-gas-refining" or loc["srid"] != 4326
                or row["capacityUnits"] != "BBL per day" or row["capacity"] < 0):
            raise ValueError(row["id"])
        yield dict(id="ct:" + str(row["id"]), name=row["name"], facility_type="oil_refinery",
                   commodities=["oil"], country_iso3=iso, shared_with=[], status="unknown",
                   status_raw=None, operator=None, owners=None, source=source("ct"),
                   location=dict(lon=round(loc["longitude"], 5), lat=round(loc["latitude"], 5),
                                 accuracy="unknown", setting="unknown"),
                   metrics=[dict(kind="capacity", value=row["capacity"], unit=row["capacityUnits"],
                                 year=row["year"], basis="Climate TRACE / refinery capacity input (may use earlier years)")])


def all_records(cache, cross, audit):
    for key, adapter in [("goget", oil_gas), ("gcmt", coal), ("giomt", ore), ("gist", steel)]:
        book = workbook(key, cache)
        try:
            yield from adapter(book, audit, cross)
        finally:
            book.close()
    yield from oil_refineries(cache, cross)
    yield from mine_sites(cache, cross, audit["icmm"])
    yield from refineries(cache, cross)
    yield from geocoded_sites(cache, cross)


def generate(cache, cross):
    raw = (cache / "world.json").read_bytes()
    verify("world", raw)
    display = World(json.loads(raw))
    world = boundaries(cache)
    shards = defaultdict(list)
    audit = dict(counts=Counter(), invalid_coordinates=[], missing_points=[], mismatches=[],
                 coal_phases={}, incomplete_metrics=Counter(), near_border=[], shared=[],
                 map_exceptions=display.special, boundary_exceptions=world.special,
                 boundary_source='ne10m', border_km=BORDER_KM)
    audit["mena"] = {"date_review": [], "self_references": []}
    for region in HISTORIES:
        audit[region] = dict(self_references=[], cross_border_links=[],
                             excluded_history=[], different_output_and_rate=[])
    for region in GEM_PENDING:
        audit[region] = {}
    distances = []
    seen = set()
    audit["icmm"] = {"secondary_ree_excluded": []}
    gis = list(africa_energy.gis_rows(cache))
    regional_rows = list(mena_sea.layers(cache, cross))
    points = africa_energy.fields(gis, cross)
    refinery_history = africa_energy.refinery_history(gis, cross)
    for f in africa_energy.supplement(all_records(cache, cross, audit), points):
        fid, iso = f["id"], f["country_iso3"]
        if fid in mena_sea.FIELDS:
            mena_sea.supplement(f, regional_rows)
        site_fixes.apply(f)
        if f["facility_type"] == "oil_refinery" and iso in REFINERY_DETAIL:
            africa_energy.refinery_owners(f, cache, refinery_history)
        if fid in seen:
            raise ValueError(fid)
        seen.add(fid)
        loc = f["location"]
        check, detail = world.check(iso, loc, BORDER_KM)
        check = site_fixes.country_ok(f, check)
        f["geo_check"] = check
        audit["counts"][check or "no_point"] += 1
        if check is None:
            audit["missing_points"].append(fid)
        elif check == "mismatch":
            audit["mismatches"].append(dict(id=fid, country=iso, name=f["name"],
                                            lon=loc["lon"], lat=loc["lat"], **detail))
        elif check == "near_border":
            audit["near_border"].append(dict(id=fid, **detail))
        if check == "near_border" or detail.get("reason") == "outside_tolerance":
            distances.append(detail["own_km"])
        if f["shared_with"]:
            audit["shared"].append(dict(id=fid, country=iso, shared_with=f["shared_with"]))
        shards[iso].append(f)
    audit["within_km"] = {str(k): sum(d <= k for d in distances) for k in (5, 10, 15, 20, 25, 30)}
    audit["outside_nonoffshore"] = len(distances)
    audit["no_map_feature"] = {iso: len(shards[iso]) for iso in sorted(shards.keys() - display.countries)}
    audit["no_boundary_feature"] = sorted(shards.keys() - world.countries)
    audit["special_areas"] = {iso: [f["id"] for f in shards.get(iso, [])]
                              for iso in ("ESH", "PSE", "TWN", "XKX")}
    records = {r["id"]: r for items in shards.values() for r in items}
    audit["boundary_regions"] = {i: world.regions[i] for i in sorted(world.countries)}
    audit["swap_checks"] = swap_checks(audit["invalid_coordinates"], records, world)
    queue, related = review(records, audit)
    for fid, item in records.items():
        item["related_iso3"] = related[fid]
    oceania.refinery_owners(cache, shards)
    north_america.refineries(cache, shards)
    mena_sea.refineries(cache, shards, mena_sea.history(gis, regional_rows))
    add_furnaces(cache, shards, cross, rows)
    for region, scope in REGIONS.items():
        audit[region]["countries"] = coverage(shards, scope)
    references = refinery_references(cache, cross)
    reports = attach_history(cache, cross, shards, audit)
    summary = summaries(cache, cross, shards, audit)
    audit["regional_metals"] = regional_metals(shards, references)
    index = country_index(shards, display.countries, set(audit["icmm"]["mine_country_rows"]), references)
    manifest = dict(version=1, sources=BUILD_SOURCES, modules={
        key: dict(facility_type=kind, commodities=products) for key, (kind, products) in MODULES.items()},
        deferred_metals=METALS, africa_supply=africa_supply.OUTPUT,
        country_summary=dict(regions=list(SUMMARY_REGIONS), products=list(NATIONAL_PRODUCTS),
                             extra_products=EXTRA_PRODUCTS, additional_countries=["SAU"]),
        review_required=bool(queue["pending"]),
        regional_detail={k: list(v) for k, v in REGIONS.items()}, expansion_order=QUEUE,
        regional_types=REGIONAL_TYPES,
        rare_earth_refinery_references=references, production_reports=reports,
        metal_regions=list(SUMMARY_REGIONS),
        usgs_sites=dict(source_key="myb_sites", location_source_key="indopac",
                        location_source_keys=["indopac", "africa_gis", *("wd_" + k for k in WD_POINTS)],
                        facility_types=["metal_mine", "processing_plant", "smelter"]),
        copyright="© Global Energy Monitor, ICMM, Commonwealth of Australia (Geoscience Australia), IEA, Jasansky et al.",
        license_url="https://creativecommons.org/licenses/by/4.0/",
        changes="Selected facility data, normalized status and ownership, assigned ISO3, rounded and checked coordinates. USGS CC0 national series and facility references are linked separately.")
    manifest["port_cargo"] = PORT_CARGO
    manifest["facility_details"] = SPLIT
    manifest["modules"]["africa_gis"] = dict(facility_type="oil_gas_field", commodities=["oil", "gas"])
    manifest["modules"]["ct"] = dict(facility_type="oil_refinery", commodities=["oil"])
    for kind, (key, products) in TYPES.items():
        manifest["modules"][kind] = dict(facility_type=kind, commodities=list(products), source_key=key)
    output = {QUEUE_PATH: queue, "manifest.json": manifest, "index.json": index, "country_summary.json": summary,
              "country_crosswalk.json": cross, "audit/geo_check_report.json": audit}
    output[africa_supply.OUTPUT] = africa_supply.generate(cache, cross, summary, shards, owners)
    manifest["africa_supply_sha256"] = hashlib.sha256(
        encode(africa_supply.OUTPUT, output[africa_supply.OUTPUT])).hexdigest()
    manifest["mena_sea_supply"] = mena_sea.OUTPUT
    output[mena_sea.OUTPUT] = mena_sea.supply(regional_rows, world, display, audit.pop("field_outlines"), cross)
    manifest["mena_sea_supply_sha256"] = hashlib.sha256(
        encode(mena_sea.OUTPUT, output[mena_sea.OUTPUT])).hexdigest()
    manifest["prospects"] = prospects.OUTPUT
    output[prospects.OUTPUT] = prospects.build(cache, shards, world, BORDER_KM)
    manifest["prospects_sha256"] = hashlib.sha256(
        encode(prospects.OUTPUT, output[prospects.OUTPUT])).hexdigest()
    manifest["oceania_supply"] = oceania.OUTPUT
    output[oceania.OUTPUT] = oceania.build(cache, shards)
    manifest["oceania_supply_sha256"] = hashlib.sha256(
        encode(oceania.OUTPUT, output[oceania.OUTPUT])).hexdigest()
    manifest["latin_primary"] = latin_primary.OUTPUT
    output[latin_primary.OUTPUT] = latin_primary.build(cache, world, display, shards)
    manifest["latin_primary_sha256"] = hashlib.sha256(
        encode(latin_primary.OUTPUT, output[latin_primary.OUTPUT])).hexdigest()
    manifest["latin_america_supply"] = latin_locations.OUTPUT
    output[latin_locations.OUTPUT] = latin_locations.build(cache, shards, world, display, cross, queue)
    manifest["latin_america_supply_sha256"] = hashlib.sha256(
        encode(latin_locations.OUTPUT, output[latin_locations.OUTPUT])).hexdigest()
    manifest["russia_supply"] = russia_supply.OUTPUT
    output[russia_supply.OUTPUT] = russia_supply.generate(
        cache, shards["RUS"], summary["RUS"], owners, world, display, cross)
    manifest["russia_supply_sha256"] = hashlib.sha256(
        encode(russia_supply.OUTPUT, output[russia_supply.OUTPUT])).hexdigest()
    manifest["northeast_asia_supply"] = northeast_asia_supply.OUTPUT
    output[northeast_asia_supply.OUTPUT] = northeast_asia_supply.build(cache, world, display, cross)
    manifest["northeast_asia_supply_sha256"] = hashlib.sha256(
        encode(northeast_asia_supply.OUTPUT, output[northeast_asia_supply.OUTPUT])).hexdigest()
    for iso, facilities in sorted(shards.items()):
        output[f"countries/{iso}.json"] = sorted(facilities, key=lambda r: r["id"])
    return output


def encode(name, obj):
    readable = name in ("country_crosswalk.json", "manifest.json")
    return (json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2 if readable else None,
                       separators=None if readable else (",", ":")) + "\n").encode()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cache", type=Path, default=CACHE)
    p.add_argument("--output", type=Path, default=DATA)
    p.add_argument("--draft", action="store_true", help="write review artifacts with pending location reviews")
    args = p.parse_args()
    cross = json.loads((DATA / "country_crosswalk.json").read_text())
    files = generate(args.cache, cross)
    audit = files["audit/geo_check_report.json"]
    print(audit["counts"])
    if files["manifest.json"]["review_required"] and not args.draft:
        raise SystemExit("Pending location reviews. Use --draft for human review.")
    for name, content in split(files).items():
        path = args.output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encode(name, content))


if __name__ == "__main__":
    main()
