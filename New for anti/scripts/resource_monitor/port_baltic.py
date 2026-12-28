"""Fintraffic Digitraffic aggregate data only, CC BY 4.0."""

import json
import re
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import timezone, datetime, timedelta
from math import atan2, cos, radians, sin, sqrt
from pathlib import Path

BASE = "https://meri.digitraffic.fi/api/"


def dt(value):
    d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not d.tzinfo:
        raise ValueError("missing timezone")
    return d.astimezone(timezone.utc)


def band(dwt):
    if not dwt:
        return "미상"
    for bound, label in [
        (40000, "4만 미만"),
        (65000, "4~6.5만"),
        (100000, "6.5~10만"),
        (150000, "10~15만"),
        (220000, "15~22만"),
    ]:
        if dwt < bound:
            return label
    return "22만 이상"


def distance(center, lon, lat):
    x, y = map(radians, center)
    a = (
        sin((radians(lat) - y) / 2) ** 2
        + cos(y) * cos(radians(lat)) * sin((radians(lon) - x) / 2) ** 2
    )
    return 12742 * atan2(sqrt(a), sqrt(max(0, 1 - a)))


def fetch(path):
    return json.loads(
        subprocess.check_output(
            [
                "curl",
                "-fsS",
                "--max-time",
                "50",
                "--compressed",
                "-H",
                "Accept-Encoding: gzip",
                "-H",
                "Digitraffic-User: resource-monitor-bulk-port-pilot",
                BASE + path,
            ]
        )
    )


def radar(calls, locations, vessels, now, points, ships, fi):
    DEST = {
        **fi,
        "RUULU": "1095",
        "RUUST": "1095",
        "USTLUGA": "1095",
        "USTLUGAPS": "1095",
    }
    seen = dt(locations["dataUpdatedTime"])
    if not timedelta(0) <= now - seen < timedelta(hours=1):
        raise ValueError("AIS too old")
    ships = dict(ships)
    for v in calls.get("portCalls", []):
        if v.get("vesselTypeCode") == 60 and v.get("imoLloyds"):
            ships.setdefault(str(v["imoLloyds"]), [None])
    metadata = {v["mmsi"]: v for v in vessels}
    fresh = {}
    for f in locations["features"]:
        v = metadata.get(f["mmsi"], {})
        imo = str(v.get("imo", 0))
        if (
            not re.fullmatch("[1-9][0-9]{6}", imo)
            or not 70 <= int(v.get("shipType") or 0) < 80
        ):
            continue
        if not 0 <= now.timestamp() - v["timestamp"] / 1000 <= 86400:
            continue
        dest = re.sub("[ ._-]", "", str(v.get("destination", "")).upper())
        if dest not in DEST:
            continue
        p = f["properties"]
        stamp = p["timestampExternal"] / 1000
        if not 0 <= now.timestamp() - stamp <= 3600:
            continue
        pid = "port" + DEST[dest]
        if pid not in points:
            continue
        km = distance(points[pid]["point"], *f["geometry"]["coordinates"])
        if km > 45:
            continue
        if imo in fresh and fresh[imo][0] >= stamp:
            continue
        nav = p.get("navStat")
        state = (
            "anchor"
            if nav == 1 and 2 <= km and p.get("sog") is not None and 0 <= p["sog"] <= 1
            else "other"
        )
        fresh[imo] = (stamp, pid, state)
    radar = {}
    for imo, (_, pid, state) in fresh.items():
        row = radar.setdefault(
            pid,
            dict(cargo=0, bulk=0, anchor=0, buckets=Counter(), unclassifiedAnchor=0),
        )
        row["cargo"] += 1
        if imo in ships:
            row["bulk"] += 1
            if state == "anchor":
                row["anchor"] += 1
                row["buckets"][band(ships[imo][0])] += 1
        elif state == "anchor":
            row["unclassifiedAnchor"] += 1

    return {pid: dict(r, at=seen.isoformat()) for pid, r in radar.items()}


def winter(payload, now, fi):
    lookup = {**fi, "RUUST": "1095"}
    at = dt(payload["lastUpdated"])
    if not timedelta(0) <= now - at < timedelta(hours=30):
        raise ValueError("winter issue expired")
    result = {}
    for feature in payload["features"]:
        p = feature["properties"]
        code = p.get("locodeList")
        if p.get("type") != "PORT" or code not in lookup:
            continue
        pid = "port" + lookup[code]
        events = []
        for key in ("restrictions", "suspensions"):
            for item in p[key]:
                start = dt(item["startTime"])
                end = dt(item["endTime"]) if item.get("endTime") else None
                if start > now + timedelta(days=7) or (
                    end and (end <= start or end < now - timedelta(hours=30))
                ):
                    continue
                if key == "restrictions":
                    kind = "ice"
                    label = item["textCompilation"]
                else:
                    kind = "closed" if item.get("portsClosed") is True else "suspension"
                    label = item.get("dueTo") or ""
                events.append(
                    dict(
                        kind=kind,
                        start=start.isoformat(),
                        end=end.isoformat() if end else None,
                        detail=label,
                    )
                )
        result[pid] = dict(at=at.isoformat(), code=code, events=events)
    return result


def collect(ports, calls, fi):
    with ThreadPoolExecutor(max_workers=3) as pool:
        ice, locations, vessels = [
            pool.submit(fetch, path)
            for path in (
                "winter-navigation/v2/locations",
                "ais/v1/locations",
                "ais/v1/vessels",
            )
        ]
        try:
            data = ice.result()
            for pid, value in winter(data, datetime.now(timezone.utc), fi).items():
                if pid in ports:
                    ports[pid]["winter"] = value
        except Exception as exc:
            print(f"::warning::winter navigation {type(exc).__name__}")
        try:
            ships = json.loads(
                Path(__file__).with_name("port_bulk_dwt.json").read_text()
            )
            for pid, value in radar(
                calls,
                locations.result(),
                vessels.result(),
                datetime.now(timezone.utc),
                ports,
                ships,
                fi,
            ).items():
                ports[pid]["radar"] = value
        except Exception as exc:
            print(f"::warning::Baltic AIS {type(exc).__name__}")
