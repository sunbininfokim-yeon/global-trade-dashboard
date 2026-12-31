"""Oceania coverage, refinery identity checks and pointers to independent series."""
import csv
from io import StringIO
import json

from fetch_gem import DATA, SOURCES, verify
from regional import OCEANIA
from site_fixes import COUNTRY_OK

OUTPUT = "oceania_supply.json"
RIG_KEYS = {"AUS": "Australia", "NZL": "New Zealand", "PNG": "Papua New Guinea"}
OWNER_KEY = "ct_refinery_equity"
REFINERIES = {
    "ct:3143731": ("AUS", "BP Kwinana Refinery"),
    "ct:3143732": ("AUS", "ExxonMobil Altona Refinery"),
    "ct:3143733": ("AUS", "Viva Geelong Refinery"),
    "ct:3143734": ("AUS", "Ampol Lytton Refinery"),
    "ct:3143735": ("AUS", "BP Bulwer Island Refinery"),
    "ct:3144037": ("NZL", "New Zealand Refining Company Marsden Point Refinery"),
    "ct:3144050": ("PNG", "Puma Energy Port Moresby Refinery"),
}


def refinery_owners(cache, shards):
    # The global export already pinned for Latin America covers Oceania too.
    raw = (cache / SOURCES[OWNER_KEY]["public_file"]).read_bytes()
    verify(OWNER_KEY, raw)
    rows = {key: {} for key in REFINERIES}
    for n, row in enumerate(csv.DictReader(StringIO(raw.decode("utf-8-sig"))), 2):
        key = "ct:" + row["source_id"]
        if key not in rows and row["iso3_country"] not in OCEANIA:
            continue
        path = row["ownership_path"]
        if (REFINERIES.get(key) != (row["iso3_country"], row["source_name"])
                or row["source_subsector"] != "oil-and-gas-refining" or row["overall_share_percent"]
                or (path and not path.endswith(" [unknown %]"))):
            raise ValueError(("Review Oceania refinery", n))
        name = row["immediate_source_owner"].strip()
        uid = row["immediate_source_owner_entity_id"].strip()
        if not name and not uid and not path:
            continue
        if not name or not uid or not path:
            raise ValueError(("Incomplete refinery owner", n))
        rows[key].setdefault((uid, name), []).append(n)
    for iso in OCEANIA:
        for f in shards.get(iso, []):
            if f["facility_type"] != "oil_refinery":
                continue
            owners = rows.pop(f["id"])
            if len(owners) != 1 or REFINERIES[f["id"]] != (iso, f["name"]):
                raise ValueError(("Review immediate owner", f["id"]))
            (uid, name), numbers = next(iter(owners.items()))
            f["owners"] = [dict(name=name, source_id=uid, share_pct=None)]
            f["detail"] = dict(owner_source_key=OWNER_KEY, owner_as_of=None, owner_rows=numbers,
                               owner_basis="immediate_source_owner")
    if rows:
        raise ValueError("Missing Oceania refineries")


def check_rigs(data, cross):
    for iso, name in RIG_KEYS.items():
        months = [r["period"] for r in data["by_country"][name]]
        types = data["by_country_drill_for"][name]
        if (cross[name] != iso or not months or months != sorted(set(months))
                or any(len(types[t]) != len(months) for t in ("gas", "oil", "misc"))):
            raise ValueError(("Oceania rig series", name))


def coverage(shards):
    result = {}
    for iso in OCEANIA:
        facilities = shards.get(iso, [])
        held = sorted(f["id"] for f in facilities if f["geo_check"] in ("mismatch", None))
        result[iso] = dict(rig_key=RIG_KEYS.get(iso), facilities=len(facilities) or None,
                           status="ok" if facilities else "not_covered", held=held,
                           refinery_ids=sorted(f["id"] for f in facilities if f["facility_type"] == "oil_refinery"))
    return dict(schema="oceania-supply-v1", countries=result)


def offshore_conflicts(shards):
    """Points nearer another country, with the EEZ evidence kept for those site_fixes.py has settled."""
    return {f["id"]: f for iso in OCEANIA for f in shards.get(iso, [])
            if (f["geo_check"] == "mismatch" or f["id"] in COUNTRY_OK) and f["location"]["setting"] == "offshore"}


def build(cache, shards):
    from africa_wells import ocean
    from shapely import Point
    path = cache / SOURCES["oceania_eez"]["public_file"]
    verify("oceania_eez", path.read_bytes())
    tree, metadata = ocean(path, minimum=17)
    result = coverage(shards)
    review = {}
    for key, site in offshore_conflicts(shards).items():
        loc = site["location"]
        hits = tree.query(Point(loc["lon"], loc["lat"]), predicate="intersects")
        if len(hits) != 1:
            raise ValueError(("Review overlapping or missing marine region", key))
        zone = metadata[hits[0]]
        if zone["pol_type"] != "200NM" or not zone["iso_ter1"] or zone["iso_ter2"] or zone.get("iso_ter3"):
            raise ValueError(("Review maritime claim", key))
        review[key] = dict(source_key="oceania_eez", mrgid=zone["mrgid"], territory=zone["iso_ter1"],
                           sole_match=zone["iso_ter1"] == site["country_iso3"])
    result["offshore_review"] = review
    return result


def validate(doc, shards, cross):
    check_rigs(json.loads((DATA.parent / "rig_count_v1.json").read_bytes()), cross)
    review = doc["offshore_review"]
    conflicts = offshore_conflicts(shards)
    if review.keys() != conflicts.keys():
        raise ValueError("Incomplete Oceania offshore review")
    for key, item in review.items():
        if (item["source_key"] != "oceania_eez" or {8323: "AUS", 8492: "IDN"}.get(item["mrgid"]) != item["territory"]
                or item["sole_match"] is not (item["territory"] == conflicts[key]["country_iso3"])):
            raise ValueError("Review Oceania EEZ evidence")
    if dict(coverage(shards), offshore_review=review) != doc:
        raise ValueError("Oceania coverage")
    seen = set()
    records = set()
    for iso in OCEANIA:
        for f in shards.get(iso, []):
            if f["facility_type"] != "oil_refinery":
                continue
            detail = f["detail"]
            numbers = detail["owner_rows"]
            if (REFINERIES.get(f["id"]) != (iso, f["name"]) or detail["owner_source_key"] != OWNER_KEY
                    or detail["owner_as_of"] is not None or detail["owner_basis"] != "immediate_source_owner"
                    or len(f["owners"] or []) != 1 or f["owners"][0]["share_pct"] is not None
                    or not f["owners"][0]["source_id"] or not numbers or numbers != sorted(set(numbers))
                    or any(type(n) is not int or n < 2 or n in records for n in numbers)):
                raise ValueError(("Oceania refinery owner", f["id"]))
            seen.add(f["id"])
            records.update(numbers)
    if seen != REFINERIES.keys():
        raise ValueError("Oceania refinery coverage")
