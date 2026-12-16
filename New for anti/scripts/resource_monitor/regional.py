"""Region-specific details. Never turn a project or furnace into a new map point."""
from collections import Counter
from datetime import date
import re

from fetch_gem import workbook

MENA = tuple("ARE BHR DZA EGY IRN IRQ ISR JOR KWT LBN LBY MAR OMN PSE QAT SYR TUN YEM".split())
QUEUE = ["mena", "southeast_asia", "latin_america", "africa", "russia", "cis_central_asia"]

DETAILS = {
    "goget": {"local_name": "Unit name local script", "subnational": "Subnational unit",
              "basin": "Basin", "blocks": "Block(s)", "production_type": "Production Type",
              "discovery_year": "Discovery year", "fid_year": "FID Year",
              "start_year": "Production start year", "status_year": "Status year"},
    "gcmt": {"local_name": "Mine Name (Non-ENG)", "subnational": "State, Province",
             "coalfield": "Coalfield", "mine_type": "Mine Type", "mining_method": "Mining Method",
             "coal_type": "Coal Type", "coal_grade": "Coal Grade",
             "opening_year": "Opening Year", "closing_year": "Closing Year"},
    "giomt": {"local_name": "Asset name (other language)", "subnational": "Subnational unit",
              "municipality": "Municipality", "start_date": "Start date", "stop_date": "Stop date"},
    "gist": {"local_name": "Plant name (other language)", "subnational": "Subnational unit",
             "municipality": "Municipality", "start_date": "Start date", "retired_date": "Retired date",
             "equipment": "Main production equipment", "products": "Steel products"},
}
FURNACES = {"gist_iron": {"Blast furnaces": "BF", "Direct reduced iron furnaces": "DRI"},
            "gist_steel": {"Electric arc furnaces": "EAF", "Basic oxygen furnaces": "BOF",
                           "Induction furnaces": "IF", "Open hearth furnaces": "OHF"}}


def clean(value):
    if value is None or str(value).strip().lower() in {"", "unknown", "n/a", "not found", "-"}:
        return None
    if isinstance(value, date):
        return value.date().isoformat() if hasattr(value, "date") else value.isoformat()
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def add_detail(record, key, row, audit):
    if record["country_iso3"] in MENA:
        detail = {k: clean(row[col]) for k, col in DETAILS[key].items()}
        # This workbook formats a small year-like integer as a 1905 Excel date.
        # Keep the observation for review without guessing a replacement year.
        if record["id"] == "gem-giomt:P100000128558" and detail["start_date"] == "1905-07-09":
            audit["mena"]["date_review"].append({"id": record["id"], "start_date": detail["start_date"]})
            detail["start_date"] = None
        record["detail"] = detail


def link_projects(records, fields, cross, audit):
    """Only explicit GOGET child IDs in the same primary country can be linked."""
    unlinked = []
    for _, r in records:
        # Only the project sheet additionally contains the Falkland Islands.
        country = cross[r["Country/Area"]]
        if country not in MENA:
            continue
        project = {"id": r["Project ID"], "name": r["Project Name"]}
        ids = [s.strip() for s in r["Units (list of IDs)"].split(",") if s.strip()]
        if project["id"] in ids:
            audit["self_references"].append(project["id"])
            ids = [uid for uid in ids if uid != project["id"]]
        missing = []
        for uid in ids:
            field = fields.get(uid)
            if field is None:
                missing.append(uid)
                continue
            if field["country_iso3"] != country:
                raise ValueError(f"Cross-country project link: {uid}")
            field["detail"].setdefault("projects", []).append(project)
        if missing or not ids:
            unlinked.append(dict(project, country_iso3=country, unresolved_ids=missing))
    audit["unresolved_project_links"] = unlinked


def source_date(value):
    value = clean(value)
    return int(value) if isinstance(value, str) and re.fullmatch(r"\d{4}", value) else value


def add_furnaces(cache, shards, cross, rows):
    plants = {f["id"]: f for iso in MENA for f in shards.get(iso, [])
              if f["facility_type"] == "steel_plant"}
    seen = set()
    for key, tabs in FURNACES.items():
        book = workbook(key, cache)
        try:
            for tab, kind in tabs.items():
                for _, row in rows(book, tab):
                    iso = cross[row["Country/area"]]
                    if iso not in MENA:
                        continue
                    plant = plants["gem-gist:" + row["GEM plant ID"]]
                    uid = row["GEM unit ID"]
                    if iso != plant["country_iso3"] or not re.fullmatch(r"U\d+", uid) or uid in seen:
                        raise ValueError(f"Invalid plant-unit link: {uid}")
                    seen.add(uid)
                    units = plant["detail"].setdefault("units", [])
                    units.append(dict(id=uid, type=kind, name=clean(row["Unit name"]),
                                      status_raw=clean(row["Unit status"]), source_key=key,
                                      start_date=source_date(row["Start date"]),
                                      retired_date=source_date(row["Retired date"])))
        finally:
            book.close()


def coverage(shards):
    countries = {}
    for iso in MENA:
        items = shards.get(iso, [])
        if not items:
            countries[iso] = dict(status="not_covered", facilities=None)
            continue
        missing = [f["id"] for f in items if f["geo_check"] is None]
        flagged = [f["id"] for f in items if f["geo_check"] == "mismatch"]
        countries[iso] = dict(
            status="ok", facilities=len(items),
            types=dict(sorted(Counter(f["facility_type"] for f in items).items())),
            markers=sum(f["geo_check"] in {"ok", "offshore_ok", "near_border"} for f in items),
            missing_points=sorted(missing), mismatches=sorted(flagged),
            unit_count=sum(len(f["detail"].get("units", [])) for f in items),
            fields_with_project=sum(bool(f["detail"].get("projects")) for f in items))
    return countries
