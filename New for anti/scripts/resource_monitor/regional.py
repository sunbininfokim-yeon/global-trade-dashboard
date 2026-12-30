"""Region-specific details. Never turn a project or furnace into a new map point."""
from collections import Counter, defaultdict
from datetime import date
import re

from fetch_gem import workbook

MENA = tuple("ARE BHR DZA EGY IRN IRQ ISR JOR KWT LBN LBY MAR OMN PSE QAT SYR TUN YEM".split())
SEA = tuple("BRN KHM IDN LAO MYS MMR PHL SGP THA TLS VNM".split())
# Natural Earth South America, Central America and Caribbean, plus French Guiana.
LATAM = tuple(("ABW AIA ARG ATG BHS BLM BLZ BOL BRA BRB CHL COL CRI CUB CUW CYM DMA DOM ECU FLK "
               "GRD GTM GUF GUY HND HTI JAM KNA LCA MAF MEX MSR NIC PAN PER PRI PRY SLV SUR SXM "
               "TCA TTO URY VCT VEN VGB VIR").split())
# Natural Earth African subregions outside MENA, plus separately reported Réunion.
AFRICA = tuple(("AGO BDI BEN BFA BWA CAF CIV CMR COD COG COM CPV DJI ERI ESH ETH GAB GHA GIN GMB GNB GNQ KEN LBR LSO MDG MLI MOZ MRT "
                "MUS MWI NAM NER NGA REU RWA SDN SEN SHN SLE SOM SSD STP SWZ SYC TCD TGO TZA UGA ZAF ZMB ZWE").split())
RUSSIA = ("RUS",)
# UN M49 region 009. Some territories have no feature in the display map.
OCEANIA = tuple(("ASM AUS CCK COK CXR FJI FSM GUM HMD KIR MHL MNP NCL NFK NIU NRU NZL PCN "
                 "PLW PNG PYF SLB TKL TON TUV UMI VUT WLF WSM").split())
# First CIS stage. Ukraine and Mongolia are separate regions, not CIS members.
CIS = tuple("KAZ UZB TKM AZE KGZ TJK ARM GEO MDA BLR".split())
UKRAINE, MONGOLIA = ("UKR",), ("MNG",)
# Mexico stays in latin_america, where its facilities and histories were already read.
NORTH_AMERICA = ("USA", "CAN", "GRL")
# Keyed by the country label of each source. This is not a statement on sovereignty. North Korea is a later stage.
NORTHEAST_ASIA = tuple("CHN JPN KOR TWN HKG".split())
SOUTH_ASIA = tuple("IND PAK BGD LKA NPL BTN AFG".split())
# Published first as a pilot, outside the MENA list.
SAUDI_ARABIA = ("SAU",)
# Europe outside the regions above, with Türkiye and Cyprus. Kosovo, Cyprus and similar cases follow the country label of each source.
EUROPE = tuple(("ALB AND AUT BEL BGR BIH CHE CYP CZE DEU DNK ESP EST FIN FRA FRO GBR GIB GRC HRV HUN IRL ISL ITA LIE LTU "
                "LUX LVA MCO MKD MLT MNE NLD NOR POL PRT ROU SMR SRB SVK SVN SWE TUR VAT XKX").split())
REGIONS = {"mena": MENA, "southeast_asia": SEA, "latin_america": LATAM, "africa": AFRICA, "russia": RUSSIA,
            "oceania": OCEANIA, "cis_central_asia": CIS,
            "ukraine": UKRAINE, "mongolia": MONGOLIA, "north_america": NORTH_AMERICA,
            "northeast_asia": NORTHEAST_ASIA, "south_asia": SOUTH_ASIA, "saudi_arabia": SAUDI_ARABIA,
            "europe": EUROPE}
# Regions with GEM detail only. National summaries, metal links, refineries and monthly series do not cover them yet,
# so the page must not read an empty entry there as "none".
GEM_ONLY = ()
SUMMARY_REGIONS = {name: scope for name, scope in REGIONS.items() if name not in GEM_ONLY}
# Regions whose GEM project, history and furnace sheets have not been read yet. Basic GEM points stay as published.
GEM_PENDING = ()
# Regions first published without GEM detail. gem_draft.py added it later from the six workbooks.
LATER_DETAIL = tuple(name for name in REGIONS if name not in (
    "mena", "southeast_asia", "latin_america", "africa", "russia", "oceania", *GEM_PENDING))
STEEL_REGIONS = tuple(name for name in REGIONS if name not in GEM_PENDING)
STEEL_SCOPE = {iso for name in STEEL_REGIONS for iso in REGIONS[name]}
# GCMT has no annual output rows for MENA.
HISTORIES = {name: scope for name, scope in REGIONS.items() if name != "mena" and name not in GEM_PENDING}
HISTORY_REGION = {iso: name for name, scope in HISTORIES.items() for iso in scope}
EXTRACTION = ("oil_gas_field", "coal_mine", "ore_mine")
# Only reviewed project-to-unit links explicitly naming both countries in GOGET.
JOINT_LINKS = {
    ("L100000313150", "L100000313151"): ("SEN", "MRT", "(Senegal, Mauritania)"),
    ("L100000320702", "L100000310909"): ("VEN", "TTO", "(Venezuela, Trinidad and Tobago)"),
    ("L100000320700", "L100000318398"): ("VEN", "TTO", "(Venezuela, Trinidad and Tobago)"),
    ("L100000320698", "L100000318397"): ("VEN", "TTO", "(Venezuela, Trinidad and Tobago)"),
    ("L100000324152", "L100000317990"): ("MYS", "THA", "(Malaysia, Thailand)"),
    ("L100000324254", "L100000313927"): ("MYS", "BRN", "(Malaysia, Brunei)"),
}
HISTORY = "Historic Production (2018-2025)"
HISTORY_BASIS = "Coal Output (Annual, Mt) / Reported"
QUEUE = ["mena", "southeast_asia", "latin_america", "africa", "russia", "oceania", "cis_central_asia"]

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


REGIONAL_TYPES = {name: [] if name in GEM_PENDING else [*EXTRACTION, "steel_plant"] if name in STEEL_REGIONS else list(EXTRACTION)
                  for name in REGIONS}


def in_scope(iso, kind):
    return any(iso in scope and kind in REGIONAL_TYPES[name] for name, scope in REGIONS.items())


def add_detail(record, key, row, audit):
    if in_scope(record["country_iso3"], record["facility_type"]):
        detail = {k: clean(row[col]) for k, col in DETAILS[key].items()}
        if record["country_iso3"] in HISTORY_REGION and key == "gcmt":
            detail["district"] = clean(row["Prefecture, District"])
            detail["locality"] = clean(row["Location"])
        if record["country_iso3"] in RUSSIA + OCEANIA and key in ("gcmt", "gist"):
            detail["parents_raw"] = clean(row["Parent Company" if key == "gcmt" else "Parent (English)"])
            if key == "gist":
                detail["parent_entity_ids_raw"] = clean(row["Parent GEM entity ID"])
                detail["owner_entity_ids_raw"] = clean(row["Owner GEM entity ID"])
        # This workbook formats a small year-like integer as a 1905 Excel date.
        # Keep the observation for review without guessing a replacement year.
        if record["id"] == "gem-giomt:P100000128558" and detail["start_date"] == "1905-07-09":
            audit["mena"]["date_review"].append({"id": record["id"], "start_date": detail["start_date"]})
            detail["start_date"] = None
        record["detail"] = detail


def link_projects(records, fields, cross, audit, scope=MENA):
    """Require explicit child IDs. Cross-border relationships need a reviewed pair."""
    unlinked = []
    for _, r in records:
        # Only the project sheet additionally contains the Falkland Islands.
        country = cross[r["Country/Area"]]
        if country not in scope:
            continue
        # A project's participants can differ from those of its component fields.
        project = {"id": r["Project ID"], "name": r["Project Name"]}
        for column, key in (("Operator", "operator"), ("Owner(s)", "owners_raw"), ("Parent(s)", "parents_raw")):
            value = (r.get(column) or "").strip()
            project[key] = value if value.lower() not in ("", "unknown", "n/a") else None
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
                pair = JOINT_LINKS.get((project["id"], uid))
                if (not pair or pair[:2] != (country, field["country_iso3"])
                        or not project["name"].endswith(pair[2])):
                    raise ValueError(f"Cross-country project link: {uid}")
                audit["cross_border_links"].append(dict(project_id=project["id"],
                    field_id=uid, project_country=country, field_country=field["country_iso3"]))
            link = dict(project, country_iso3=country) if country in HISTORY_REGION else project
            field["detail"].setdefault("projects", []).append(link)
        if missing or not ids:
            unlinked.append(dict(project, country_iso3=country, unresolved_ids=missing))
    audit["unresolved_project_links"] = unlinked


def source_date(value):
    value = clean(value)
    return int(value) if isinstance(value, str) and re.fullmatch(r"\d{4}", value) else value


def add_furnaces(cache, shards, cross, rows):
    plants = {f["id"]: f for iso in STEEL_SCOPE for f in shards.get(iso, [])
              if f["facility_type"] == "steel_plant"}
    seen = set()
    for key, tabs in FURNACES.items():
        book = workbook(key, cache)
        try:
            for tab, kind in tabs.items():
                for _, row in rows(book, tab):
                    iso = cross[row["Country/area"]]
                    if iso not in STEEL_SCOPE:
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


def pending_coverage(shards, scope):
    # Report what is on the map without implying that GEM detail was checked.
    return {iso: dict(status="gem_detail_pending", types=dict(sorted(Counter(
        f["facility_type"] for f in shards.get(iso, [])).items()))) for iso in scope}


def coverage(shards, scope=MENA):
    if any(scope == REGIONS[name] for name in GEM_PENDING):
        return pending_coverage(shards, scope)
    countries = {}
    for iso in scope:
        items = [f for f in shards.get(iso, []) if in_scope(iso, f["facility_type"])]
        if not items:
            countries[iso] = dict(status="not_covered", facilities=None)
            continue
        markers = [f for f in items if f["geo_check"] in {"ok", "offshore_ok", "near_border"}]
        missing = [f["id"] for f in items if f["geo_check"] is None]
        flagged = [f["id"] for f in items if f["geo_check"] == "mismatch"]
        countries[iso] = dict(
            status="ok", facilities=len(items),
            types=dict(sorted(Counter(f["facility_type"] for f in items).items())),
            markers=len(markers),
            missing_points=sorted(missing), mismatches=sorted(flagged),
            fields_with_project=sum(bool(f["detail"].get("projects")) for f in items))
        if iso in STEEL_SCOPE:
            countries[iso]["unit_count"] = sum(len(f["detail"].get("units", [])) for f in items)
        if iso in HISTORY_REGION:
            by_point = defaultdict(list)
            for f in markers:
                loc = f["location"]
                by_point[loc["lon"], loc["lat"]].append(f["id"])
            countries[iso]["location_accuracy"] = dict(sorted(Counter(
                f["location"]["accuracy"] for f in markers).items()))
            countries[iso]["distinct_points"] = len(by_point)
            countries[iso]["coincident_markers"] = [
                dict(lon=x, lat=y, ids=sorted(ids))
                for (x, y), ids in sorted(by_point.items()) if len(ids) > 1]
    return countries


def reported_history(sheet, cross, mines, audit, scope=SEA):
    # Each annual value has its own repeated Output Accuracy column. Converting
    # the sheet to dicts by column name would keep only the final year's flag.
    rows = iter(sheet.values)
    headers = next(rows)
    columns = []
    for i, label in enumerate(headers):
        match = re.fullmatch(r"Coal Output \(Annual, Mt\) (\d{4})", str(label))
        if match:
            year = int(match[1])
            if headers[i+1:i+3] != (f"Coal Output (Annual, Mst) {year}", "Output Accuracy"):
                raise ValueError(f"GCMT accuracy columns shifted for {year}")
            columns.append((i, year))
    if not columns or len({year for _, year in columns}) != len(columns):
        raise ValueError("Missing or duplicate GCMT history columns")
    id_col, country_col = headers.index("GEM Mine ID"), headers.index("Country")
    seen, conflicts = {}, set()
    for row in rows:
        if not any(row):
            continue
        uid = row[id_col]
        iso = cross[row[country_col]]
        if iso not in scope:
            continue
        if uid not in mines or any(cross[r["Country / Area"]] != iso for r in mines[uid]):
            raise ValueError(f"GCMT history country mismatch: {uid}")
        for col, year in columns:
            value, flag = row[col], row[col+2]
            if type(value) not in (float, int):
                continue
            if flag != "Reported":
                audit["excluded_history"].append(dict(id=uid, year=year, accuracy=flag))
                continue
            # M4638 is listed twice. Equal values count once, different values are both left out.
            if seen.setdefault((uid, year), value) != value:
                conflicts.add((uid, year))
    for uid, year in sorted(conflicts):
        audit.setdefault("conflicting_history", []).append(dict(id=uid, year=year))
    for (uid, year), value in seen.items():
        if (uid, year) not in conflicts:
            yield uid, year, value
