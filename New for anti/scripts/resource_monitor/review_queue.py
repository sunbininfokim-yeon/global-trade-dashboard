"""Human review state. A decision never edits a source location or country."""
from datetime import date, datetime
import json
import re

from fetch_gem import DATA, HERE
from regional import REGIONS

QUEUE_PATH = "audit/review_queue.json"
DECISIONS = HERE / "review/decisions.json"
ACTIONS = {"owner_ok", "shared", "relocate_request", "exclude"}


def swap_checks(invalid, records, world):
    checks = {}
    for r in invalid:
        # Only test two complete numeric fields. Do not parse a broken CSV cell as a point.
        try:
            lon, lat = float(r["Latitude"]), float(r["Longitude"])
        except (ValueError, TypeError):
            checks[r["id"]] = None
            continue
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            checks[r["id"]] = False
            continue
        iso = records[r["id"]]["country_iso3"]
        check, _ = world.check(iso, dict(lon=lon, lat=lat, setting="unknown"), 0)
        checks[r["id"]] = check == "ok"
    return checks


def decisions(rows, records, valid_codes):
    if not isinstance(rows, list):
        raise ValueError("decisions must be a list")
    result = {}
    for row in rows:
        if not isinstance(row, dict) or set(row) != {
                "id", "decision", "related_iso3", "note", "reviewer", "decided_at"}:
            raise ValueError("Invalid review fields")
        if not all(isinstance(v, str) and v.strip() for k, v in row.items() if k != "related_iso3"):
            raise ValueError("Empty review field")
        fid = row["id"]
        if fid in result or fid not in records or row["decision"] not in ACTIONS:
            raise ValueError(f"Unknown or duplicate review: {fid}")
        related = row["related_iso3"]
        if (not isinstance(related, list) or not all(isinstance(i, str) and i in valid_codes for i in related)
                or len(set(related)) != len(related) or records[fid]["country_iso3"] in related
                or (row["decision"] == "shared" and not related)):
            raise ValueError(f"Invalid related countries: {fid}")
        stamp = row["decided_at"]
        if len(stamp) == 10:
            date.fromisoformat(stamp)
        else:
            dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                raise ValueError(f"Missing review time zone: {fid}")
        result[fid] = row
    return result


def prior_reviews():
    # The committed ledger supplies first-seen dates, never approvals.
    path = DATA / QUEUE_PATH
    if not path.exists():
        return {}
    previous = json.loads(path.read_bytes())
    return {r["id"]: r for key in ("pending", "decided") for r in previous[key]}


def region_key(iso, regions):
    for name, codes in REGIONS.items():
        if iso in codes:
            return name
    if iso == "GUF":
        return "latin_america"
    if iso == "RUS":
        return "russia"
    subregion = regions[iso]
    if subregion in {"Central America", "South America", "Caribbean"}:
        return "latin_america"
    if subregion.endswith(" Africa"):
        return "africa"
    return subregion.lower().replace(" ", "_")


def assemble(records, audit, rows, previous):
    regions = audit["boundary_regions"]
    records_countries = {r["country_iso3"] for r in records.values()}
    approved = decisions(rows, records, regions.keys() | records_countries)
    mismatches = {r["id"]: r for r in audit["mismatches"]}
    invalid = {r["id"] for r in audit["invalid_coordinates"]}
    swapped = audit["swap_checks"]
    if set(swapped) != invalid or not invalid <= set(audit["missing_points"]):
        raise ValueError("Swap checks must cover exactly the invalid coordinates")
    related = {}
    queue = {"version": 1, "pending": [], "decided": []}
    for fid, f in sorted(records.items()):
        iso = f["country_iso3"]
        decision = approved.get(fid)
        mm = mismatches.get(fid)
        other = mm["map_id"] if mm else None
        links = set(f["shared_with"])
        if other in regions:
            links.add(other)
        if decision:
            links.update(decision["related_iso3"])
        related[fid] = sorted(links - {iso})
        if not mm and f["geo_check"] is not None:
            if decision:
                raise ValueError(f"Review no longer applies: {fid}")
            continue
        reason = mm["reason"] if mm else "no_point"
        if fid in invalid:
            reason = "coords_swapped_candidate" if swapped[fid] is True else "invalid_coordinates"
        prior = previous.get(fid, {})
        first = prior.get("first_seen_release", f["source"]["release"])
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", first) or first > f["source"]["release"]:
            raise ValueError(f"Invalid first release: {fid}")
        item = dict(id=fid, name=f["name"], country=iso, region=region_key(iso, regions),
                    reason=reason, first_seen_release=first, map_id=other,
                    lon=f["location"]["lon"], lat=f["location"]["lat"], related_iso3=related[fid])
        if decision:
            # Do not silently reuse an old approval on a different point or reason.
            if prior and any(item[k] != prior[k] for k in ("country", "reason", "map_id", "lon", "lat")):
                raise ValueError(f"Review evidence changed: {fid}")
            item.update({k: v for k, v in decision.items() if k not in ("id", "related_iso3")})
            queue["decided"].append(item)
        else:
            queue["pending"].append(item)
    return queue, related


def review(records, audit):
    return assemble(records, audit, json.loads(DECISIONS.read_bytes()), prior_reviews())
