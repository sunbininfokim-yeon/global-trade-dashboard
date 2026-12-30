"""Check the public bundle offline. Optionally compare with a fresh raw rebuild."""
import argparse
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

from metals import TYPES, GA_IDS, PRODUCTS, EXTRA_PRODUCTS
import africa_supply
import northeast_asia_supply
import russia_supply
import latin_locations
import latin_primary
import oceania
import north_america
import prospects
import mena_sea
from usgs import map_entry, LINKS as USGS_LINKS, MARKED, MARKS, NATIONAL_PRODUCTS, NOT_PUBLISHED, SCOPE
import africa_energy as ae
from usgs_geo import POINTS, GIS_LINKS, WD_POINTS
from review_queue import QUEUE_PATH, review
from production import GEM_HISTORY, INDONESIAN_COAL, LINKS, UNVERIFIED, gem_country, regional_metals, history_target
from russia import SAYANOGORSK_UNITS
from shards import FOLDER, LIST_LIMIT, PART_LIMIT, SPLIT, load, split
from regional import (DETAILS, REGIONAL_TYPES, FURNACES, HISTORY_BASIS, JOINT_LINKS,
                      QUEUE, REGIONS, SUMMARY_REGIONS, HISTORIES, HISTORY_REGION, coverage, in_scope)
from build import PORT_CARGO, owners, BUILD_SOURCES, DATA, METALS, MODULES, SOURCES, REFINERY_DETAIL, country_index, encode, generate, source

CHECKS = {"ok", "near_border", "offshore_ok", "mismatch"}
STATUSES = {"operating", "development", "discovered", "shut_in", "closed", "unknown"}


def require(ok, context):
    if not ok:
        raise ValueError(context)


def string(value):
    return isinstance(value, str) and bool(value.strip())


def number(value):
    return type(value) in (float, int) and math.isfinite(value)


def validate_record(f, iso):
    fid = f["id"]
    key = fid.partition(":")[0].removeprefix("gem-")
    kind = f["facility_type"]
    if fid in ae.FILL or key == "africa_gis":
        gid = f["detail"]["location_source_id"]
        require(gid in ae.FIELDS and gid.startswith(iso) and f["detail"]["location_source_key"] == "africa_gis"
                and f["detail"]["location_name"] == ae.FIELDS[gid] and f["geo_check"] in CHECKS, fid)
        if fid in ae.FILL:
            require((gid, f["name"]) == ae.FILL[fid], fid)
    if key == "africa_gis":
        products = ["oil", "gas"]
        require(gid in ae.NEW and fid == "africa_gis:" + gid and f["name"] == ae.FIELDS[gid]
                and kind == "oil_gas_field" and not f["metrics"] and f["status"] == "unknown"
                and f["operator"] is None and f["owners"] is None, fid)
    elif key == "ct":
        products = ["oil"]
        require(iso in SCOPE and re.fullmatch("ct:[0-9]+", fid) and kind == "oil_refinery"
                and len(f["metrics"]) == 1 and f["status"] == "unknown"
                and (iso in mena_sea.SCOPE or f["operator"] is None), fid)
        if iso in REFINERY_DETAIL:
            detail = f["detail"]
            key_owner = detail["owner_source_key"]
            require(key_owner == "ct_owner_" + fid[3:] and SOURCES[key_owner]["license"] == "CC BY 4.0"
                    and all(o["share_pct"] is None and string(o["source_id"]) for o in f["owners"] or []), fid)
            if iso in REGIONS["latin_america"]:
                require(f["owners"] and detail["owner_as_of"] is None and
                        len({o["source_id"] for o in f["owners"]}) == len(f["owners"]), fid)
            if fid in ae.REFINERIES:
                hist = detail["historical_refinery"]
                require((hist["id"], f["name"], hist["name"]) == ae.REFINERIES[fid]
                        and hist["source_key"] == "africa_gis" and hist["year"] in (2017, 2018), fid)
        elif iso in REGIONS["oceania"]:
            require(f["detail"]["owner_source_key"] == oceania.OWNER_KEY and
                    SOURCES[oceania.OWNER_KEY]["license"] == "CC BY 4.0", fid)
        elif iso in REGIONS["north_america"]:
            require(north_america.validate_refinery(f), fid)
        elif iso in mena_sea.SCOPE:
            detail = f["detail"]
            reports = detail["operator_records"]
            expected = reports[0]["name"] if len(reports) == 1 and fid not in mena_sea.OP_REVIEW else None
            require(f["operator"] == expected and detail["operator_review"] == (fid in mena_sea.OP_REVIEW)
                    and detail["owner_source_key"] == mena_sea.OWNER_KEY and detail["owner_as_of"] is None
                    and bool(f["owners"]) == (fid not in mena_sea.ABSENT)
                    and all(o["share_pct"] is None for o in f["owners"] or [])
                    and all(r["source_id"] and r["rows"] for r in reports + (f["owners"] or [])), fid)
            if fid in mena_sea.REFS:
                hist = detail["historical_refinery"]
                require([hist["id"], hist["name"], f["name"]] == mena_sea.REFS[fid], fid)
        else:
            require(f["owners"] is None, fid)
        m = f["metrics"][0]
        require((m["kind"], m["year"], m["unit"]) == ("capacity", 2025, "BBL per day")
                and m["value"] >= 0, fid)
    elif key == "usgs":
        uid = fid[5:]
        detail = f["detail"]
        location_key = "africa_gis" if uid in GIS_LINKS else "indopac"
        if uid in WD_POINTS:
            location_key = "wd_" + uid
            require(f["location"]["accuracy"] == "approximate", fid)
        require(uid in POINTS and uid.startswith(iso) and kind in ("metal_mine", "processing_plant", "smelter")
                and f["name"] == POINTS[uid][3] and f["status"] == "unknown" and f["geo_check"] is not None
                and detail["usgs_refs"] == [uid] and detail["location_source_key"] == location_key
                and detail["location_source_id"] == POINTS[uid][0] and string(f["operator"])
                and SOURCES[location_key]["license"] == ("CC0-1.0" if uid in WD_POINTS else "USGS public domain"), fid)
        key, products = "myb_sites", PRODUCTS + EXTRA_PRODUCTS.get(iso, ())
    elif kind in TYPES:
        expected, products = TYPES[kind]
        names = {r["operator"] for r in f["detail"].get("operator_history", [])}
        expected_operator = next(iter(names)) + " (USGS 2024)" if len(names) == 1 else None
        require(key == expected and f["operator"] == expected_operator and
                f["geo_check"] is not None and not f["shared_with"], fid)
        detail = f["detail"]
        if key == "icmm":
            role = {"metal_mine": "Mine", "processing_plant": "Plant", "smelter": "Smelter"}[kind]
            require(re.fullmatch(r"icmm:ICMM[0-9]+", fid) and role in detail["asset_type"].split("; ")
                    and detail["confidence"] in ("High", "Moderate", "Very Low")
                    and f["location"]["accuracy"] == "approximate" and f["status"] == "unknown"
                    and f["status_raw"] is None and f["owners"] is None, fid)
            if "rare_earths" in f["commodities"]:
                field = detail["rare_earth_role"]
                require(field in ("primary", "secondary", "other"), fid)
                require({"REE", "lanthanides"} & {v.strip() for v in detail[field].split(";")}, fid)
        else:
            require(iso == "AUS" and fid.startswith("ga:") and GA_IDS.get(fid[3:]) == f["name"]
                    and detail["asset_type"] == "refinery" and f["status"] == "development"
                    and f["status_raw"] in ("planned", "under construction"), fid)
    else:
        require(key in MODULES and re.fullmatch(r"gem-[a-z]+:[A-Z0-9]+", fid), fid)
        kind, products = MODULES[key]
    require(iso == f["country_iso3"] and string(f["name"]) and f["facility_type"] == kind, fid)
    require(isinstance(f["commodities"], list) and f["commodities"] and
            set(f["commodities"]) <= set(products) and len(set(f["commodities"])) == len(f["commodities"]), fid)
    license_name = {"myb_sites": "CC0-1.0", "africa_gis": "USGS public domain"}.get(key, "CC BY 4.0")
    require(f["source"] == source(key) and f["source"]["license"] == license_name, fid)
    require(isinstance(f["shared_with"], list) and iso not in f["shared_with"] and
            len(f["shared_with"]) == len(set(f["shared_with"])), fid)
    require(f["status"] in STATUSES, fid)
    for attr in ("operator", "status_raw"):
        require(f[attr] is None or string(f[attr]), fid)
    require(f["owners"] is None or isinstance(f["owners"], list), fid)
    for owner in f["owners"] or []:
        pct = owner["share_pct"]
        require(string(owner["name"]) and (pct is None or number(pct) and 0 <= pct <= 100), fid)
    loc = f["location"]
    require(loc["accuracy"] in ("unknown", "exact", "approximate") and
            loc["setting"] in ("unknown", "onshore", "offshore"), fid)
    if f["geo_check"] is None:
        require(loc["lon"] is None and loc["lat"] is None, fid)
    else:
        require(f["geo_check"] in CHECKS, fid)
        if f["geo_check"] == "offshore_ok":
            require(loc["setting"] == "offshore", fid)
        for axis, bound in [("lon", 180), ("lat", 90)]:
            val = loc[axis]
            require(number(val) and abs(val) <= bound and round(val, 5) == val, fid)
    require(isinstance(f["metrics"], list), fid)
    for m in f["metrics"]:
        if kind in TYPES and m.get("source_key") == "myb_reports":
            uid = m["facility_id"]
            require(uid in f["detail"]["usgs_refs"] and uid.startswith(iso)
                    and ((uid in POINTS and fid == "usgs:" + uid) or
                         (uid in USGS_LINKS and fid == "icmm:ICMM" + USGS_LINKS[uid][1]))
                    and m["commodity"] in f["commodities"]
                    and m["scope"] in ("mine", "operator", "refinery", "project") and m["kind"] == "production", fid)
        elif kind in TYPES or m.get("source_key") == "jasansky" or m.get("facility_id") in GEM_HISTORY:
            uid = m.get("facility_id")
            expected_iso = gem_country(uid) if uid in GEM_HISTORY else LINKS.get(uid, (None, None, None))[1]
            require((fid, iso) == (history_target(uid, m.get("row", "").partition(":")[0]), expected_iso)
                    and m.get("source_key") == "jasansky" and m.get("commodity") in f["commodities"]
                    and m["kind"] == "production" and m["unit"] == "t" and 2000 <= m["year"] <= 2021
                    and m["reporting_period"] in (None, "July-June", "April-March")
                    and re.fullmatch(r"(minerals|commodities|processing|coal):[0-9]+", m["row"])
                    and re.fullmatch(r"det_[0-9]+", m["report_id"]), (fid, m))
            if uid in GEM_HISTORY:
                require(f["name"] == GEM_HISTORY[uid][2], fid)
                if kind == "coal_mine":
                    separate = uid in INDONESIAN_COAL and "paired_row" not in m and re.match(
                        r"(Coal mined|Clean coal) / (?!Clean coal)", m["basis"])
                    require(separate or m["row"].startswith("coal:") and re.fullmatch(r"coal:[0-9]+", m.get("paired_row", ""))
                            and m["row"] != m["paired_row"] and m["basis"].startswith("Coal mined / Clean coal"), fid)
                elif kind == "steel_plant":
                    require(m["basis"] in ("Mass of output materials / Crude steel", "Mass of output materials / Raw steel"), fid)
                else:
                    require(kind == "ore_mine" and m["basis"] in {"Concentrate / Iron ore concentrate",
                            "Ore mined / Ferrous ore", "Mass of output materials / Iron ore pellets"}, fid)
            if uid in SAYANOGORSK_UNITS:
                require(m.get("reporting_unit") == LINKS[uid][2], fid)
        require(m["kind"] in ("production", "reserves", "capacity") and number(m["value"])
                and string(m["basis"]) and string(m["unit"]) and type(m["year"]) == int
                and 1800 <= m["year"] <= int(f["source"]["release"][:4]), (fid, m))


def load_bundle(folder):
    return load(folder)


def validate_regional(shards, manifest, audit):
    require(manifest["regional_detail"] == {k: list(v) for k, v in REGIONS.items()} and
            manifest["regional_types"] == REGIONAL_TYPES and
            manifest["expansion_order"] == QUEUE, "regional scope")
    unit_ids = set()
    history = set()
    joint = set()
    for iso, items in shards.items():
        for f in items:
            fid = f["id"]
            if f["facility_type"] in TYPES or fid.startswith(("africa_gis:", "ct:")):
                continue
            expected = in_scope(iso, f["facility_type"])
            require(("detail" in f) == expected, fid)
            if not expected:
                continue
            key = fid.partition(":")[0].removeprefix("gem-")
            detail = f["detail"]
            require(DETAILS[key].keys() <= detail.keys(), fid)
            if iso in HISTORY_REGION and key == "gcmt":
                require({"district", "locality"} <= detail.keys(), fid)
            for metric in f["metrics"]:
                if metric["basis"] == HISTORY_BASIS:
                    pair = (fid.split(":")[1], metric["year"])
                    require(iso in HISTORY_REGION and key == "gcmt" and metric["kind"] == "production"
                            and metric["unit"] == "Mt" and pair not in history, fid)
                    history.add(pair)
            for project in detail.get("projects", []):
                require(key == "goget" and re.fullmatch(r"L\d+", project["id"]) and
                        string(project["name"]) and fid != "gem-goget:" + project["id"], fid)
                if iso in HISTORY_REGION and project["country_iso3"] != iso:
                    pair = (project["id"], fid.split(":")[1])
                    require(pair in JOINT_LINKS and JOINT_LINKS[pair][:2] == (project["country_iso3"], iso)
                            and project["name"].endswith(JOINT_LINKS[pair][2]), fid)
                    joint.add(pair)
            for unit in detail.get("units", []):
                uid = unit["id"]
                file_key = unit["source_key"]
                require(key == "gist" and re.fullmatch(r"U\d+", uid) and uid not in unit_ids, fid)
                require(unit["type"] in FURNACES[file_key].values() and
                        SOURCES[file_key]["license"] == "CC BY 4.0" and
                        SOURCES[file_key]["release"] == f["source"]["release"], uid)
                unit_ids.add(uid)
    for region, scope in REGIONS.items():
        require(coverage(shards, scope) == audit[region]["countries"], region)
    require(joint == JOINT_LINKS.keys() == {(r["project_id"], r["field_id"]) for region in HISTORIES
                      for r in audit[region]["cross_border_links"]},
            "joint project mismatch")
    require(not history.intersection((r["id"], r["year"]) for region in HISTORIES
                                     for r in audit[region]["excluded_history"]),
            "estimated output leaked into production history")
    print("Regional GEM", len(history), "reported annual observations,", len(unit_ids), "furnaces")


def validate_summary(data, records, audit):
    require(data.keys() == SCOPE, "summary countries")
    for key in ("myb_sites", "myb_reports", "myb_production", "mcs"):
        require(SOURCES[key]["license"] == "CC0-1.0", key)
    operators = {}
    equity = {}
    rows, sites, links, seen_metrics = set(), set(), set(), set()
    counts = Counter()
    for iso, products in data.items():
        require(products.keys() == set(NATIONAL_PRODUCTS + EXTRA_PRODUCTS.get(iso, ())), iso)
        for product, entry in products.items():
            fields = ("production", "reserves", "source_estimates", "facility_refs")
            expected = "ok" if any(entry[k] for k in fields) else "none_in_source"
            require(entry["production_status"] == ("ok" if entry["production"] else "none_in_source"),
                    (iso, product, "production"))
            require(entry["status"] == expected, (iso, product))
            for field in ("production", "reserves", "source_estimates"):
                for m in entry[field]:
                    ident = (m["source"], m["row"])
                    require(ident not in rows and m["source"] in ("myb_production", "mcs") and
                            m["row"].isdigit() and number(m["value"]) and m["value"] >= 0
                            and string(m["basis"]) and string(m["unit"]) and
                            m["year"] in (range(2020, 2025) if m["source"] == "myb_production" else range(2021, 2026) if iso == "USA" else (2024, 2025))
                            and m["estimated"] is (field == "source_estimates")
                            and (m["kind"] == field or field == "source_estimates"), ident)
                    rows.add(ident)
                    counts[field] += 1
            marks = entry.get("not_published", [])
            require(("not_published" in entry) == (iso in REGIONS["north_america"] + MARKED), (iso, product, "not published"))
            for m in marks:
                ident = (m["source"], m["row"])
                allowed = MARKS if iso in MARKED else NOT_PUBLISHED
                require(ident not in rows and allowed.get(m["raw"]) == m["meaning"]
                        and m.get("kind", "production") in ("production", "reserves")
                        and "value" not in m and string(m["basis"]) and string(m["unit"]), ident)
                rows.add(ident)
            for ref in entry["facility_refs"]:
                uid, target = ref["id"], ref["linked_id"]
                ident = (ref["source"], ref["row"])
                require(ident not in rows and ref["source"] == "myb_sites" and uid.startswith(iso)
                        and string(ref["name"]) and "location" not in ref, ident)
                rows.add(ident)
                sites.add(uid)
                counts["facility_rows"] += 1
                if uid in USGS_LINKS:
                    label, code, name = USGS_LINKS[uid]
                    require(target == "icmm:ICMM" + code and records[target]["country_iso3"] == iso
                            and records[target]["name"] == name and ref["name"] == label and
                            uid in records[target]["detail"]["usgs_refs"], uid)
                    operators[(target, uid, ref["row"])] = (ref["operator"] or "").strip()
                    links.add(uid)
                elif uid in POINTS and map_entry(uid, ref["row"]):
                    require(target == "usgs:" + uid and records[target]["name"] == ref["name"]
                            and product in records[target]["commodities"], uid)
                else:
                    require(target is None, uid)
                if "equity" in ref:
                    stake = ref["equity"]
                    require(stake["year"] == 2024 and stake["source_key"] == "myb_sites" and
                            stake["facility_id"] == uid and stake["row"] == ref["row"] and stake["owners"], uid)
                    for owner in stake["owners"]:
                        pct = owner["share_pct"]
                        require(string(owner["name"]) and (pct is None or number(pct) and 0 <= pct <= 100), uid)
                    if target:
                        equity[target, ref["row"]] = stake
                for m in ref.get("production", []):
                    require(number(m["value"]) and m["value"] >= 0 and string(m["basis"]) and
                            string(m["unit"]) and m["source"] == "myb_reports" and
                            m["year"] in (2023, 2024) and m["scope"] in ("operator", "mine", "refinery", "project")
                            and type(m["line"]) is int, uid)
                    counts["site_observations"] += 1
                    if target and product in records[target]["commodities"]:
                        expected_metric = dict(kind="production", commodity=product, facility_id=uid,
                                               source_key="myb_reports", row="line:" + str(m["line"]),
                                               **{k: m[k] for k in ("scope", "year", "value", "basis", "unit")})
                        require(expected_metric in records[target]["metrics"], uid)
                        seen_metrics.add((target, uid, product, m["year"]))
    for fid, facility in records.items():
        detail = facility.get("detail", {})
        for r in detail.get("operator_history", []):
            require(r["year"] == 2024 and r["source_key"] == "myb_sites" and string(r["operator"])
                    and operators.get((fid, r["facility_id"], r["row"])) == r["operator"], fid)
        for stake in detail.get("equity_history", []):
            require(equity.pop((fid, stake["row"]), None) == stake, fid)
        for r in detail.get("owner_history", []):
            require(r["source_key"] == "jasansky" and r["row"].startswith("ownership:")
                    and history_target(r["facility_id"]) == fid and 2000 <= r["year"] <= 2020
                    and string(r["owners_raw"]) and string(r["title"])
                    and r["urls"].startswith(("http://", "https://")), fid)
    require(not equity, "unlinked equity rows")
    require(set(POINTS) <= sites and {k[5:] for k in records if k.startswith("usgs:")} == POINTS.keys(),
            "USGS coordinate coverage")
    counts.update(facility_ids=len(sites), linked_ids=len(links), new_points=len(POINTS))
    require(links == USGS_LINKS.keys() and all(audit[k] == v for k, v in counts.items()), "USGS audit")
    require(len(seen_metrics) == sum(m.get("source_key") == "myb_reports"
            for f in records.values() for m in f["metrics"]), "unlinked USGS observations")
    print("USGS", dict(counts))


def validate(bundle):
    index = bundle["index.json"]
    cross = bundle["country_crosswalk.json"]
    audit = bundle["audit/geo_check_report.json"]
    manifest = bundle["manifest.json"]
    require(manifest["port_cargo"] == PORT_CARGO, "port cargo")
    require(manifest["facility_details"] == SPLIT, "facility detail parts")
    require(manifest["sources"] == BUILD_SOURCES and manifest["deferred_metals"] == METALS, "manifest")
    require(all(string(c) and re.fullmatch("[A-Z]{3}", i) and i in index for c, i in cross.items()),
            "invalid crosswalk")
    require(all(re.fullmatch("[A-Z]{3}", iso) and iso != "ATA" for iso in index), "invalid ISO3")
    shards = {Path(k).stem: v for k, v in bundle.items() if k.startswith("countries/")}
    require(set(shards) == set(cross.values()) - {"FLK", "EST", "SOM", "LBN", "TGO"}, "crosswalk and shard countries differ")
    records = {}
    for iso, items in shards.items():
        require(isinstance(items, list) and items, iso)
        for f in items:
            validate_record(f, iso)
            require(set(f["shared_with"]) <= index.keys(), f["id"])
            require(f["id"] not in records, f["id"])
            records[f["id"]] = f
    require(ae.FILL.keys() <= records.keys() and all("africa_gis:" + i in records for i in ae.NEW), "Africa fields")
    validate_regional(shards, manifest, audit)
    refs = manifest["rare_earth_refinery_references"]
    require(set(refs) == {"EST", "FRA", "MYS", "USA", "VNM"} and all(
        ref["source_key"] == "iea" and ref["page"] == 30 and string(ref["owner"])
        and ref.keys() == {"source_key", "page", "owner", "name"} for ref in refs.values()), "IEA references")
    require(manifest["metal_regions"] == list(SUMMARY_REGIONS) and
            audit["regional_metals"] == regional_metals(shards, refs), "regional metal coverage")
    reports = manifest["production_reports"]
    validate_summary(bundle["country_summary.json"], records, audit["usgs"])
    require(manifest["africa_supply"] == africa_supply.OUTPUT, "Africa supply")
    require(manifest["africa_supply_sha256"] == hashlib.sha256(
        encode(africa_supply.OUTPUT, bundle[africa_supply.OUTPUT])).hexdigest(), "Africa supply checksum")
    africa_supply.validate(bundle[africa_supply.OUTPUT], bundle["country_summary.json"], shards, owners)
    supply = bundle[mena_sea.OUTPUT]
    require(manifest["mena_sea_supply"] == mena_sea.OUTPUT and manifest["mena_sea_supply_sha256"]
            == hashlib.sha256(encode(mena_sea.OUTPUT, supply)).hexdigest(), "MENA and Southeast Asia")
    mena_sea.validate(supply, shards, cross)
    candidates = bundle[prospects.OUTPUT]
    require(manifest["prospects"] == prospects.OUTPUT and manifest["prospects_sha256"]
            == hashlib.sha256(encode(prospects.OUTPUT, candidates)).hexdigest(), "prospect digest")
    prospects.validate(candidates, shards)
    pacific = bundle[oceania.OUTPUT]
    require(manifest["oceania_supply"] == oceania.OUTPUT and manifest["oceania_supply_sha256"]
            == hashlib.sha256(encode(oceania.OUTPUT, pacific)).hexdigest(), "Oceania supply")
    oceania.validate(pacific, shards, cross)
    primary = bundle[latin_primary.OUTPUT]
    require(manifest["latin_primary"] == latin_primary.OUTPUT and manifest["latin_primary_sha256"]
            == hashlib.sha256(encode(latin_primary.OUTPUT, primary)).hexdigest(), "Latin primary data")
    latin_primary.validate(primary, shards)
    latin = bundle[latin_locations.OUTPUT]
    require(manifest["latin_america_supply"] == latin_locations.OUTPUT and manifest["latin_america_supply_sha256"]
            == hashlib.sha256(encode(latin_locations.OUTPUT, latin)).hexdigest(), "Latin America supply")
    latin_locations.validate(latin, shards, bundle[QUEUE_PATH], bundle["country_summary.json"])
    ru = bundle[russia_supply.OUTPUT]
    require(manifest["russia_supply"] == russia_supply.OUTPUT and manifest["russia_supply_sha256"]
            == hashlib.sha256(encode(russia_supply.OUTPUT, ru)).hexdigest(), "Russia supply")
    russia_supply.validate(ru, shards["RUS"], bundle["country_summary.json"]["RUS"], owners)
    east = bundle[northeast_asia_supply.OUTPUT]
    require(manifest["northeast_asia_supply"] == northeast_asia_supply.OUTPUT and manifest["northeast_asia_supply_sha256"]
            == hashlib.sha256(encode(northeast_asia_supply.OUTPUT, east)).hexdigest(), "Northeast Asia supply")
    northeast_asia_supply.validate(east)
    metrics = [m for f in records.values() for m in f["metrics"] if m.get("source_key") == "jasansky"]
    require(SOURCES["jasansky"]["license"] == "CC BY 4.0" and
            {m["report_id"] for m in metrics} == reports.keys() and
            {m["facility_id"] for m in metrics} == LINKS.keys() | GEM_HISTORY.keys(), "production evidence")
    for ref in reports.values():
        require(string(ref["title"]) and not UNVERIFIED.search(ref["title"]) and ref["urls"]
                and all(u.startswith(("https://", "http://")) and " " not in u for u in ref["urls"]),
                "invalid report")
    ids = [m[k] for m in metrics for k in ("row", "paired_row") if k in m]
    rows = set(ids)
    require(len(rows) == len(ids) and
            all(rows.isdisjoint(ids) for ids in audit["production_exclusions"].values()), "history rows")
    print("Mining and steel history", len(metrics), "observations,", len(LINKS) + len(GEM_HISTORY), "source IDs")
    for kind, (key, products) in TYPES.items():
        require(manifest["modules"][kind] == dict(facility_type=kind, source_key=key,
                                                 commodities=list(products)), kind)
    covered = set(audit["icmm"]["mine_country_rows"])
    require(covered <= set(cross.values()), "ICMM country coverage")
    require(index == country_index(shards, set(index), covered, refs), "index count or coverage status")
    counts = Counter(f["geo_check"] or "no_point" for f in records.values())
    require(counts == audit["counts"], "audit counts")
    require({r["id"] for r in audit["mismatches"]} ==
            {k for k, f in records.items() if f["geo_check"] == "mismatch"}, "mismatch list")
    require(len(audit["mismatches"]) == counts["mismatch"] and
            len(audit["missing_points"]) == counts["no_point"], "duplicate location rows")
    require(audit["boundary_source"] == "ne10m" and all(
        re.fullmatch("[A-Z]{3}", iso) and string(region)
        for iso, region in audit["boundary_regions"].items()), "boundary codes")
    for row in audit["mismatches"]:
        f = records[row["id"]]
        require(row["country"] == f["country_iso3"] and row["lon"] == f["location"]["lon"]
                and row["lat"] == f["location"]["lat"] and string(row["map_id"])
                and row["reason"] in {"offshore_other", "inside_other", "outside_tolerance", "missing_feature"},
                "mismatch evidence")
    require(all(v is None or type(v) is bool for v in audit["swap_checks"].values()), "swap evidence")
    queue, related = review(records, audit)
    require(bundle.get(QUEUE_PATH) == queue, "missing, duplicate or invalid review items")
    require(all(f.get("related_iso3") == related[fid] for fid, f in records.items()), "related countries")
    require(manifest["review_required"] is bool(queue["pending"]), "review status")
    print("Location reviews:", len(queue["pending"]), "pending,", len(queue["decided"]), "decided")
    require(set(audit["missing_points"]) ==
            {k for k, f in records.items() if f["geo_check"] is None}, "missing coordinates")
    print(len(index), "index countries,", len(shards), "shards,", len(records), "facilities")
    print(dict(counts))
    print(sum(len(f["metrics"]) for f in records.values()), "metrics, missing source: 0")
    print("SAU", Counter(f["facility_type"] for f in shards["SAU"]),
          Counter(f["operator"] for f in shards["SAU"] if f["operator"]).most_common(5))
    return counts


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=DATA)
    p.add_argument("--cache", type=Path, help="rebuild and compare every output byte")
    p.add_argument("--draft", action="store_true", help="report pending location reviews without release approval")
    args = p.parse_args()
    bundle = load_bundle(args.data)
    validate(bundle)
    sizes = sorted([(len((args.data / k).read_bytes()), k) for k in bundle if k.startswith("countries/")],
                   reverse=True)
    print("index.json", (args.data / "index.json").stat().st_size, "bytes")
    for size, name in sizes[:5]:
        print(name, size, "bytes")
    require(sizes[0][0] < LIST_LIMIT, "oversize shard, add the country to shards.SPLIT")
    parts = [p.stat().st_size for p in (args.data / FOLDER).rglob("*.json")]
    print(FOLDER, len(parts), "files, largest", max(parts), "bytes")
    require(max(parts) < PART_LIMIT, "oversize facility detail part")
    if args.cache:
        expected = generate(args.cache, bundle["country_crosswalk.json"])
        require(expected.keys() == {k for k in bundle if not k.startswith("updates/")} - {PORT_CARGO}, "stale or missing files")
        for name, obj in split(expected).items():
            require((args.data / name).read_bytes() == encode(name, obj), name)
        print("Verified against pinned workbooks and map. Missing crosswalk entries: 0")
    if args.data.resolve() == DATA.resolve():
        from extra_sources import rig_report, watch_sources
        from refresh_latin import validate_public
        from latin_draft import MONTHLY, check_monthly, read
        from refresh_oceania import validate_public as validate_oceania
        validate_public()
        validate_oceania()
        from refresh_mena_sea import validate_public as validate_mena_sea
        validate_mena_sea()
        from refresh_cis import validate_public as validate_cis
        validate_cis()
        from refresh_north_america import validate_public as validate_north_america
        validate_north_america()
        from refresh_northeast_asia import validate_public as validate_northeast_asia
        validate_northeast_asia()
        from refresh_south_asia import validate_public as validate_south_asia
        validate_south_asia()
        from refresh_europe import validate_public as validate_europe
        validate_europe()
        check_monthly(read(MONTHLY))
        watch_sources(DATA.parent)
        print(rig_report(DATA.parent / "rig_count_v1.json"))
    if bundle["manifest.json"]["review_required"] and not args.draft:
        raise SystemExit(f"{len(bundle[QUEUE_PATH]['pending'])} pending location reviews, release blocked")


if __name__ == "__main__":
    main()
