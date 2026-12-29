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


FI = {
    "FIKTK": "597",
    "FIMTY": "698",
    "FIHMN": "448",
    "FIKOK": "586",
    "FIRAA": "1079",
    "FIOUL": "867",
    "FIRAU": "1092",
    "FIINK": "497",
    "FITOR": "1311",
    "FIUKI": "2282",
    "FIVAA": "1346",
    "FIHEL": "460",
    "FIHKO": "450",
    "FITKU": "368",
    "FIKEM": "557",
    "FIPRS": "515",
    "FIKAS": "550",
    "FINLI": "783",
}
OTHER = {
    "RUULU": "1095",
    "RULED": "1150",
    "RUVYS": "378",
    "RUVYG": "1376",
    "RUPRI": "1020",
    "SELLA": "670",
    "SEGVX": "379",
    "SEOXE": "868",
    "SESKE": "1205",
}
# Winter Navigation codes differ from the AIS destinations at these two ports.
WINTER = {**OTHER, "RUUST": "1095", "RUSTP": "1150"}
ALIASES = {
    "RUUST": "RUULU",
    "USTLUGA": "RUULU",
    "USTLUGAPS": "RUULU",
    "RUSTP": "RULED",
    "STPETERSBURG": "RULED",
    "SAINTPETERSBURG": "RULED",
    "STPETERSBURGRUSSIA": "RULED",
    "VYBORG": "RUVYG",
    "VYSOTSK": "RUVYS",
    "HELSINKI": "FIHEL",
    "HANKO": "FIHKO",
    "TURKU": "FITKU",
    "KEMI": "FIKEM",
    "NAANTALI": "FINLI",
    "PIETARSAARI": "FIPRS",
    "JAKOBSTAD": "FIPRS",
    "KASKINEN": "FIKAS",
    "KOTKA": "FIKTK",
    "KOKKOLA": "FIKOK",
    "RAAHE": "FIRAA",
    "OULU": "FIOUL",
    "RAUMA": "FIRAU",
    "HAMINA": "FIHMN",
    "MANTYLUOTO": "FIMTY",
    "INKOO": "FIINK",
    "TORNIO": "FITOR",
    "VAASA": "FIVAA",
    "UUSIKAUPUNKI": "FIUKI",
    "FIRAAROADS": "FIRAA",
    "LULEA": "SELLA",
    "LULEÅ": "SELLA",
    "GAVLE": "SEGVX",
    "GÄVLE": "SEGVX",
    "OXELOSUND": "SEOXE",
    "OXELÖSUND": "SEOXE",
    "SKELLEFTEHAMN": "SESKE",
}


def destinations(fi):
    codes = {**fi, **OTHER}
    return {**codes, **{k: codes[v] for k, v in ALIASES.items() if v in codes}}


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
    DEST = destinations(fi)
    seen = dt(locations["dataUpdatedTime"])
    if not timedelta(0) <= now - seen < timedelta(hours=1):
        raise ValueError("AIS too old")
    if not locations["features"] or not vessels:
        raise ValueError("empty AIS feed")
    ships = dict(ships)
    other_types = json.loads(
        Path(__file__).with_name("port_other_ship_types.json").read_text()
    )
    for v in calls.get("portCalls", []):
        if v.get("vesselTypeCode") == 60 and v.get("imoLloyds"):
            ships.setdefault(str(v["imoLloyds"]), [None])
    metadata = {}
    for v in vessels:
        if v.get("timestamp", 0) > metadata.get(v["mmsi"], {}).get("timestamp", 0):
            metadata[v["mmsi"]] = v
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
        p = f["properties"]
        stamp = p["timestampExternal"] / 1000
        if not 0 <= now.timestamp() - stamp <= 3600:
            continue
        if imo in fresh and fresh[imo][0] >= stamp:
            continue
        fresh[imo] = (stamp, None, None)
        if dest not in DEST:
            continue
        pid = "port" + DEST[dest]
        if pid not in points:
            continue
        km = distance(points[pid]["point"], *f["geometry"]["coordinates"])
        if km > 45:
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
        if pid is None:
            continue
        row = radar.setdefault(
            pid,
            dict(
                cargo=0,
                bulk=0,
                anchor=0,
                buckets=Counter(),
                unclassifiedAnchor=0,
                otherAnchor=0,
            ),
        )
        row["cargo"] += 1
        if imo in other_types and imo not in ships:
            if state == "anchor":
                row["otherAnchor"] += 1
        elif imo in ships and imo not in other_types:
            row["bulk"] += 1
            if state == "anchor":
                row["anchor"] += 1
                row["buckets"][band(ships[imo][0])] += 1
        elif state == "anchor":
            row["unclassifiedAnchor"] += 1

    return {pid: dict(r, at=seen.isoformat()) for pid, r in radar.items()}


def winter(payload, now, fi):
    lookup = {**fi, **WINTER}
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


def merge_sizes(ships, sizes):
    # Static registry entries are independently verified. Leave contradictory
    # DWT unbanded and let radar handle conflicts with known non-bulk classes.
    merged = dict(ships)
    for imo, weight in sizes.items():
        if not re.fullmatch("[1-9][0-9]{6}", imo):
            continue
        existing = ships.get(imo, [None])[0]
        merged[imo] = [weight if existing in (None, weight) else None]
    return merged


def collect(ports, calls, fi, sizes=None):
    for code, pid in {**fi, **OTHER}.items():
        if "port" + pid in ports:
            ports["port" + pid]["aisSource"] = dict(code=code)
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
                merge_sizes(ships, sizes or {}),
                fi,
            ).items():
                ports[pid]["radar"] = value
            for s in ports.values():
                if "aisSource" in s:
                    s["aisSource"]["at"] = dt(
                        locations.result()["dataUpdatedTime"]
                    ).isoformat()
        except Exception as exc:
            print(f"::warning::Baltic AIS {type(exc).__name__}")
