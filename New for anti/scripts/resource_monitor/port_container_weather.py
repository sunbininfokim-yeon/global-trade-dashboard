"""Forecast values for the ports of 자원 모니터 › 항만 › 컨테이너. No berth or crane verdict.

The bands of port_weather.py are for dry bulk terminals and are not used here: no official
wind or wave limit has been confirmed for these container terminals. Same source and grid
checks, own output file, so the bulk forecast and its scores stay as they are.
"""
from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone

import port_weather as W

OUTPUT = W.DATA / "container_weather_v1.json"
AIR = {**W.AIR, "precipitation": ("mm", 200)}
HOURS = 24 + W.MAX_AGE  # the next 24 hours, still whole when the file is MAX_AGE old
DAYS = 8                # full KST days after the collection day: +7 stays there a day later
KST = 9 * 3600
# Every location asked costs one call of the free daily allowance, so ask once each.
# No sea cell in either wave model within reach (checked 2026-12-31): never asked for waves.
RIVER = {
    "port57", "port111", "port207", "port228", "port375", "port401", "port426", "port446",
    "port481", "port517", "port901", "port1086", "port1291", "port1298", "port2020", "port2085",
    "port2283", "port2349", "port2351", "port2352",
}
# Masked in ECMWF WAM, present in Météo-France MFWAM (checked 2026-12-31): asked there only.
MFWAM_PORTS = {
    "port101", "port112", "port183", "port370", "port420", "port432", "port510", "port540",
    "port715", "port903", "port1114", "port1188", "port1216", "port1237",
}
REST_HOURS = 3  # a rerun this soon makes no calls
BATCH = 24


def ports():
    register = json.loads((W.DATA / "resource_ports_v1.json").read_text())
    known = {p["portid"]: p for c in register["countries"] for p in c["ports"]}
    listed = json.loads((W.DATA / "container_ports_v1.json").read_text())["ports"]
    return {p["portid"]: known[p["portid"]]["coordinates"] for p in listed if p["portid"] in known}


def patient(points, marine, **kw):
    """Retry a dropped connection. An HTTP error (curl 22, e.g. 429) is final: no more calls."""
    for left in (2, 1, 0):
        try:
            return W.request(points, marine, **kw)
        except RuntimeError as exc:
            if "(22)" in str(exc) or not left:
                raise
            time.sleep(1)


def fetch_all(points, marine, fetch, **kw):
    out = []
    for first in range(0, len(points), BATCH):
        out += fetch(points[first:first + BATCH], marine, **kw)
    return out


def waves(point, row):
    """Grid cell and series, or None where no sea cell is near (river ports) or it is masked."""
    try:
        cell, series = W.grid(row, point, W.SEA)
    except (KeyError, TypeError, ValueError):
        return None
    # Ice and land masks come as nulls or a zero period: missing, never a calm sea.
    series = {t: v if v[0] is not None and v[1] else [None, None] for t, v in series.items()}
    return (cell, series) if any(v[0] is not None for v in series.values()) else None


def day(series, first):
    """One KST day: highest wind, gust, wave (with its period), lowest visibility, rain sum.
    A day with a missing hour is null for that value: the gap may hide the worst hour."""
    rows = [series.get(first + h * 3600, [None] * 6) for h in range(24)]
    # Rain is the sum of the hour before each time.
    rain = [series.get(first + h * 3600, [None] * 6)[3] for h in range(1, 25)]
    top = lambda k, pick: pick(r[k] for r in rows) if all(r[k] is not None for r in rows) else None
    wave = top(4, max)
    period = next((r[5] for r in rows if r[4] == wave), None) if wave is not None else None
    return [top(0, max), top(1, max), top(2, min), round(sum(rain), 1) if None not in rain else None, wave, period]


def collect(now, previous, fetch=patient, only_new=False):
    """only_new: ask for the ports the previous file lacks and keep the rest as they are."""
    places = ports()
    kept = previous.get("ports", {}) if only_new else {}
    places = {pid: p for pid, p in places.items() if pid not in kept}
    if not places:
        return previous
    ids, points = list(places), list(places.values())
    air = fetch_all(points, False, fetch, extra=",".join(AIR))
    found = {}
    other = [pid for pid in ids if pid in MFWAM_PORTS]
    main = [pid for pid in ids if pid not in MFWAM_PORTS and pid not in RIVER]
    for group, model in ((main, {}), (other, {"model": W.MFWAM})):
        for pid, row in zip(group, fetch_all([W.SEA_POINTS.get(p, places[p]) for p in group], True, fetch, **model)):
            found[pid] = waves(places[pid], row)
    if only_new:
        # First time asked: find which model covers a port, to be written into the two lists above.
        masked = [pid for pid in main if not found[pid]]
        for pid, row in zip(masked, fetch_all([places[p] for p in masked], True, fetch, model=W.MFWAM)):
            found[pid] = waves(places[pid], row)
        other = [*other, *(pid for pid in masked if found[pid])]
        print("add to MFWAM_PORTS:", [pid for pid in masked if found[pid]])
        print("add to RIVER:", [pid for pid in masked if not found[pid]])
    start = int(now.timestamp()) // 3600 * 3600
    midnight = (start + KST) // 86400 * 86400 - KST
    out = {}
    for pid, row in zip(ids, air):
        try:
            cell, atmosphere = W.grid(row, places[pid], AIR)
            if all(atmosphere.get(start + h * 3600, [None])[0] is None for h in range(6)):
                raise ValueError("no near-term wind")
        except (KeyError, TypeError, ValueError) as exc:
            print(f"::warning::{pid}: {exc}")
            old = previous.get("ports", {}).get(pid)
            if old and old["point"] == places[pid] and 0 <= start - old["start"] < W.MAX_AGE * 3600:
                out[pid] = dict(old, fallback=True)
            continue
        sea_cell, sea_series = found.get(pid) or (None, {})
        series = {t: v + sea_series.get(t, [None, None]) for t, v in atmosphere.items()}
        out[pid] = {"point": places[pid], "start": start, "air_grid": cell, "sea_grid": sea_cell,
                    **({"waveModel": W.MFWAM} if pid in other else {}),
                    "hours": [series.get(start + h * 3600, [None] * 6) for h in range(HOURS)],
                    "days": [[midnight + d * 86400, *day(series, midnight + d * 86400)] for d in range(1, DAYS + 1)]}
    fresh = sum(not p.get("fallback") for p in out.values())
    if not fresh:
        raise ValueError("no fresh forecast, keeping the previous file")
    if kept:
        return {**previous, "fresh": previous["fresh"] + fresh, "ports": {**kept, **out}}
    return {"schema": "container_weather_v1", "collected_at": now.isoformat(), "fresh": fresh,
            "source": "Open-Meteo / NOAA GFS Global + ECMWF WAM / MeteoFrance MFWAM",
            "columns": ["wind_ms", "gust_ms", "visibility_m", "rain_mm", "wave_m", "wave_period_s"], "ports": out}


if __name__ == "__main__":
    prev = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {}
    now = datetime.now(timezone.utc)
    only_new = "--new" in sys.argv[1:]
    if not only_new and prev and (now - datetime.fromisoformat(prev["collected_at"])).total_seconds() < REST_HOURS * 3600:
        print("collected within the last hours: no request made")
        raise SystemExit(0)
    result = collect(now, prev, only_new=only_new)
    tmp = OUTPUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n")
    tmp.replace(OUTPUT)
    dry = [pid for pid, p in result["ports"].items() if not p["sea_grid"]]
    print(f"{result['fresh']}/{len(result['ports'])} fresh; no waves: {dry}")
