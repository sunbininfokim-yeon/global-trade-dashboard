"""Extra source checks for the existing monthly, report-only GitHub watch."""
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile


def ihfc_files(raw):
    files = sorted(set(re.findall(r'href="([^"/]+[.]zip)"', raw.decode("utf-8"), re.I)))
    if not files:
        raise ValueError("Missing IHFC distribution links")
    return files


def marine_digest(raw):
    # VLIZ inserts the time of the response. Keep all features, geometry and properties.
    doc = json.loads(raw)
    doc.pop("timeStamp", None)
    doc["features"].sort(key=lambda f: f["id"])
    return sha256(json.dumps(doc, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def anp_digest(raw):
    # WFS regenerates the ZIP timestamps, file order and DBF update date on request.
    digest = sha256()
    with ZipFile(BytesIO(raw)) as z:
        for suffix in ("cst", "dbf", "prj", "shp", "shx"):
            name = "POCOS_SIRGASPoint." + suffix
            if z.getinfo(name).file_size > 600_000_000:
                raise ValueError("Unexpected ANP member size")
            member = sha256()
            with z.open(name) as stream:
                if suffix == "dbf":
                    member.update(stream.read(1))
                    stream.read(3)
                for chunk in iter(lambda: stream.read(1024*1024), b""):
                    member.update(chunk)
            digest.update(member.digest())
    return digest.hexdigest()


def watch_sources(data):
    extra = {}
    def add(key, name, file, info):
        extra[key] = dict(dataset=name, release=info["collected"], public_file=file,
                          download=info["url"], bytes=info["bytes"], sha256=info["sha256"])
    national = json.loads((data/"energy_production/national_v1.json").read_bytes())
    for k, info in national["sources"]["eia_intl"]["inputs"].items():
        add("eia_"+k, "EIA International / "+k, info["url"].split("/")[-1], info)
    wells = json.loads((data/"wells/BRA/index.json").read_bytes())
    for file, info in wells["inputs"].items():
        key = "anp_"+file[:-4]
        add(key, "ANP Brazil / "+file, file, info)
        if file == "wells.zip":
            extra[key]["content_sha256"] = info["content_sha256"]
    manifest = data / "wells/coverage_v1.json"
    if manifest.exists():
        info = json.loads(manifest.read_bytes())
        for key, src in info["inputs"].items():
            title = info["sources"]["co" if key.startswith("c") else key]
            add("monthly_"+key, title+" / "+key, key, src)
            if "links" in src:
                extra["monthly_"+key]["links"] = src["links"]
    for path in ("wells/IHFC/index.json", "energy_production/africa_monthly_v1.json"):
        if not (data / path).is_file():
            continue
        for key, info in json.loads((data/path).read_bytes())["inputs"].items():
            if key == "eiao":
                continue  # Already watched through coverage_v1.json.
            ident = "russia_arctic" if key == "arctic" else "africa_" + key
            add(ident, info["dataset"], info["file"], info)
            if key == "ihfc":
                extra["africa_ihfc_directory"] = dict(
                    dataset="IHFC distribution files", release=info["collected"],
                    download=info["url"].rsplit("/", 1)[0] + "/", public_file="ihfc_directory.html",
                    distribution_files=[info["url"].rsplit("/", 1)[1]])
            if key in ("eez", "arctic"):
                extra[ident]["marine_sha256"] = info["marine_sha256"]
    latam = data / "wells/latin_america/index.json"
    if latam.exists():
        from argentina_wells import LATEST, PIN
        info = json.loads(latam.read_bytes())["marine"]
        add("latin_eez", info["dataset"], "latin_sea.json", info)
        extra["latin_eez"]["marine_sha256"] = info["marine_sha256"]
        extra["ogim_release"] = dict(dataset="OGIM well source release", release=str(PIN["record"]),
                                     public_file="ogim_release.json", download=LATEST)
    pacific = data / "wells/oceania/index.json"
    if pacific.exists():
        info = json.loads(pacific.read_bytes())["marine"]
        add("oceania_eez", info["dataset"], "oceania_sea.json", info)
        extra["oceania_eez"]["marine_sha256"] = info["marine_sha256"]
    pins = json.loads(Path(__file__).with_name("mena_sea_inputs.json").read_bytes())
    for key, info in pins.items():
        add("ms_" + key, info["dataset"], "ms_" + key, info)
        if "catalog" in info:
            package = info["catalog"].rsplit("/", 1)[1]
            extra["ms_catalog_" + key] = dict(
                dataset=info["dataset"] + " / metadata", release=info["collected"],
                public_file=key + "-catalog.json", dmf=info,
                download="https://catalog.dmf.go.th/api/3/action/package_show?id=" + package)
    extra["ms_eez"]["marine_sha256"] = pins["eez"]["marine_sha256"]
    return extra


def rig_report(path, today=None):
    today = today or date.today()
    data = json.loads(path.read_bytes())
    if any({"Russia", "Russian Federation", "RUS"} & data[k].keys()
           for k in ("by_country", "by_country_drill_for")):
        raise ValueError("Review new Russian rig coverage before changing russia_supply.json")
    latest = data["coverage"]["global_last"]
    if data["global"][-1]["period"] != latest:
        raise ValueError("rig_count_v1 global period mismatch")
    regions = {}
    for key in ("Saudi Arabia", "Indonesia", "Brazil", "Mexico", "Argentina", "Peru",
                "Nigeria", "Angola", "Gabon", "Republic of the Congo"):
        seq = data["by_country"][key]
        if any(len(seq) != len(data["by_country_drill_for"][key][target]) for target in ("oil","gas","misc")):
            raise ValueError("rig_count_v1 series alignment: " + key)
        regions[key] = seq[-1]["period"]
    from latin_locations import check_rigs, RIG_KEYS
    from fetch_gem import DATA
    check_rigs(data, json.loads((DATA / "country_crosswalk.json").read_bytes()))
    import oceania
    oceania.check_rigs(data, json.loads((DATA / "country_crosswalk.json").read_bytes()))
    from mena_sea import OUTPUT
    regional = json.loads((DATA / OUTPUT).read_bytes())["rig_keys"]
    for name in (*RIG_KEYS.values(), *oceania.RIG_KEYS.values(), *filter(None, regional.values())):
        regions[name] = data["by_country"][name][-1]["period"]
    newest = max(series[-1]["period"] for series in data["by_country"].values() if series)
    y,m = map(int, latest.split("-"))
    gap = (today.year-y)*12 + today.month-m
    if gap < 0:
        raise ValueError("rig_count_v1 future period")
    action = "review Baker Hughes export" if gap >= 2 else "check release calendar"
    return (f"Rig count global {latest} ({gap} calendar months ago, {action}), latest country {newest}. "
            + ", ".join(f"{key} {month}" for key,month in regions.items()))
