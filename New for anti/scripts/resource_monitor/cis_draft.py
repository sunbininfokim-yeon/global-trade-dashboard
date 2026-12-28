"""Rebuild the CIS, Ukraine, Mongolia, North America, Northeast Asia, South Asia and Europe additions without the GEM workbooks, and prove that no other country moves.

The full build needs six GEM workbooks. This stage keeps every committed GEM record and re-derives all
ICMM, USGS and Jasansky links worldwide from the pinned public files. It stops unless every country outside
the staged region reproduces the committed JSON. The full build must later confirm the same bytes.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import build
from build import BORDER_KM, REFINERY_DETAIL, country_index, encode, oil_refineries
import africa_energy
import north_america
import northeast_asia_supply
from fetch_gem import BUILD_SOURCES, CACHE, DATA, SOURCES
from geo import World, boundaries
from metals import EXTRA_PRODUCTS, TYPES, mine_sites
from production import attach_history, regional_metals
from regional import GEM_ONLY, GEM_PENDING, LATER_DETAIL, REGIONS, REGIONAL_TYPES, SUMMARY_REGIONS, coverage
from review_queue import QUEUE_PATH, review
from shards import SPLIT, load, split
from usgs import site_product, summaries, table
from usgs_geo import ASIA_POINTS, from_layer

STAGED_REGIONS = tuple(name for name in (*LATER_DETAIL, *GEM_PENDING) if name not in ("saudi_arabia", *GEM_ONLY))
STAGED = tuple(iso for name in STAGED_REGIONS for iso in REGIONS[name])
ORDER = ("gem-goget", "gem-gcmt", "gem-giomt", "gem-gist", "ct", "icmm", "ga", "usgs", "africa_gis")
LINKED = ("jasansky", "myb_reports")


def read(path):
    return json.loads(path.read_bytes())


def prefix(fid):
    return fid.partition(":")[0]


def strip(site):
    """Undo attach_history and summaries, the two steps that this stage repeats."""
    f = deepcopy(site)
    f["metrics"] = [m for m in f["metrics"] if m.get("source_key") not in LINKED]
    detail = f.get("detail", {})
    for key in ("owner_history", "operator_history", "equity_history"):
        detail.pop(key, None)
    if prefix(f["id"]) == "icmm":
        detail.pop("usgs_refs", None)
        f["operator"] = None
    return f


def pinned_refineries(cache, cross, live):
    """The 2026-12-19 list is no longer served. Accept a newer list only if every published plant is unchanged."""
    if live is None:
        return list(oil_refineries(cache, cross))
    pin = build.verify
    build.verify = lambda key, raw: None if key == "ct" else pin(key, raw)
    try:
        return list(oil_refineries(live, cross))
    finally:
        build.verify = pin


def check(world, site, audit):
    fid, iso, loc = site["id"], site["country_iso3"], site["location"]
    result, detail = world.check(iso, loc, BORDER_KM)
    site["geo_check"] = result
    if result is None:
        audit["missing_points"].append(fid)
    elif result == "mismatch":
        audit["mismatches"].append(dict(id=fid, country=iso, name=site["name"], lon=loc["lon"], lat=loc["lat"], **detail))
    elif result == "near_border":
        audit["near_border"].append(dict(id=fid, **detail))


def in_order(rows, published, sequence):
    # Published rows keep their order. New rows follow the last row of the same source.
    ident = lambda r: r["id"] if isinstance(r, dict) else r
    known = {ident(r): n for n, r in enumerate(published)}
    return sorted(rows, key=lambda r: (ORDER.index(prefix(ident(r))), known.get(ident(r), len(known) + sequence.get(ident(r), 0))))


def stage(root, cache, live=None, added=()):
    """added: finished regions where this run may add public sites and links. Their published sites stay as they are."""
    extended = {iso for name in added for iso in REGIONS[name]}
    old = load(root)
    cross, manifest = old["country_crosswalk.json"], deepcopy(old["manifest.json"])
    before = {Path(k).stem: v for k, v in old.items() if k.startswith("countries/")}
    shards = {iso: [strip(f) for f in rows] for iso, rows in before.items()}
    previous = {f["id"]: f for rows in shards.values() for f in rows}
    audit = deepcopy(old["audit/geo_check_report.json"])
    world, display = boundaries(cache), World(read(cache / "world.json"))

    fresh, sequence = [], {}
    icmm_audit = {"secondary_ree_excluded": []}
    plants = pinned_refineries(cache, cross, live)
    listed = {f["id"] for f in plants}
    if {f for f in previous if f.startswith("ct:")} - listed:
        raise ValueError("Refinery missing from the Climate TRACE list")
    annual = defaultdict(list)
    for row in table(cache, "myb_sites"):
        if row["USGS Facility ID"] in ASIA_POINTS and site_product(row):
            annual[row["USGS Facility ID"]].append(row)
    located = from_layer(cache, cross, annual, "indopac", ASIA_POINTS, "INDOPAC", "DsgAttr01", "LocConf")
    for site in [*plants, *mine_sites(cache, cross, icmm_audit), *located]:
        iso = site["country_iso3"]
        sequence[site["id"]] = len(sequence)
        if iso in STAGED:
            if site["facility_type"] == "oil_refinery" and iso in REFINERY_DETAIL:
                africa_energy.refinery_owners(site, cache, {})
            fresh.append(site)
            continue
        known = previous.get(site["id"])
        if known is None and iso in extended:
            fresh.append(site)
            continue
        fields = ("name", "location", "metrics", "commodities", "country_iso3", "source")
        if known is None or any(known[k] != site[k] for k in fields):
            raise ValueError(("Published public record changed", site["id"]))

    replaced = {f["id"] for f in fresh}
    lost = {f["id"] for iso in STAGED for f in shards.get(iso, []) if prefix(f["id"]) in ("ct", "icmm", "usgs")} - replaced
    if lost:
        raise ValueError(("Published site removed", lost))
    for name in ("missing_points", "near_border", "mismatches"):
        audit[name] = [r for r in audit[name] if (r["id"] if isinstance(r, dict) else r) not in replaced]
    for iso in STAGED:
        shards[iso] = [f for f in shards.get(iso, []) if f["id"] not in replaced]
    for site in fresh:
        check(world, site, audit)
        shards[site["country_iso3"]].append(site)
    # A country without any facility has no file, as in the full build.
    shards = {iso: rows for iso, rows in shards.items() if rows}
    for name in ("missing_points", "near_border", "mismatches"):
        audit[name] = in_order(audit[name], old["audit/geo_check_report.json"][name], sequence)
    for iso in audit["special_areas"].keys() & (set(STAGED) | extended):
        audit["special_areas"][iso] = in_order([f["id"] for f in shards[iso]], audit["special_areas"][iso], sequence)
    records = {f["id"]: f for rows in shards.values() for f in rows}
    audit["counts"] = {k: n for k, n in zip(audit["counts"], [0] * len(audit["counts"]))}
    for k, n in Counter(f["geo_check"] or "no_point" for f in records.values()).items():
        audit["counts"][k] = n
    distances = [r["own_km"] for r in audit["near_border"]] + [
        r["own_km"] for r in audit["mismatches"] if r["reason"] == "outside_tolerance"]
    audit["within_km"] = {str(k): sum(d <= k for d in distances) for k in (5, 10, 15, 20, 25, 30)}
    audit["outside_nonoffshore"] = len(distances)
    audit["icmm"] = icmm_audit
    audit["no_map_feature"] = {iso: len(shards[iso]) for iso in sorted(shards.keys() - display.countries)}

    queue, related = review(records, audit)
    for fid, site in records.items():
        site["related_iso3"] = related[fid]
    # Same order as the full build: owners follow the location review.
    north_america.refineries(cache, shards)
    for name in STAGED_REGIONS:
        audit[name] = dict(audit.get(name, {}), countries=coverage(shards, REGIONS[name]))
    references = manifest["rare_earth_refinery_references"]
    groups = defaultdict(list, shards)
    reports = attach_history(cache, cross, groups, audit)
    summary = summaries(cache, cross, groups, audit)
    audit["regional_metals"] = regional_metals(groups, references)
    index = country_index(groups, display.countries, set(icmm_audit["mine_country_rows"]), references)

    manifest.update(sources=BUILD_SOURCES, regional_detail={k: list(v) for k, v in REGIONS.items()},
                    regional_types=REGIONAL_TYPES, metal_regions=list(SUMMARY_REGIONS), production_reports=reports)
    manifest["port_cargo"] = build.PORT_CARGO
    manifest["facility_details"] = SPLIT
    manifest["country_summary"].update(regions=list(SUMMARY_REGIONS), extra_products=EXTRA_PRODUCTS)
    east = northeast_asia_supply.build(cache, world, display, cross)
    manifest["northeast_asia_supply"] = northeast_asia_supply.OUTPUT
    manifest["northeast_asia_supply_sha256"] = sha256(encode(northeast_asia_supply.OUTPUT, east)).hexdigest()
    files = {northeast_asia_supply.OUTPUT: east, "manifest.json": manifest, "index.json": index, "country_summary.json": summary, QUEUE_PATH: queue,
             "audit/geo_check_report.json": audit}
    for iso, rows in groups.items():
        if not rows:
            continue
        files[f"countries/{iso}.json"] = sorted(rows, key=lambda f: f["id"])
    guard(old, files, extended)
    return files


def only_added(was, now):
    """A finished region may gain values, links and an operator that was empty. Nothing published may change."""
    fixed = was.keys() - {"metrics", "detail", "operator"}
    kept = all(now[k] == was[k] for k in fixed) and all(m in now["metrics"] for m in was["metrics"])
    kept = kept and was["operator"] in (None, now["operator"])
    for key, value in was.get("detail", {}).items():
        new = now["detail"].get(key)
        kept = kept and (new == value or isinstance(value, list) and all(v in (new or []) for v in value))
    if not kept:
        raise ValueError(("Published value changed", was["id"]))


def guard(old, files, extended=frozenset()):
    movable = set(STAGED) | extended
    canon = lambda v: json.dumps(v, ensure_ascii=False, sort_keys=True)
    for name, obj in files.items():
        if name.startswith("countries/"):
            if Path(name).stem not in movable and canon(obj) != canon(old[name]):
                raise ValueError(("Another country changed", name))
        elif name in ("index.json", "country_summary.json"):
            for iso, value in old[name].items():
                if iso not in movable and canon(obj[iso]) != canon(value):
                    raise ValueError(("Another country changed", name, iso))
    for key, src in old["manifest.json"]["sources"].items():
        if files["manifest.json"]["sources"][key] != src:
            raise ValueError(("Pinned source changed", key))
    for iso in movable:
        was = {f["id"]: f for f in old.get(f"countries/{iso}.json", [])}
        now = {f["id"]: f for f in files.get(f"countries/{iso}.json", [])}
        for fid, site in was.items():
            if fid not in now or any(now[fid][k] != site[k] for k in ("name", "location", "geo_check", "country_iso3")):
                raise ValueError(("Published site moved", fid))
            if iso in extended:
                only_added(site, now[fid])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--live-refineries", type=Path,
                        help="folder with a newer ct-refining.json when the pinned snapshot is unavailable")
    parser.add_argument("--add", action="append", default=[], choices=["southeast_asia"],
                        help="finished region that may gain public sites, links and histories in this run")
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    files = stage(DATA, args.cache, args.live_refineries, args.add)
    changed = 0
    for name, obj in split(files).items():
        raw, dest = encode(name, obj), DATA / name
        if dest.exists() and dest.read_bytes() == raw:
            continue
        changed += 1
        print("changed", name)
        if args.write_draft:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
    print(changed, "draft files changed" if args.write_draft else "differences (dry run)")


if __name__ == "__main__":
    main()
