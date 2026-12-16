"""Check the public bundle offline. Optionally compare with a fresh raw rebuild."""
import argparse
import json
import math
import re
from collections import Counter
from pathlib import Path

from metals import TYPES, GA_IDS
from production import LINKS, UNVERIFIED, regional_metals
from regional import (DETAILS, EXTRACTION, FURNACES, HISTORY_BASIS, JOINT_LINKS,
                      QUEUE, REGIONS, SEA, coverage, in_scope)
from build import DATA, METALS, MODULES, SOURCES, country_index, encode, generate, source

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
    if kind in TYPES:
        expected, products = TYPES[kind]
        require(key == expected and f["operator"] is None and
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
    require(f["source"] == source(key) and f["source"]["license"] == "CC BY 4.0", fid)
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
        if kind in TYPES:
            target, expected_iso, _ = LINKS.get(m.get("facility_id"), (None, None, None))
            require(key == "icmm" and (fid, iso) == ("icmm:" + str(target), expected_iso)
                    and m.get("source_key") == "jasansky" and m.get("commodity") in f["commodities"]
                    and m["kind"] == "production" and m["unit"] == "t" and 2000 <= m["year"] <= 2021
                    and m["reporting_period"] in (None, "July-June", "April-March")
                    and re.fullmatch(r"(minerals|commodities|processing):[0-9]+", m["row"])
                    and re.fullmatch(r"det_[0-9]+", m["report_id"]), (fid, m))
        require(m["kind"] in ("production", "reserves", "capacity") and number(m["value"])
                and string(m["basis"]) and string(m["unit"]) and type(m["year"]) == int
                and 1800 <= m["year"] <= int(f["source"]["release"][:4]), (fid, m))


def load_bundle(folder):
    return {p.relative_to(folder).as_posix(): json.loads(p.read_bytes())
            for p in sorted(folder.rglob("*.json"))}


def validate_regional(shards, manifest, audit):
    require(manifest["regional_detail"] == {k: list(v) for k, v in REGIONS.items()} and
            manifest["regional_types"]["southeast_asia"] == list(EXTRACTION) and
            manifest["expansion_order"] == QUEUE, "regional scope")
    unit_ids = set()
    history = set()
    joint = set()
    sea = audit["southeast_asia"]
    for iso, items in shards.items():
        for f in items:
            fid = f["id"]
            if f["facility_type"] in TYPES:
                continue
            expected = in_scope(iso, f["facility_type"])
            require(("detail" in f) == expected, fid)
            if not expected:
                continue
            key = fid.partition(":")[0].removeprefix("gem-")
            detail = f["detail"]
            require(DETAILS[key].keys() <= detail.keys(), fid)
            if iso in SEA and key == "gcmt":
                require({"district", "locality"} <= detail.keys(), fid)
            for metric in f["metrics"]:
                if metric["basis"] == HISTORY_BASIS:
                    pair = (fid.split(":")[1], metric["year"])
                    require(iso in SEA and key == "gcmt" and metric["kind"] == "production"
                            and metric["unit"] == "Mt" and pair not in history, fid)
                    history.add(pair)
            for project in detail.get("projects", []):
                require(key == "goget" and re.fullmatch(r"L\d+", project["id"]) and
                        string(project["name"]) and fid != "gem-goget:" + project["id"], fid)
                if iso in SEA and project["country_iso3"] != iso:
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
    require(joint == {(r["project_id"], r["field_id"]) for r in sea["cross_border_links"]},
            "joint project mismatch")
    require(not history.intersection((r["id"], r["year"]) for r in sea["excluded_history"]),
            "estimated output leaked into production history")
    print("Southeast Asia", sum(c["facilities"] or 0 for c in sea["countries"].values()),
          "facilities,", len(history), "reported annual observations")
    print("MENA", sum(c["facilities"] or 0 for c in audit["mena"]["countries"].values()),
          "facilities,", len(unit_ids), "furnaces")


def validate(bundle):
    index = bundle["index.json"]
    cross = bundle["country_crosswalk.json"]
    audit = bundle["audit/geo_check_report.json"]
    manifest = bundle["manifest.json"]
    require(manifest["sources"] == SOURCES and manifest["deferred_metals"] == METALS, "manifest")
    require(bundle["country_summary.json"] == {}, "P3 deferred")
    require(all(string(c) and re.fullmatch("[A-Z]{3}", i) and i in index for c, i in cross.items()),
            "invalid crosswalk")
    require(all(re.fullmatch("[A-Z]{3}", iso) and iso != "ATA" for iso in index), "invalid ISO3")
    shards = {Path(k).stem: v for k, v in bundle.items() if k.startswith("countries/")}
    require(set(shards) == set(cross.values()) - {"FLK", "ISL", "EST"}, "crosswalk and shard countries differ")
    records = {}
    for iso, items in shards.items():
        require(isinstance(items, list) and items, iso)
        for f in items:
            validate_record(f, iso)
            require(set(f["shared_with"]) <= index.keys(), f["id"])
            require(f["id"] not in records, f["id"])
            records[f["id"]] = f
    validate_regional(shards, manifest, audit)
    refs = manifest["rare_earth_refinery_references"]
    require(set(refs) == {"EST", "FRA", "MYS", "USA", "VNM"} and all(
        ref["source_key"] == "iea" and ref["page"] == 30 and string(ref["owner"])
        and ref.keys() == {"source_key", "page", "owner", "name"} for ref in refs.values()), "IEA references")
    require(manifest["metal_regions"] == list(REGIONS) and
            audit["regional_metals"] == regional_metals(shards, refs), "regional metal coverage")
    reports = manifest["production_reports"]
    metrics = [m for f in records.values() if f["facility_type"] in TYPES for m in f["metrics"]]
    require(SOURCES["jasansky"]["license"] == "CC BY 4.0" and
            {m["report_id"] for m in metrics} == reports.keys() and
            {m["facility_id"] for m in metrics} == LINKS.keys(), "production evidence")
    for ref in reports.values():
        require(string(ref["title"]) and not UNVERIFIED.search(ref["title"]) and ref["urls"]
                and all(u.startswith(("https://", "http://")) and " " not in u for u in ref["urls"]),
                "invalid report")
    rows = {m["row"] for m in metrics}
    require(len(rows) == len(metrics) and
            all(rows.isdisjoint(ids) for ids in audit["production_exclusions"].values()), "history rows")
    print("Metal history", len(metrics), "observations,", len(LINKS), "facilities")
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
    require(manifest["review_required"] == bool(counts["mismatch"]), "review status")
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
    p.add_argument("--draft", action="store_true", help="report unresolved mismatches without release approval")
    args = p.parse_args()
    bundle = load_bundle(args.data)
    counts = validate(bundle)
    sizes = sorted([(len((args.data / k).read_bytes()), k) for k in bundle if k.startswith("countries/")],
                   reverse=True)
    print("index.json", (args.data / "index.json").stat().st_size, "bytes")
    for size, name in sizes[:5]:
        print(name, size, "bytes")
    require(sizes[0][0] < 5_000_000, "oversize shard")
    if args.cache:
        expected = generate(args.cache, bundle["country_crosswalk.json"])
        require(expected.keys() == bundle.keys(), "stale or missing files")
        for name, obj in expected.items():
            require((args.data / name).read_bytes() == encode(name, obj), name)
        print("Verified against pinned workbooks and map. Missing crosswalk entries: 0")
    if counts["mismatch"] and not args.draft:
        raise SystemExit(f"{counts['mismatch']} unresolved mismatches, release blocked")


if __name__ == "__main__":
    main()
