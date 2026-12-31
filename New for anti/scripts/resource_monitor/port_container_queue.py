"""Congestion and arrivals of the ports of 자원 모니터 › 항만 › 컨테이너.

Two things kept apart:
- queue: container ships waiting for a berth, from an official count. Graded with the rule of
  port_queue.thresholds against the port's own past year. Few ports publish one.
- arrivals: container ship calls of the last seven days against the eight weeks before (IMF
  PortWatch). It is not congestion: against the official queue of Los Angeles-Long Beach and
  Savannah its rank correlation was 0.06 and 0.06 from 2023 on (192 weeks, checked 2026-12-31).

`--seed` also rebuilds the past daily counts of Brisbane from the QSHIPS movement lists.
"""
from __future__ import annotations

import csv
import json
import re
import subprocess
import sys
import tempfile
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from urllib.parse import urlencode

import port_queensland as Q
from port_evidence import INDEX
from port_queue import level, thresholds

DATA = Path(__file__).resolve().parents[2] / "public/data"
OUTPUT = DATA / "container_queue_v1.json"
FLOW = "-daily-port-activity-data-and-shipment-estimates"

BTS = "https://data.bts.gov/resource/y5ut-ibwt.json"
BTS_PAGE = "https://data.bts.gov/d/y5ut-ibwt"
BTS_NAME = "Number of Containerships Awaiting Berths at all U.S. Ports"
US = {"LA-LB": "port664", "Savannah": "port1170"}

BRISBANE = "port174"
# Where ships for the port of Brisbane wait: Moreton Bay and its approaches.
WAIT = re.compile(r"(Point Cartwright|Tangalooma|Mooloolaba|Bribie Island|Shark Spit)( Anchorage)?|Drift Point Cartwright")
BOX = "CONTAINER SHIP"
WEEKLY, DAILY = 52, 95


def curl(url, path=None, seconds=90):
    """A dropped connection is retried; an HTTP error is not."""
    for left in (3, 2, 1, 0):
        done = subprocess.run(["curl", "-fsSL", "--compressed", "--max-time", str(seconds), *(["-o", str(path)] if path else []), url], stdout=None if path else subprocess.PIPE)
        if not done.returncode:
            return done.stdout
        if done.returncode == 22 or not left:
            raise RuntimeError(f"curl {done.returncode}")
        time.sleep(1)


def graded(series, keep, source, url, cadence):
    """Newest count against the ones before it. The newest is not part of its own yardstick."""
    series = sorted(series)[-(keep + 1):]
    day, count = series[-1]
    past = [n for _, n in series[:-1]]
    cuts = thresholds(past)
    return dict(source=source, url=url, cadence=cadence, day=day, count=count, n=len(past), base=median(past) if past else None,
                cuts=cuts, grade=level(count, cuts) if cuts else None, series=series)


# ---- waiting ships ---------------------------------------------------------
def american(rows):
    by = defaultdict(dict)
    for r in rows:
        pid = US.get(r.get("measure1"))
        if pid and r["indicator"] == BTS_NAME and r.get("value1") is not None:
            value = float(r["value1"])
            if value < 0 or value != int(value):
                raise ValueError("not a ship count")
            by[pid][r["date"][:10]] = int(value)
    if set(by) != set(US.values()):
        raise ValueError("port missing from the BTS table")
    return {pid: graded(s.items(), WEEKLY, "미국 교통통계국(BTS)·해사청(MARAD)", BTS_PAGE, "weekly") for pid, s in by.items()}


def bts(get=curl):
    query = urlencode({"$where": "indicator='" + BTS_NAME + "' and measure1 in('LA-LB','Savannah')", "$order": "date DESC", "$limit": 200})
    return american(json.loads(get(f"{BTS}?{query}", seconds=30)))


def waiting_now(vessels, types):
    """Container ships in a waiting area. None when too many ships there have no known type."""
    here = [v for v in vessels if v["PORT"] == "Brisbane" and WAIT.fullmatch(v["BERTH"] or "")]
    unknown = sum(v["VESSEL_ID"] not in types for v in here)
    if unknown * 20 > len(here):
        return None
    return len({v["VESSEL_ID"] for v in here if types.get(v["VESSEL_ID"]) == BOX})


def waits(moves):
    """Finished and open waits of container ships as (vessel, start, end); end None = still there."""
    voyages = defaultdict(dict)
    for r in moves:
        if r["MSQ_SHIP_TYPE"] == BOX and r["STATUS_TYPE_CODE"] in Q.DONE and Q.moment(r["START_TIME"]):
            voyages[r["VOYAGE_ID"]][r["ID"]] = r
    out = []
    for found in voyages.values():
        done = sorted(found.values(), key=lambda r: Q.moment(r["START_TIME"]))
        start = None
        for r in done:
            here = bool(WAIT.fullmatch(r["TO_LOCATION_NAME"] or ""))
            if start and not here:
                out.append((r["VESSEL_ID"], start, Q.moment(r["START_TIME"])))
                start = None
            elif here and not start:
                start = Q.moment(r["END_TIME"]) or Q.moment(r["START_TIME"])
        if start:
            out.append((done[0]["VESSEL_ID"], start, None))
    return out


def brisbane(now, previous, site=None, seed=False):
    site = site or Q.Qships()
    stamp, vessels = site.in_port()
    observed = Q.as_of(stamp, now)
    # Barges and tugs laid up for months have no movement to name their type. They wait for no berth.
    recent = observed - timedelta(days=Q.LOOKBACK)
    vessels = [v for v in vessels if v["PORT"] == "Brisbane" and WAIT.fullmatch(v["BERTH"] or "") and Q.arrival(v["ARR_DATE"]) >= recent]
    count = waiting_now(vessels, Q.ship_types(site, vessels, now))
    if count is None:
        raise ValueError("unidentified ships at anchor")
    today = observed.astimezone(Q.AEST).date()
    series = {d: n for d, n in previous.get("series", []) if d < str(today) and d >= str(today - timedelta(days=DAILY))}
    if seed:
        moves = []
        for week in range(DAILY // 7 + 2):
            moves += site.moves(today - timedelta(days=week * 7 + 6))
            time.sleep(0.3)
        found = waits(moves)
        at = lambda t: len({v for v, a, b in found if a <= t and (b is None or b > t)})
        print("Brisbane rebuilt now", at(observed), "listed", count)
        for n in range(DAILY, 0, -1):
            day = today - timedelta(days=n)
            series[str(day)] = at(datetime(day.year, day.month, day.day, 8, 17, tzinfo=Q.AEST))
    series[str(today)] = count
    return {**graded(series.items(), DAILY, "퀸즐랜드 해사안전청 QSHIPS", Q.URL, "daily"), "observed": observed.astimezone(timezone.utc).isoformat()}


# ---- arrivals --------------------------------------------------------------
def arrivals(series):
    """Last seven days against the median of the eight weeks before. Rare callers get no figure."""
    end = max(series)
    weeks = [sum(series[end - timedelta(days=i * 7 + j)] for j in range(7)) for i in range(9)]
    base = median(weeks[1:])
    past = []
    for i in range(1, 53):
        days = [series.get(end - timedelta(days=i * 7 + j)) for j in range(7)]
        if None in days:
            break
        past.append(sum(days))
    steady = base >= 5 and len(past) == 52
    label = None
    if steady:
        ordered = sorted(past)
        change = weeks[0] / base - 1
        # Outside all but five weeks of the past year, and far enough from the recent level to matter.
        label = "more" if weeks[0] > ordered[-6] and change >= 0.15 else "less" if weeks[0] < ordered[5] and change <= -0.15 else "usual"
    return dict(end=str(end), last=weeks[0], base=base, pct=round((weeks[0] / base - 1) * 100) if steady else None, label=label, weeks=weeks[::-1])


def parse(path, iso, ids, now):
    data = {pid: {} for pid in ids}
    oldest = str(now.date() - timedelta(days=400))
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r["portid"] not in data or r["date"] < oldest:
                continue
            day, n = date.fromisoformat(r["date"][:10]), int(r["portcalls_container"])
            if r["ISO3"] != iso or n < 0 or day > now.date() or day in data[r["portid"]]:
                raise ValueError((r["portid"], day))
            data[r["portid"]][day] = n
    return {pid: arrivals(s) for pid, s in data.items() if s}


def flows(countries, previous, now, get=curl):
    """Only the national files that changed since the last run are downloaded."""
    old, revisions = previous.get("arrivals", {}), dict(previous.get("revisions", {}))
    out = {pid: old[pid] for ids in countries.values() for pid in ids if pid in old}
    files = {}
    for row in json.loads(get(INDEX, seconds=60))["result"]["results"]:
        if row["name"].endswith(FLOW) and row["groups"]:
            source = next((x for x in row["resources"] if x["url"].endswith(".csv")), None)
            if source and source["url"].startswith("https://data.humdata.org/"):
                files[row["groups"][0]["name"].upper()] = source
    failed = []

    def update(iso):
        source, ids = files[iso], countries[iso]
        if revisions.get(iso) == source["last_modified"] and all(pid in out for pid in ids):
            return
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "f.csv"
            get(source["url"], path)
            fresh = parse(path, iso, ids, now)
        if any(v["end"] < out.get(pid, {}).get("end", "") for pid, v in fresh.items()):
            raise ValueError("date regression")
        out.update(fresh)
        revisions[iso] = source["last_modified"]

    with ThreadPoolExecutor(max_workers=4) as pool:
        for iso, job in {iso: pool.submit(update, iso) for iso in countries}.items():
            try:
                job.result()
            except Exception as exc:
                failed.append(iso)
                print(f"::warning::arrivals {iso} {type(exc).__name__} {exc}")
    return out, revisions, failed


def main(now, seed=False):
    previous = json.loads(OUTPUT.read_text()) if OUTPUT.exists() else {}
    countries = defaultdict(list)
    for p in json.loads((DATA / "container_ports_v1.json").read_text())["ports"]:
        countries[p["iso3"]].append(p["portid"])
    queue = dict(previous.get("queue", {}))
    failed = []
    for name, job in (("BTS", bts), ("QSHIPS", lambda: {BRISBANE: brisbane(now, queue.get(BRISBANE, {}), seed=seed)})):
        try:
            queue.update(job())
        except Exception as exc:  # the older count stays with its own date; the screen checks its age
            failed.append(name)
            print(f"::warning::queue {name} {type(exc).__name__} {exc}")
    calls, revisions, lost = flows(countries, previous, now)
    result = dict(schema="container_queue_v1", collected_at=now.isoformat(), queue=queue, arrivals=calls, revisions=revisions, failed=failed + lost)
    tmp = OUTPUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n")
    tmp.replace(OUTPUT)
    print(len(calls), "arrivals;", {pid: (q["day"], q["count"], q["cuts"], q["grade"]) for pid, q in queue.items()}, "failed", result["failed"])


if __name__ == "__main__":
    main(datetime.now(timezone.utc), seed="--seed" in sys.argv[1:])
