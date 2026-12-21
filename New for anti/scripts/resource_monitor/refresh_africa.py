"""Stage African and Russian supplementary well and monthly data, without publishing or altering prior feeds."""
import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from africa_wells import inventory, HEAT, SEA, CITATION, LICENCE
from africa_monthly import STEO, OIL, RUSSIA_LIQUIDS, outlook, liquids
from extra_sources import marine_digest
from russia_drilling import ARCTIC
from russia_locations import Provinces
from fetch_gem import CACHE, DATA, SOURCES, public_file, verify
from geo import World, boundaries
from regional import AFRICA, RUSSIA

WELLS = Path("wells/IHFC")
MONTHLY = Path("energy_production/africa_monthly_v1.json")
RUS_MONTHLY = Path("energy_production/russia_monthly_v1.json")
INPUTS = {
    "ihfc": ("heat.zip", HEAT, "IHFC Global Heat Flow Database, R2024 v2026.03"),
    "eez": ("sea.json", SEA, "Flanders Marine Institute (VLIZ), Marine Regions, EEZ WFS"),
    "arctic": ("arctic.json", ARCTIC, "Flanders Marine Institute (VLIZ), Marine Regions, Arctic EEZ WFS"),
    "steo": ("STEO.zip", STEO, "US EIA Short-Term Energy Outlook"),
    "eiao": ("eiao", OIL, "US EIA International petroleum monthly"),
}


def read(path):
    return json.loads(path.read_bytes())


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def stage(folder, cache, root, online):
    paths, inputs = {}, {}
    for key, (name, url, dataset) in INPUTS.items():
        path = folder / name
        if online:
            path.write_bytes(public_file({"download": url}))
        raw = path.read_bytes()
        info = dict(file=name, dataset=dataset, url=url, bytes=len(raw),
                    sha256=sha256(raw).hexdigest(), collected=date.today().isoformat())
        if key in ("eez", "arctic"):
            info["marine_sha256"] = marine_digest(raw)
        if key == "eiao":
            # A changed bulk CSV must be reviewed with its existing crude series first.
            verify("monthly_eiao", raw)
        paths[key], inputs[key] = path, info
    for rel in (WELLS / "index.json", MONTHLY):
        if not (root / rel).exists():
            continue
        for key, old in read(root / rel)["inputs"].items():
            digest = "marine_sha256" if key in ("eez", "arctic") else "sha256"
            if key in ("arctic", "ihfc") and (old["url"] != inputs[key]["url"] or old[digest] != inputs[key][digest]):
                raise ValueError("Review changed drilling source: " + key)
            if old["url"] == inputs[key]["url"] and old[digest] == inputs[key][digest]:
                inputs[key] = old

    raw_world = (cache / "world.json").read_bytes()
    verify("world", raw_world)
    sites, held = inventory(paths["ihfc"], paths["eez"], boundaries(cache), World(json.loads(raw_world)),
                            arctic_path=paths["arctic"], provinces=Provinces(cache))
    files = {WELLS / (iso + ".json"): rows for iso, rows in sites.items()}
    files[WELLS / "index.json"] = dict(
        schema="ihfc-regional-v1", inputs={k: inputs[k] for k in ("ihfc", "eez", "arctic")},
        region_source=SOURCES["ne10m_admin1"],
        source=CITATION, url="https://doi.org/10.5880/fidgeo.2024.014", license="CC BY 4.0",
        license_url=LICENCE, boundary_license="https://www.marineregions.org/disclaimer.php",
        changes="Hydrocarbon drilling sites grouped by parent ID, WGS84 rounded to five decimals. "
                "African sites use Natural Earth or VLIZ. Russian land sites require both maps. Arctic offshore sites require both coastlines and a single VLIZ zone. Geographic match only.",
        records=sum(map(len, sites.values())), excluded=held,
        geo=dict(Counter(x["geo_check"] for v in sites.values() for x in v)),
        shards={iso + ".json": len(v) for iso, v in sites.items()})
    ngpl, supplemental = liquids(paths["eiao"], AFRICA + RUSSIA, include_russia=True)
    files[RUS_MONTHLY] = dict(schema="russia-monthly-v1", inputs={"eiao": inputs["eiao"]},
                              license_url="https://www.eia.gov/about/copyrights_reuse.php",
                              source="U.S. Energy Information Administration",
                              ngpl=dict(basis="Natural gas plant liquids / production", unit="thousand barrels per day",
                                        columns=["value", "raw", "CSV record"], countries={"RUS": ngpl.pop("RUS")}),
                              **supplemental)
    files[MONTHLY] = dict(schema="africa-monthly-v1", inputs={k: inputs[k] for k in ("steo", "eiao")},
                          license_url="https://www.eia.gov/about/copyrights_reuse.php",
                          source="U.S. Energy Information Administration",
                          steo=dict(commodity="oil", columns=["value", "raw"],
                                    countries=outlook(paths["steo"], inputs["steo"]["collected"])),
                          ngpl=dict(basis="Natural gas plant liquids / production", unit="thousand barrels per day",
                                    columns=["value", "raw", "CSV record"], countries=ngpl))
    return files


def guard(files, root):
    idx = files[WELLS / "index.json"]
    if not idx["records"] or not idx["shards"]:
        raise ValueError("Empty IHFC inventory")
    for old in (root / WELLS).glob("*.json"):
        if old.name == "index.json":
            continue
        by_id = {r["id"]: r["location"] for r in files.get(WELLS / old.name, [])}
        if any(by_id.get(r["id"]) != r["location"] for r in read(old)):
            raise ValueError("Review removed or moved IHFC site: " + old.name)
    for r in files[WELLS / "RUS.json"]:
        if r["uwi"] is not None or r["status_raw"] is not None or r["label_scope"] not in (
                "single_number", "multiple_or_range", "unclassified"):
            raise ValueError("Review Russian drilling metadata")
        if r["location"]["setting"] == "offshore" and (
                r["geo_check"] != "offshore_ok" or r["country_basis"] != "VLIZ:5690"):
            raise ValueError("Review Russian offshore site")
    previous = read(root / RUS_MONTHLY) if (root / RUS_MONTHLY).exists() else {}
    for key in ("ngpl", *RUSSIA_LIQUIDS.values()):
        russian = files[RUS_MONTHLY][key]["countries"]["RUS"]
        if not russian or (key in previous and previous[key]["countries"]["RUS"].keys() - russian.keys()):
            raise ValueError("Review Russian monthly coverage: " + key)
    m = files[MONTHLY]
    if set(m["ngpl"]["countries"]) != set(AFRICA):
        raise ValueError("Missing NGPL coverage")
    if (root / MONTHLY).exists():
        prior = read(root / MONTHLY)
        for key in ("steo", "ngpl"):
            for iso, old in prior[key]["countries"].items():
                new = m[key]["countries"][iso]
                if key == "steo":
                    if set(old["outlook_only"]) - new["history"].keys() - new["outlook_only"].keys():
                        raise ValueError("Review STEO coverage: " + iso)
                    old, new = old["history"], new["history"]
                if old.keys() - new.keys():
                    raise ValueError("Review lost monthly history: " + iso)


def refresh(folder=None, cache=CACHE, write=False):
    root = DATA.parent
    with TemporaryDirectory() as tmp:
        files = stage(folder or Path(tmp), cache, root, not folder)
        guard(files, root)
        changed = {}
        for rel, obj in files.items():
            data = encode(obj)
            if not (root / rel).exists() or (root / rel).read_bytes() != data:
                changed[root / rel] = data
        print("IHFC", files[WELLS / "index.json"]["records"], "sites,", len(changed), "draft differences")
        if write:
            for dest, data in changed.items():
                dest.parent.mkdir(parents=True, exist_ok=True)
                draft = dest.with_suffix(".json.tmp")
                draft.write_bytes(data)
                draft.replace(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    refresh(args.offline, args.cache, args.write_draft)
