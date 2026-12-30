"""Availability of independent inputs at the daily refresh, not a congestion score."""

import csv
import gzip
import io
import json
import subprocess
from datetime import datetime, timedelta, timezone
from port_baltic import distance

COUNTRIES = dict(
    CHN="china",
    AUS="australia",
    RUS="russian-federation",
    ZAF="south-africa",
    BRA="brazil",
    IDN="indonesia",
)
STATIONS = dict(
    port816="YWLM",
    port955="YPPD",
    port1188="ZSPD",
    port273="ZYTL",
    port1404="ZSAM",
    port779="ULMM",
    port458="YBMK",
    port398="YGLA",
    port276="YPKA",
    port391="YGEL",
    port331="YESP",
    port311="FALE",
    port948="FAPE",
    port102="WALL",
    port112="WAOO",
    port1328="SBVT",
    port506="SBSL",
    port2045="SBSC",
    port422="SBSC",
    port1150="ULLI",
)
NOAA = "https://aviationweather.gov/"


def get(path):
    return subprocess.check_output(
        ["curl", "-fsS", "--max-filesize", "6000000", "--max-time", "18", NOAA + path]
    )


def recent(now, stamp, hours):
    if not stamp:
        return False
    t = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if not t.tzinfo:
        t = t.replace(tzinfo=timezone.utc)
    return timedelta(0) <= now - t < timedelta(hours=hours)


def read_stations(ids, now, backup):
    if backup:
        data = json.loads(
            get("api/data/metar?ids=" + ",".join(sorted(ids)) + "&format=json&hours=2")
        )
    else:
        with gzip.GzipFile(
            fileobj=io.BytesIO(get("data/cache/metars.cache.csv.gz"))
        ) as f:
            data = csv.DictReader(io.StringIO(f.read(32000000).decode()))
    best = {}
    for r in data:
        code = r.get("icaoId" if backup else "station_id")
        if code not in ids:
            continue
        try:
            if backup:
                at = datetime.fromtimestamp(r["obsTime"], timezone.utc).isoformat()
                lon, lat, kt = r["lon"], r["lat"], r["wspd"]
            else:
                at = datetime.fromisoformat(
                    r["observation_time"].replace("Z", "+00:00")
                ).isoformat()
                lon, lat, kt = map(
                    float, (r["longitude"], r["latitude"], r["wind_speed_kt"])
                )
            if not recent(now, at, 2) or not (
                0 <= kt <= 200 and -180 <= lon <= 180 and -90 <= lat <= 90
            ):
                continue
            visibility = str(r.get("visib" if backup else "visibility_statute_mi", ""))
            miles = visibility.rstrip("+")
            vis = None
            if miles.replace(".", "", 1).isdigit() and 0 <= float(miles) <= 100:
                vis = round(float(miles) * 1.609344, 1)
            if code not in best or best[code]["at"] < at:
                best[code] = dict(
                    visibilityKm=vis,
                    lowerBound=visibility.endswith("+"),
                    code=code,
                    at=at,
                    lon=lon,
                    lat=lat,
                    wind=round(kt * 1852 / 3600, 1),
                    backup=backup,
                )
        except (TypeError, ValueError, KeyError, OverflowError):
            continue
    return best


def observe(ports, now):
    targets = STATIONS.keys() & ports.keys()
    found = {}
    for backup in [False, True]:
        missing = {STATIONS[k] for k in targets} - found.keys()
        if not missing:
            break
        try:
            found.update(read_stations(missing, now, backup))
        except Exception as exc:
            print(f"::warning::METAR backup={backup} {type(exc).__name__}")
    for pid in targets:
        site = ports[pid]
        site.pop("station", None)
        row = found.get(STATIONS[pid])
        if not row:
            continue
        km = distance(site["point"], row["lon"], row["lat"])
        if km > 35:
            continue
        item = dict(row, km=round(km, 1))
        obs = datetime.fromisoformat(row["at"])
        delta = int(obs.timestamp()) - site.get("start", 0)
        idx = (delta + 1800) // 3600
        if 0 <= idx < len(site["hours"]) and not site.get("fallback"):
            wind = site["hours"][idx][0]
            if wind is not None:
                item["forecast"] = wind
        site["station"] = item


def valid(data, now):
    if not data or data.get("fallback") or not recent(now, data["at"], 30):
        return False
    if data.get("day") and not recent(
        now, data["day"], 96 if data.get("kind") == "inaport" else 48
    ):
        return False
    if data.get("observed") and not recent(now, data["observed"], 30):
        return False
    if data.get("latest") and not recent(now, data["latest"], 48):
        return False
    if "windows" in data:
        return any(end > now.timestamp() for _, end, _, _ in data["windows"])
    if "events" in data:
        return any(t >= now.timestamp() for t, _, _ in data["events"])
    return True


def coverage(ports, old, now):
    summary = {}
    day = (now + timedelta(hours=9)).date()
    for pid, s in ports.items():
        if s["iso"] not in COUNTRIES:
            continue
        a = s.get("activity", {})
        report = s.get("report", {})
        radar = s.get("radar", {})
        ops = any(
            valid(s.get(k), now)
            for k in ("lineup", "movements", "regional")
            if s.get(k, {}).get("kind") != "ice"
        )
        ops = (
            ops
            or (recent(now, report.get("day"), 96) and not report.get("comparison"))
            or (recent(now, radar.get("at"), 30) and bool(radar.get("bulk")))
        )
        i = (int(now.timestamp()) - s.get("start", 0)) // 3600
        wx = (
            not s.get("fallback")
            and 0 <= i < len(s["hours"])
            and s["hours"][i][5] is not None
        )
        flow = recent(now, a.get("end"), 360) and s.get("activityCheck") in (
            "index",
            "direct",
        )
        previous = old.get(pid, {}).get("coverage", {}).get("history", [])
        history = [
            row for row in previous if str(day - timedelta(days=6)) <= row[0] < str(day)
        ]
        history.append([str(day), int(wx), int(flow), int(ops)])
        s["coverage"] = dict(history=history, station=pid in STATIONS)
        total = summary.setdefault(s["iso"], [0, 0, 0, 0, 0, 0])
        for n, v in enumerate(
            [1, wx, flow, ops, pid in STATIONS, bool(s.get("station"))]
        ):
            total[n] += int(v)
    return summary
