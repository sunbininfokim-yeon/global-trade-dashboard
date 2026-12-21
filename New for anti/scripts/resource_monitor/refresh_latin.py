"""Build Latin American well shards separately from country-level fields."""
import argparse
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

from shapely import Point

from africa_wells import CITATION, HEAT, drill_records, ocean
import argentina_wells as ogim
from extra_sources import marine_digest
from fetch_gem import CACHE, DATA, SOURCES, public_file, verify
from geo import World, boundaries
from regional import LATAM
from usgs import EXCLUDED

ROOT = DATA.parent / "wells/latin_america"
BBOX = (-120, -57, -32, 34)
SEA = ("https://geo.vliz.be/geoserver/MarineRegions/wfs?service=WFS&version=1.0.0"
       "&request=GetFeature&typeName=eez&outputFormat=application/json&bbox=" + ",".join(map(str, BBOX)))
# One inventory per country. Do not merge on coordinates or transliterated names.
EXISTING = {"BRA": "BRA", "COL": "SGC", "VEN": "SGC", "ARG": "OGIM"}


def classify(lon, lat, offshore, maps, zones):
    point = Point(lon, lat)
    hits = [m.tree.query(point, predicate="intersects") for m in maps]
    if not offshore:
        if any(len(h) != 1 for h in hits):
            return None
        codes = {m.ids[h[0]] for m, h in zip(maps, hits)}
        return next(iter(codes)) if len(codes) == 1 and codes <= set(LATAM) else None
    if any(len(h) for h in hits):
        return None
    tree, props = zones
    matches = tree.query(point, predicate="intersects")
    if len(matches) != 1:
        return None
    prop = props[matches[0]]
    iso = prop["iso_ter1"]
    if iso not in LATAM or prop["pol_type"] != "200NM" or prop["iso_ter2"] or prop.get("iso_ter3"):
        return None
    loc = dict(lon=lon, lat=lat, setting="offshore")
    if all(m.check(iso, loc, 15)[0] == "offshore_ok" for m in maps):
        return iso
    return None


def historical(path, maps, zones):
    groups = defaultdict(list)
    for r in drill_records(path, bbox=BBOX):
        groups[r["ID_parent"]].append(r)
    held = Counter()
    candidates = defaultdict(list)
    for uid, rows in groups.items():
        coords = {(float(r["long_EW"]), float(r["lat_NS"]), r["environment"]) for r in rows}
        names = sorted({r["name"].strip() for r in rows if r["name"].strip() not in ("", "?", "-")})
        if len(coords) != 1 or not names or any(EXCLUDED.search(str(r)) for r in rows):
            held["source_or_identity"] += 1
            continue
        lon, lat, setting = coords.pop()
        if setting not in ("[onshore (continental)]", "[offshore (continental)]"):
            held["unknown_setting"] += 1
            continue
        offshore = setting.startswith("[offshore")
        xy = (round(lon, 5), round(lat, 5))
        iso = classify(lon, lat, offshore, maps, zones)
        if not iso or classify(*xy, offshore, maps, zones) != iso:
            held["outside_or_boundary"] += 1
            continue
        if iso in EXISTING:
            held["prefer_" + iso] += 1
            continue
        candidates[xy].append(dict(id="ihfc:" + uid, name=names[0], aliases=names[1:], country_iso3=iso,
            source_key="ihfc", facility_type="well", type_raw="Hydrocarbon", status_raw=None, operator=None,
            location=dict(lon=xy[0], lat=xy[1], accuracy="unknown", setting="offshore" if offshore else "onshore"),
            geo_check="offshore_ok" if offshore else "ok", reference_ids=[r["ID"] for r in rows],
            references=sorted({r["publication_reference"] for r in rows})))
    shards = defaultdict(list)
    for items in candidates.values():
        if len(items) != 1:
            held["shared_coordinates"] += len(items)
            continue
        r, = items
        shards[r["country_iso3"] + "/ihfc.json"].append(r)
    if sum(held.values()) + sum(map(len, shards.values())) != len(groups):
        raise ValueError("IHFC partition")
    return dict(shards), dict(held)


def read(path):
    return json.loads(path.read_bytes())


def stage(folder, cache):
    heat, sea = folder / "heat.zip", folder / "latin_sea.json"
    verify("africa_ihfc", heat.read_bytes())
    raw = sea.read_bytes()
    marine = dict(dataset="VLIZ Marine Regions, EEZ WFS, Latin America and Caribbean",
                  url=SEA, bytes=len(raw), sha256=sha256(raw).hexdigest(), collected=date.today().isoformat(),
                  marine_sha256=marine_digest(raw), license_url="https://www.marineregions.org/disclaimer.php")
    if (ROOT / "index.json").exists():
        old = read(ROOT / "index.json")["marine"]
        if marine["marine_sha256"] != old["marine_sha256"] or old["url"] != SEA:
            raise ValueError("Review new VLIZ boundaries")
        marine = old
    raw_world = (cache / "world.json").read_bytes()
    verify("world", raw_world)
    maps = boundaries(cache), World(json.loads(raw_world))
    zones = ocean(sea)
    historical_sites, held = historical(heat, maps, zones)
    wells, excluded = ogim.inventory(folder / "parts", *maps, lambda x, y: classify(x, y, True, maps, zones))
    files = {**historical_sites, **wells}
    counts = {rel: len(v) for rel, v in sorted(files.items())}
    files["index.json"] = dict(schema="latin-wells-v1", marine=marine, shards=counts,
        sources=dict(ihfc=dict(citation=CITATION, license="CC BY 4.0", input="../IHFC/index.json",
                               sha256=SOURCES["africa_ihfc"]["sha256"], excluded=held),
                     ogim105=dict(citation=ogim.CITATION, source="Argentina Secretary of Energy", src_id=105,
                                  source_date="2025-02-04", release="2026-11-24", input=ogim.PIN, excluded=excluded)),
        changes="Oil and gas wells from Argentine records and historical IHFC drilling sites elsewhere. "
                "Checked WGS84 on two maps, marine sites checked against VLIZ. No field matching or inferred status.")
    return files


def validate(files):
    index = files["index.json"]
    info = index["sources"]
    if (index["schema"] != "latin-wells-v1" or info["ogim105"]["input"] != ogim.PIN
            or info["ihfc"]["sha256"] != SOURCES["africa_ihfc"]["sha256"] or index["marine"]["url"] != SEA):
        raise ValueError("Review well sources")
    totals = Counter()
    for path, count in index["shards"].items():
        totals["ogim105" if path.startswith("ARG/") else "ihfc"] += count
    for key, total in (("ogim105", ogim.LAST - ogim.FIRST + 1), ("ihfc", 314)):
        if totals[key] + sum(info[key]["excluded"].values()) != total:
            raise ValueError(("Review well coverage", key))
    if index["shards"] != {p: len(rows) for p, rows in files.items() if p != "index.json"}:
        raise ValueError("Latin well shard index")
    ids, coords, source_ids, source_rows = set(), set(), set(), set()
    for rel, count in index["shards"].items():
        iso = rel.split("/")[0]
        if not count or iso not in LATAM or iso in {"BRA", "COL", "VEN"}:
            raise ValueError(rel)
        for r in files[rel]:
            loc = r["location"]
            xy = loc["lon"], loc["lat"]
            if (r["id"] in ids or xy in coords or r["country_iso3"] != iso or not r["name"]
                    or not (-120 <= xy[0] <= -32 and -57 <= xy[1] <= 34) or any(round(v, 5) != v for v in xy)
                    or (loc["setting"], r["geo_check"]) not in (("onshore", "ok"), ("offshore", "offshore_ok"))):
                raise ValueError(("Invalid site", r["id"]))
            if iso == "ARG":
                if r["source_id"] in source_ids or r["row"] in source_rows:
                    raise ValueError("Repeated Argentine ID")
                source_ids.add(r["source_id"])
                source_rows.add(r["row"])
                if (r["type_raw"] not in ("OIL", "GAS") or r["source_key"] != "ogim105"
                        or not r["id"].startswith("ogim:") or not r["source_id"].isdigit()
                        or not ogim.FIRST <= r["row"] <= ogim.LAST
                        or rel.startswith("ARG/active-") != (r["status_raw"] == "ACTIVE")
                        or (r["status_raw"] == "ACTIVE") != (r["status_ogim"] == "PRODUCING")):
                    raise ValueError(("Argentine well", r["id"]))
            elif (r["source_key"] != "ihfc" or not r["reference_ids"] or not r["id"].startswith("ihfc:")
                  or r["status_raw"] is not None or r["operator"] is not None):
                raise ValueError(("Historical drilling record", r["id"]))
            ids.add(r["id"])
            coords.add(xy)


def validate_public():
    validate({p.relative_to(ROOT).as_posix(): read(p) for p in ROOT.rglob("*.json")})


def refresh(folder, cache, write):
    if not folder:
        folder = cache / "latin_wells"
        ogim.download(folder / "parts")
        for filename, url in (("heat.zip", HEAT), ("latin_sea.json", SEA)):
            (folder / filename).write_bytes(public_file({"download": url}))
    files = stage(folder, cache)
    validate(files)
    if ROOT.exists():
        for path in ROOT.rglob("*.json"):
            if path.name == "index.json":
                continue
            sites = {r["id"]: r["location"] for r in files.get(path.relative_to(ROOT).as_posix(), [])}
            if any(sites.get(r["id"]) != r["location"] for r in read(path)):
                raise ValueError("Review removed or moved wells: " + path.name)
    changed = {}
    for name, obj in files.items():
        data = (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()
        if len(data) > 2_000_000:
            raise ValueError(("Review shard size", name))
        if not (ROOT / name).exists() or (ROOT / name).read_bytes() != data:
            changed[ROOT / name] = data
    print(sum(files["index.json"]["shards"].values()), "Latin well sites,", len(changed), "draft differences")
    if write:
        for path, data in changed.items():
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".json.tmp")
            tmp.write_bytes(data)
            tmp.replace(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--offline", type=Path)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    if not args.offline and DATA.parents[2] in args.cache.resolve().parents:
        parser.error("Keep downloads outside the repository")
    refresh(args.offline, args.cache, args.write_draft)
