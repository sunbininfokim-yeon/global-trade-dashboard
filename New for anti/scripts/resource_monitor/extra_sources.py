"""Extra source checks for the existing monthly, report-only GitHub watch."""
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile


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
    return extra


def rig_report(path, today=None):
    today = today or date.today()
    data = json.loads(path.read_bytes())
    latest = data["coverage"]["global_last"]
    if data["global"][-1]["period"] != latest:
        raise ValueError("rig_count_v1 global period mismatch")
    regions = {}
    for key in ("Saudi Arabia", "Indonesia", "Brazil", "Mexico", "Argentina", "Peru"):
        seq = data["by_country"][key]
        if any(len(seq) != len(data["by_country_drill_for"][key][target]) for target in ("oil","gas","misc")):
            raise ValueError("rig_count_v1 series alignment: " + key)
        regions[key] = seq[-1]["period"]
    newest = max(series[-1]["period"] for series in data["by_country"].values() if series)
    y,m = map(int, latest.split("-"))
    gap = (today.year-y)*12 + today.month-m
    if gap < 0:
        raise ValueError("rig_count_v1 future period")
    action = "review Baker Hughes export" if gap >= 2 else "check release calendar"
    return (f"Rig count global {latest} ({gap} calendar months ago, {action}), latest country {newest}. "
            + ", ".join(f"{key} {month}" for key,month in regions.items()))
