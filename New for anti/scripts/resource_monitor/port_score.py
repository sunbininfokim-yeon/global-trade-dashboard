"""How often the port forecasts came true. Runs after port_weather.py, on its output.

Three separate questions, never added together:

* ``wind``   the forecast wind 1, 3, 5 and 7 days ahead against the wind the nearest
  weather station measured (METAR, 20 ports, one reading a day);
* ``stage``  the berthing colour 3, 5 and 7 days ahead, as the worst hour of a 24 h
  window, against the forecast issued on the day itself. No port publishes hourly
  waves, so this says how far the forecast moved, not what the sea did;
* ``calls``  whether fewer dry bulk ships called on rough days (IMF PortWatch).

A forecast is frozen when it is issued and never filled in later. Forecasts from a
failed collection are not scored.

Run: ``python port_score.py``. A lost state file restarts the count.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE.parents[1] / "public/data"
WEATHER = DATA / "port_weather_v1.json"
OUTPUT = DATA / "port_score_v1.json"
STATE = HERE / "port_score_state.json"  # frozen forecasts and pairs; the page does not need them
LEADS = (1, 3, 5, 7)
STAGE_LEADS = (3, 5, 7)  # the windows port_evidence.capture freezes
WIND = (8, 11, 17.2)  # the wind part of port_weather.levels
KEEP = 90
MATCH_HOURS = 6  # the later issue may start this much before or after the target
ROUGH = 12  # hours of "어려움" or worse that make a rough day
FULL_DAY = 20  # hours needed before a UTC day counts as covered


def band(wind):
    return sum(wind >= cut for cut in WIND)


def stamp(text):
    return int(datetime.fromisoformat(text).timestamp())


def utc_day(ts):
    return datetime.fromtimestamp(ts, timezone.utc).date().isoformat()


def usable(site):
    return bool(site.get("hours")) and not site.get("fallback")


def freeze(state, ports, now):
    """Keep the winds of the first issue of each UTC day, 12 h either side of each lead."""
    ts = int(now.timestamp())
    today = utc_day(ts)
    for pid, site in ports.items():
        if not usable(site) or not site.get("station"):
            continue
        rows = state.setdefault(pid, [])
        if any(r[0] == today for r in rows):
            continue
        winds = [[h[0] for h in site["hours"][24 * d - 12:24 * d + 12]] for d in LEADS]
        rows.append([today, site["start"], round(site["station"]["wind"], 1), winds])
    oldest = ts - (LEADS[-1] + 2) * 86400
    for pid in list(state):
        state[pid] = [r for r in state[pid] if r[1] >= oldest]
        if not state[pid]:
            del state[pid]


def score_wind(pairs, state, ports, now):
    """One reading per port and UTC day, compared with each frozen lead."""
    cutoff = (now.date() - timedelta(days=KEEP)).isoformat()
    for pid, site in ports.items():
        reading = site.get("station")
        if not reading or reading.get("wind") is None:
            continue
        at = stamp(reading["at"])
        day = utc_day(at)
        for _, start, first, winds in state.get(pid, []):
            offset = (at - start + 1800) // 3600
            for lead, values in zip(LEADS, winds):
                i = offset - (24 * lead - 12)
                if not 0 <= i < len(values) or values[i] is None:
                    continue
                done = pairs.setdefault(pid, {}).setdefault(str(lead), [])
                if all(r[0] != day for r in done):
                    done.append([day, values[i], round(reading["wind"], 1), first])
    for pid, by in pairs.items():
        for lead in by:
            by[lead] = [r for r in by[lead] if r[0] >= cutoff]


def rates(rows):
    """rows: (forecast level, actual level, level if nothing changed). Alarm is >= at."""
    def alarms(at):
        return dict(events=sum(a >= at for _, a, _ in rows),
                    hits=sum(f >= at and a >= at for f, a, _ in rows),
                    false=sum(f >= at > a for f, a, _ in rows),
                    keep=sum(k >= at and a >= at for _, a, k in rows))
    return dict(n=len(rows), same=sum(f == a for f, a, _ in rows),
                sameKeep=sum(k == a for _, a, k in rows), alarms=alarms)


def wind_result(pairs):
    out = []
    for lead in LEADS:
        rows = [r for by in pairs.values() for r in by.get(str(lead), [])]
        if not rows:
            continue
        s = rates([(band(f), band(o), band(k)) for _, f, o, k in rows])
        out.append(dict(lead=lead, n=s["n"], days=len({r[0] for r in rows}),
                        error=round(sum(abs(f - o) for _, f, o, _ in rows) / len(rows), 2),
                        errorKeep=round(sum(abs(k - o) for _, _, o, k in rows) / len(rows), 2),
                        same=s["same"], sameKeep=s["sameKeep"], **s["alarms"](1)))
    return out


def stage_rows(issues):
    """Pair each frozen window with the issue that starts closest to it."""
    out = {d: [] for d in STAGE_LEADS}
    for _, base, today, *later in issues:
        for lead, window in zip(STAGE_LEADS, later):
            target = base + lead * 86400
            near = min(issues, key=lambda r: abs(r[1] - target))
            if not today or not window or not near[2] or abs(near[1] - target) > MATCH_HOURS * 3600:
                continue
            out[lead].append((window[0], near[2][0], today[0]))
    return out


def stage_result(sites):
    merged = {d: [] for d in STAGE_LEADS}
    for issues in sites:
        for lead, rows in stage_rows(issues).items():
            merged[lead] += rows
    out = []
    for lead, rows in merged.items():
        if rows:
            s = rates(rows)
            out.append(dict(lead=lead, n=s["n"], same=s["same"], sameKeep=s["sameKeep"], **s["alarms"](2)))
    return out


def day_weather(start, hours, today):
    """{UTC day: hours at level 2 or worse}, for days the run covers almost whole."""
    days = {}
    for i, level in enumerate(hours):
        days.setdefault(utc_day(start + i * 3600), []).append(level)
    limit = (date.fromisoformat(today) + timedelta(days=1)).isoformat()
    return {d: sum(v >= 2 for v in seen) for d, levels in days.items() if d <= limit
            for seen in [[v for v in levels if v is not None]] if len(seen) >= FULL_DAY}


def update_calls(log, ports, now):
    """Rough hours and dry bulk calls by UTC day. Calls arrive one to two weeks late."""
    today = now.date().isoformat()
    cutoff = (now.date() - timedelta(days=KEEP)).isoformat()
    for pid, site in ports.items():
        row = log.setdefault(pid, dict(rough={}, calls={}))
        if usable(site):
            row["rough"].update(day_weather(site["start"], [h[5] for h in site["hours"]], today))
        activity = site.get("activity") or {}
        if activity.get("daily"):
            end = date.fromisoformat(activity["end"])
            counts = activity["daily"]
            row["calls"].update({(end - timedelta(days=len(counts) - 1 - i)).isoformat(): n for i, n in enumerate(counts)})
        for key in row:
            row[key] = {d: v for d, v in sorted(row[key].items()) if d >= cutoff}


def calls_result(log):
    """Calls on rough and partly rough days against the same port's calm days."""
    groups = {"rough": [0, 0, 0.0], "partly": [0, 0, 0.0]}
    calm_days, ports, through = 0, 0, None
    for row in log.values():
        days = [d for d in row["rough"] if d in row["calls"]]
        calm = [row["calls"][d] for d in days if row["rough"][d] == 0]
        if len(calm) < 7 or not sum(calm):
            continue
        ports += 1
        calm_days += len(calm)
        usual = sum(calm) / len(calm)
        through = max([through or "", *days])
        for d in days:
            if row["rough"][d]:
                g = groups["rough" if row["rough"][d] >= ROUGH else "partly"]
                g[0] += 1
                g[1] += row["calls"][d]
                g[2] += usual
    return dict(ports=ports, calmDays=calm_days, through=through, roughHours=ROUGH,
                **{k: dict(days=n, calls=calls, usual=round(usual, 1)) for k, (n, calls, usual) in groups.items()})


def queue_result(ports):
    """The congestion scores port_queue already keeps, plus its replay of past reports."""
    out = []
    for pid, site in ports.items():
        queue = site.get("queue") or {}
        replay = (site.get("report") or {}).get("replay") or []
        windows = queue.get("auditWindows") or []
        if not replay and not any(w.get("graded") for w in windows):
            continue
        out.append(dict(portid=pid, name=site["name"], scope=queue.get("scope"),
                        next=min((w["nextTarget"] for w in windows if w.get("nextTarget")), default=None),
                        replay=[{k: r[k] for k in ("day", "n", "mae", "baseline", "hits")} for r in replay],
                        live=[dict(lead=m["h"], n=m["n"], error=m["mae"], errorKeep=m["baseline"], graded=m["graded"], same=m["hits"])
                              for m in queue.get("metrics") or []]))
    return out


def build(weather_file, state, now):
    """Results for the page. ``state`` is updated in place."""
    ports = weather_file["ports"]
    frozen, pairs, log = (state.setdefault(k, {}) for k in ("frozen", "wind", "calls"))
    score_wind(pairs, frozen, ports, now)
    freeze(frozen, ports, now)
    update_calls(log, ports, now)
    for part in (frozen, pairs, log):
        for pid in part.keys() - ports.keys():
            del part[pid]
    first = min((r[0] for s in ports.values() for r in s.get("issues", [])), default=None)
    by_port = {}
    for pid, site in ports.items():
        own = dict(wind=wind_result({pid: pairs.get(pid, {})}), stage=stage_result([site.get("issues", [])]))
        if any(own.values()):
            by_port[pid] = own
    return dict(schema="port_score_v1", checked_at=now.isoformat(), since=utc_day(first) if first else None,
                stations=sum(bool(s.get("station")) for s in ports.values()),
                wind=wind_result(pairs), stage=stage_result(s.get("issues", []) for s in ports.values()),
                calls=calls_result(log), queue=queue_result(ports), ports=by_port)


def save(data, path):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n")
    tmp.replace(path)


def main():
    weather_file = json.loads(WEATHER.read_text())
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    now = datetime.fromisoformat(weather_file["checked_at"])
    save(build(weather_file, state, now), OUTPUT)
    save(state, STATE)
    result = json.loads(OUTPUT.read_text())
    print("wind", result["wind"])
    print("stage", result["stage"])
    print("calls", result["calls"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
