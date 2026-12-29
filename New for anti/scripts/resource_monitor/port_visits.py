"""Normalize Fintraffic visits into the existing in-memory call format."""

from datetime import datetime, timedelta, timezone
from port_baltic import dt

# Production starts 2027-01-01 in Finland. Earlier v2 records are pilot-only.
CUTOVER = datetime(2026, 12, 31, 22, tzinfo=timezone.utc)
BULK = {"152", "1521", "1522", "1523", "1524", "1525"}


def normalize(rows, now):
    if not isinstance(rows, list) or not rows:
        raise ValueError("missing Fintraffic visits")
    latest = {}
    for r in rows:
        stamp = dt(r["updateTime"])
        if stamp > now:
            raise ValueError("future visit")
        key = r["visitId"]
        if not key:
            raise ValueError("missing visit ID")
        if key in latest and stamp == latest[key][0] and r != latest[key][1]:
            raise ValueError("ambiguous visit revision")
        if key not in latest or stamp > latest[key][0]:
            latest[key] = (stamp, r)
    issued = max(stamp for stamp, _ in latest.values())
    if now >= CUTOVER and issued < CUTOVER:
        raise ValueError("pilot feed")
    if now - issued > timedelta(hours=36):
        raise ValueError("stale visits")
    calls = []
    for stamp, r in latest.values():
        if r.get("vesselType") not in BULK or r["status"] not in (
            "Expected to Arrive",
            "Arrived",
            "Departed",
        ):
            continue
        field = {"Expected to Arrive": "eta", "Arrived": "ata", "Departed": "atd"}[
            r["status"]
        ]
        if stamp < CUTOVER and now >= CUTOVER:
            continue
        if not r.get(field) or dt(r[field]) < CUTOVER:
            continue
        if field != "eta" and dt(r[field]) > now:
            continue
        area = {
            k: r.get(k)
            for k in (
                "portAreaCode",
                "berthCode",
                "berthName",
                "eta",
                "etd",
                "ata",
                "atd",
            )
        }
        if field == "eta":
            area["ata"] = area["atd"] = None
        elif field == "ata":
            area["atd"] = None
        elif area.get("ata") and dt(area["ata"]) < CUTOVER:
            # Count a crossing departure but exclude pilot dwell from the new baseline.
            area["ata"] = None
        calls.append(
            dict(
                vesselTypeCode=60,
                imoLloyds=r.get("vesselId"),
                portToVisit=r["portOfCall"],
                portCallId=r["visitId"],
                portCallTimestamp=stamp.isoformat(),
                portAreaDetails=[area],
            )
        )
    return dict(dataUpdatedTime=issued.isoformat(), portCalls=calls, version=2)


def visits(fetch, now, days=175):
    start = max(now - timedelta(days=days), CUTOVER)
    return normalize(
        fetch(
            "port-call/v2/visits?fromDateTime=" + start.strftime("%Y-%m-%dT%H:%M:%SZ")
        ),
        now,
    )


def retain_reference(site, previous, now):
    """Freeze the last available pre-cutover summary without ETA/ETD fields."""
    site.pop("visitReference", None)
    if not CUTOVER <= now < CUTOVER + timedelta(days=168, hours=36):
        return
    old = previous.get("portnet") or {}
    prior = previous.get("visitReference")
    if not prior and old and old.get("version", 1) == 1:
        prior = {
            k: old[k] for k in ("issued", "at", "turnover", "departures56") if k in old
        }
    if (
        prior
        and prior.get("issued")
        and prior.get("at")
        and dt(prior["issued"]) <= dt(prior["at"]) < CUTOVER
    ):
        site["visitReference"] = prior
