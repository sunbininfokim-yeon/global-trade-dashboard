"""Hourly, forecast-only disruption screen for dry bulk terminals. See PORT_WEATHER.md."""
from __future__ import annotations

import json
import math
import port_evidence
import port_context
from port_limits_weather import LOCAL, assess
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

DATA = Path(__file__).resolve().parents[2] / "public/data"
OUTPUT = DATA / "port_weather_v1.json"
MAX_AGE = 30
# Preserve the full 24 h starting seven days ahead even before the next daily refresh.
HOURS = 8 * 24 + MAX_AGE
MAX_GRID_KM = 35
# Reviewed coastal approaches only. River ports must not inherit an offshore grid.
MFWAM_PORTS = {"port1188", "port432", "port540", "port1114", "port112", "port368"}
MFWAM = "meteofrance_wave"
# Coastal WAM cells with no wave data. Use verified nearby sea grid centres
# (lon, lat) only for waves. Check returned distance against the actual port.
SEA_POINTS = {
    "port833": (37.8, 44.60457),
    "port398": (151.36363, -23.79613),
    "port1350": (-123.23076, 49.17399),
    "port506": (-44.38748, -2.49561),
}
# PortWatch ID -> shipping lane and specific monitored port (not its entire cluster).
SITES = {
    "port1374": ("RUS_PAC", "보스토치니"),
    "port187": ("RUS_VAN", "바니노"),
    "port833": ("RUS_BLK", "노보로시스크"),
    "port816": ("AUS_NEW", "뉴캐슬"),
    "port458": ("AUS_HAY", "헤이포인트"),
    "port398": ("AUS_GLA", "글래드스톤"),
    "port0": ("AUS_ABB", "애벗포인트"),
    "port1099": ("ZAF_RB", "리처즈베이"),
    "port2294": ("IDN_KAL", "부나티"),
    "port1270": ("IDN_TJB", "탄중상가타"),
    "port102": ("IDN_BPN", "발릭파판"),
    "port1054": ("COL_NUE", "푸에르토누에보"),
    "port1027": ("COL", "푸에르토볼리바르"),
    "port784": ("MOZ_NAC", "나칼라"),
    "port1350": ("CAN_W", "밴쿠버"),
    "port826": ("USA_E", "노퍽"),
    "port955": ("AUS_PHE", "포트헤들랜드"),
    "port981": ("AUS_WAL", "월컷"),
    "port276": ("AUS_DAM", "댐피어"),
    "port1328": ("BRA_TUB", "투바랑"),
    "port506": ("BRA_ITQ", "이타키"),
    "port2045": ("BRA_SEP", "이타과이"),
    "port166": ("BRA_ACU", "아수"),
    "port1133": ("ZAF_SAL", "살다냐베이"),
    "port1181": ("CAN_E", "셉틸"),
    "port91": ("PER_SNI", "산니콜라스"),
}
AIR = {"wind_speed_10m": ("m/s", 130), "wind_gusts_10m": ("m/s", 180), "visibility": ("m", 200000)}
SEA = {"wave_height": ("m", 35), "wave_period": ("s", 40)}


def levels(pid, wind, gust, visibility, height, period):
    """0 low, 1 watch, 2 difficult, 3 severe. None means insufficient coverage.
    Local comparisons are distinct from heuristic bands. Never issue a clearance.
    """
    def band(v, cuts):
        return sum(v >= cut for cut in cuts)

    local = pid == "port1374"
    limits = []
    if local:
        if wind is not None and wind > 14:
            limits.append("berth_wind")
        if visibility is not None and visibility < 926:
            limits.append("berth_visibility")
        if wind is not None and wind > 15:
            limits.append("load_wind")
    if wind is None or gust is None:
        return None, None, limits
    if wind >= 8:
        limits.append("wind")
    if gust >= 12:
        limits.append("gust")
    air = max(band(wind, (8, 11, 17.2)), band(gust, (12, 17, 24)))
    cargo = 3 if "load_wind" in limits else air
    # A zero period (e.g. a masked or ice-covered cell) cannot support a low-risk score.
    if visibility is None or height is None or not period:
        return None, cargo, limits
    if visibility < 5000:
        limits.append("fog")
    if height >= 1.25:
        limits.append("wave")
    sea = band(height, (1.25, 2.5, 4))
    # Long-period energy at the approach is a watch factor, not measured berth motion.
    if height >= 1 and period >= 10:
        limits.append("period")
        sea = max(sea, 2 if height >= 1.5 else 1)
    fog = sum(visibility < cut for cut in (5000, 2000, 1000))
    berth = max(air, sea, fog)
    if air >= 1 and sea >= 1:
        berth = max(2, berth)
    if "berth_wind" in limits or "berth_visibility" in limits:
        berth = 3
    return berth, cargo, limits


def sites():
    register = json.loads((DATA / "resource_ports_v1.json").read_text())
    ports = {p["portid"]: (c["iso3"], p) for c in register["countries"] for p in c["ports"]}
    lanes = {p["id"]: p for p in json.loads((DATA / "bulk_lanes_v1.json").read_text())["ports"]}
    out = {}
    roster = json.loads(Path(__file__).with_name("port_sites.json").read_text())
    for pid, (country, label) in roster.items():
        iso, port = ports[pid]
        if iso != country:
            raise ValueError(f"Country mismatch {pid}")
        out[pid] = dict(iso=iso, name=label, lane=None, point=port["coordinates"],
                        groups=port.get("industries", []))
    for pid, (lane, label) in SITES.items():
        iso, port = ports[pid]
        members = lanes[lane].get("portwatch", {}).get("dry_bulk", [])
        if lanes[lane]["iso3"] != iso or (members and port["name"] not in members):
            raise ValueError(f"{pid} no longer matches {lane}")
        out[pid].update(name=label, lane="lane:"+lane)
    return out


def request(points, marine, *, history=None, extra=None, model=None):
    prefix = "marine-api" if marine else "api"
    path = "marine" if marine else "forecast"
    params = {"latitude": ",".join(str(p[1]) for p in points),
              "longitude": ",".join(str(p[0]) for p in points),
              "hourly": ",".join(SEA if marine else AIR),
              "models": (model or "ecmwf_wam") if marine else "gfs_global", "timeformat": "unixtime",
              "cell_selection": "sea" if marine else "nearest", "forecast_hours": HOURS + 2, "past_hours": 1}
    if history:
        params.pop("past_hours")
        params.pop("forecast_hours")
        params.update(past_days=28,forecast_days=1,hourly=history)
    if extra:
        params["hourly"]=extra
        if marine:
            params.pop("models")
    if not marine:
        params["wind_speed_unit"] = "ms"
    key = os.getenv("OPEN_METEO_API_KEY")
    if key:
        prefix = "customer-" + prefix
        params["apikey"] = key
    url = f"https://{prefix}.open-meteo.com/v1/{path}?" + urlencode(params)
    # Pass URL on stdin so a customer key is absent from logs and process arguments.
    result = subprocess.run(["curl", "-fsS", "--max-time", "24", "--retry", "1", "--config", "-"],
                            input=f'url = "{url}"\n', text=True, stdout=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError(f"{path} request failed ({result.returncode})")
    payload = json.loads(result.stdout)
    rows = payload if isinstance(payload, list) else [payload]
    by_id = {r.get("location_id", 0): r for r in rows}
    if len(rows) != len(points) or set(by_id) != set(range(len(points))):
        raise ValueError("unexpected location IDs")
    return [by_id[i] for i in range(len(points))]


def grid(row, point, fields):
    lon, lat = point
    x, y = row["longitude"], row["latitude"]
    a = math.sin(math.radians(y-lat)/2)**2 + math.cos(math.radians(lat))*math.cos(math.radians(y))*math.sin(math.radians(x-lon)/2)**2
    km = 12742 * math.asin(math.sqrt(a))
    if row["utc_offset_seconds"] != 0 or not km <= MAX_GRID_KM:
        raise ValueError(f"invalid forecast grid ({km:.1f} km)")
    hourly = row["hourly"]
    times = hourly["time"]
    if len(set(times)) != len(times) or any(type(t) is not int or t % 3600 for t in times):
        raise ValueError("invalid timestamps")
    for key, (unit, _) in fields.items():
        if row["hourly_units"][key] != unit or len(hourly[key]) != len(times):
            raise ValueError(f"invalid {key} units or length")
    def valid(field, value, cap):
        low = -cap if field in ("temperature_2m","sea_level_height_msl") else 0
        return value if type(value) in (int, float) and low <= value <= cap else None
    return [round(x, 5), round(y, 5), round(km, 1)], {
        t: [valid(k, hourly[k][i], fields[k][1]) for k in fields] for i, t in enumerate(times)}


def fill_coastal(ports, sea, start, fetch):
    # Keep one wave model per port and forecast cycle. Do not fill hourly gaps
    # individually or turn masked ice cells into zero-wave observations.
    def useful(row, point):
        try:
            cell, series = grid(row, point, SEA)
        except (KeyError, TypeError, ValueError):
            return False
        return cell[2] <= 20 and all(
            t in series and series[t][0] is not None and series[t][1]
            for t in range(start, start + 6 * 3600, 3600)
        )

    pending = []
    for i, (pid, site) in enumerate(ports.items()):
        if pid not in MFWAM_PORTS:
            continue
        try:
            _, existing = grid(sea[i], site["point"], SEA)
        except (KeyError, TypeError, ValueError):
            continue
        if all(existing.get(t) == [None, None] for t in range(start, start + 6 * 3600, 3600)):
            pending.append((i, site))
    if not pending:
        return
    try:
        rows = fetch([s["point"] for _, s in pending], True, model=MFWAM)
        if len(rows) != len(pending):
            raise ValueError("incomplete alternate grid")
        for (i, site), row in zip(pending, rows):
            if useful(row, site["point"]):
                sea[i] = row
                site["waveModel"] = MFWAM
    except (KeyError, ValueError, TypeError, OSError, RuntimeError) as exc:
        print(f"::warning::coastal wave fallback unavailable ({type(exc).__name__})")


def collect(now, previous, fetch=request):
    ports = sites()
    points = [p["point"] for p in ports.values()]
    sea_points = [SEA_POINTS.get(pid, p["point"]) for pid, p in ports.items()]
    air, sea = [], []
    def batch(first):
        chunk = points[first:first+24]
        try:
            a = fetch(chunk, False)
            b = fetch(sea_points[first:first+24], True)
            if len(a) != len(chunk) or len(b) != len(chunk):
                raise ValueError("Missing forecast rows")
        except (KeyError, ValueError, OSError, RuntimeError, TypeError) as exc:
            print(f"::warning::forecast batch {first} unavailable ({type(exc).__name__})")
            a = b = [{}] * len(chunk)
        return a,b
    with ThreadPoolExecutor(max_workers=3) as pool:
        for a,b in pool.map(batch, range(0,len(points),24)):
            air.extend(a)
            sea.extend(b)
    start = int(now.timestamp()) // 3600 * 3600
    fill_coastal(ports, sea, start, fetch)
    fresh = 0
    for (pid, site), a, s in zip(ports.items(), air, sea):
        try:
            ag, atm = grid(a, site["point"], AIR)
            sg, ocean = grid(s, site["point"], SEA)
            hours = []
            if pid in LOCAL:
                title, note, url, rules = LOCAL[pid]
                site["limits"] = dict(title=title, note=note, url=url, rules=[r[:2] for r in rules])
            for t in range(start, start + HOURS * 3600, 3600):
                values = atm.get(t, [None]*3) + ocean.get(t, [None]*2)
                berth, cargo, flags = levels(pid, *values)
                local = [assess(rule, values) for _, _, rule in LOCAL[pid][3]] if pid in LOCAL else []
                if berth is not None and local:
                    berth = max([berth] + [x for x in local if x is not None])
                hours.append([*values, berth, cargo, flags] + ([local] if local else []))
            if not any(h[6] is not None for h in hours[:6]):
                raise ValueError("no near-term wind forecast")
            if not any(h[5] is not None for h in hours[:6]):
                print(f"::warning::{pid} {site['name']}: no valid near-term berthing score")
            site.update(start=start, air_grid=ag, sea_grid=sg, hours=hours)
            fresh += 1
        except (KeyError, ValueError, TypeError) as exc:
            print(f"::warning::{pid} {site['name']}: {exc}")
            old = previous.get("ports", {}).get(pid, {})
            if (old.get("point") == site["point"] and old.get("lane") == site["lane"]
                    and 0 <= start - old.get("start", 0) < MAX_AGE * 3600):
                ports[pid] = dict(old, iso=site.get("iso"), fallback=True)
            else:
                site["hours"] = []
    if not any(not p.get("fallback") and any(h[5] is not None for h in p["hours"][:6]) for p in ports.values()):
        raise ValueError("no paired forecasts, keeping previous file")
    for day in (3, 5, 7):
        n = sum(len(p["hours"]) > day*24 and p["hours"][day*24][5] is not None
                for p in ports.values() if not p.get("fallback"))
        print(f"D+{day}: {n}/{len(ports)} fresh berthing forecasts")
    return {"schema": "port_weather_v1", "collected_at": now.isoformat(), "fresh": fresh,
            "source": "Open-Meteo / NOAA GFS Global + ECMWF WAM / MeteoFrance MFWAM", "ports": ports}


if __name__ == "__main__":
    prev = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {}
    now = datetime.now(timezone.utc)
    try:
        result = collect(now, prev)
    except ValueError as exc:
        if str(exc) != "no paired forecasts, keeping previous file" or not prev:
            raise
        print("::warning::No fresh paired forecast. Retaining original forecast times.")
        result = dict(prev, fresh=0, ports={pid: dict(s, fallback=True)
                                           for pid,s in prev["ports"].items()})
    result["checked_at"] = now.isoformat()
    port_context.enrich(result, prev, now, request, grid, SEA_POINTS)
    port_evidence.enrich(result, prev, now)
    port_evidence.audit(result, now)
    tmp = OUTPUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n")
    tmp.replace(OUTPUT)
    print(f"{result['fresh']}/{len(result['ports'])} fresh")
    for pid, site in result["ports"].items():
        print(pid, site['name'], site.get('activity', {}).get('end'), bool(site.get('portnet')))
