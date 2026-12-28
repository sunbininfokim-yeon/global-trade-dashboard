"""Add GEM detail to the published facilities with the six GEM workbooks only.

build.py needs the workbooks and every public file in one cache. This stage needs only the workbooks. It
re-reads every GEM facility and stops if a published name, place, status, owner or value differs from the
workbook, so it can add detail, annual coal output, projects and furnaces but cannot move or change a
published record. The full build must later confirm the same bytes.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path

import build
from build import encode
from fetch_gem import CACHE, DATA, workbook
from production import regional_metals
from regional import (HISTORIES, HISTORY_BASIS, HISTORY_REGION, LATER_DETAIL, REGIONS, REGIONAL_TYPES, SEA, SUMMARY_REGIONS,
                      add_furnaces, coverage)
from review_queue import QUEUE_PATH, review
from shards import SPLIT, load_shards, split

READERS = (("goget", build.oil_gas), ("gcmt", build.coal), ("giomt", build.ore), ("gist", build.steel))
TARGETS = {iso for name in LATER_DETAIL for iso in REGIONS[name]}
# Points filled from USGS Africa GIS and the Vietnam layers after the workbook was read.
LOCATED = "location_source_key"


def read(path):
    return json.loads(path.read_bytes())


def is_target(site):
    return site["country_iso3"] in TARGETS or (site["country_iso3"] in SEA and site["facility_type"] == "steel_plant")


def gem_records(cache, cross):
    audit = dict(invalid_coordinates=[], coal_phases={}, incomplete_metrics=Counter())
    for name in REGIONS:
        audit[name] = dict(self_references=[])
        if name == "mena":
            audit[name]["date_review"] = []
        if name in HISTORIES:
            audit[name].update(cross_border_links=[], excluded_history=[], different_output_and_rate=[])
    shards = defaultdict(list)
    for key, reader in READERS:
        book = workbook(key, cache)
        try:
            for site in reader(book, audit, cross):
                shards[site["country_iso3"]].append(site)
        finally:
            book.close()
    add_furnaces(cache, shards, cross, build.rows)
    return shards, audit


def check_published(site, old):
    """Everything already on the map must be what the pinned workbook says."""
    moved = LOCATED in old.get("detail", {})
    for key, value in site.items():
        if key == "detail" or key == "location" and moved:
            continue
        was = old.get(key)
        if key == "metrics":
            value = [m for m in value if m["basis"] != HISTORY_BASIS]
            was = [m for m in was if m["basis"] != HISTORY_BASIS and "source_key" not in m]
        if was != value:
            raise ValueError(("Published GEM record differs from the workbook", site["id"], key))
    if not is_target(site):
        extra = old.get("detail", {}).keys() - site.get("detail", {}).keys()
        if any(old["detail"][k] != v for k, v in site.get("detail", {}).items()) or ("detail" in old and "detail" not in site):
            raise ValueError(("Another region changed", site["id"], extra))


def merge(site, old):
    result = deepcopy(old)
    result["metrics"] = site["metrics"] + [m for m in old["metrics"] if "source_key" in m]
    result["detail"] = {**old.get("detail", {}), **site["detail"]}
    # The full build writes the detail before the location check. Keep its key order for byte comparison.
    for key in ("geo_check", "related_iso3"):
        result[key] = result.pop(key)
    return result


def stage(root, cache):
    cross, manifest = read(root / "country_crosswalk.json"), read(root / "manifest.json")
    audit = read(root / "audit/geo_check_report.json")
    shards = load_shards(root)
    fresh, found = gem_records(cache, cross)
    files, counts = {}, defaultdict(Counter)
    gem = {f["id"]: f for rows in fresh.values() for f in rows}
    published = {f["id"] for rows in shards.values() for f in rows if f["id"].startswith("gem-")}
    if gem.keys() != published:
        raise ValueError(("GEM facilities added or removed", sorted(gem.keys() ^ published)[:5]))
    for iso, rows in shards.items():
        for n, old in enumerate(rows):
            site = gem.get(old["id"])
            if site is None:
                continue
            check_published(site, old)
            if is_target(site):
                rows[n] = merge(site, old)
                tally = counts[next(k for k, v in REGIONS.items() if iso in v)]
                tally[site["facility_type"]] += 1
                tally["coal_mines_with_annual_output"] += any(m["basis"] == HISTORY_BASIS for m in site["metrics"])
                tally["annual_values"] += sum(m["basis"] == HISTORY_BASIS for m in site["metrics"])
                tally["fields_with_project"] += bool(site["detail"].get("projects"))
                tally["furnaces"] += len(site["detail"].get("units", []))
        files[f"countries/{iso}.json"] = rows
    ordered = {}
    for key, value in audit.items():
        if key not in REGIONS:
            ordered[key] = value
        elif key == "mena":
            ordered[key] = value
            for name in REGIONS:
                if name == "mena":
                    continue
                # The published findings of finished regions must be reproduced exactly.
                if name not in LATER_DETAIL and any(audit[name].get(k) != v for k, v in found[name].items()):
                    raise ValueError(("Another region's findings changed", name))
                ordered[name] = {**(audit.get(name, {}) if name not in LATER_DETAIL else {}), **found[name]}
    for name, scope in REGIONS.items():
        ordered[name]["countries"] = coverage(shards, scope)
    ordered["regional_metals"] = regional_metals(defaultdict(list, shards), manifest["rare_earth_refinery_references"])
    manifest.update(regional_detail={k: list(v) for k, v in REGIONS.items()}, regional_types=REGIONAL_TYPES,
                    metal_regions=list(SUMMARY_REGIONS), facility_details=SPLIT)
    manifest["country_summary"]["regions"] = list(SUMMARY_REGIONS)
    # A new region renames its review items. Nothing else in the review state may move.
    queue, _ = review({f["id"]: f for rows in shards.values() for f in rows}, ordered)
    bare = lambda q: {k: [{**r, "region": None} for r in q[k]] for k in ("pending", "decided")}
    if bare(queue) != bare(read(root / QUEUE_PATH)):
        raise ValueError("Review items changed")
    files.update({"manifest.json": manifest, "audit/geo_check_report.json": ordered, QUEUE_PATH: queue})
    return files, counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    files, counts = stage(DATA, args.cache)
    changed = 0
    for name, obj in split(files).items():
        raw, dest = encode(name, obj), DATA / name
        if dest.exists() and dest.read_bytes() == raw:
            continue
        changed += 1
        if args.write_draft:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
    for name, tally in counts.items():
        print(name, dict(tally))
    print(changed, "draft files changed" if args.write_draft else "differences (dry run)")


if __name__ == "__main__":
    main()
