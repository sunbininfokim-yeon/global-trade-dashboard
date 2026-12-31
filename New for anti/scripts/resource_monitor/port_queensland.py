"""Bulk carriers at anchor off three Queensland coal ports, from the public QSHIPS pages.

QSHIPS (Maritime Safety Queensland) lists every vessel in port with its berth or
anchorage, and every movement by date. The in-port list has no ship type, so the type
comes from the movement lists. Vessel names and identifiers are never returned.

`python port_queensland.py --seed` rebuilds the past daily counts in port_queue_seed.json.
"""

import json
import re
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from http.cookiejar import CookieJar
from statistics import median
from urllib.request import HTTPCookieProcessor, Request, build_opener

URL = "https://qships.tmr.qld.gov.au/webx/"
MOVES, IN_PORT = "MSQ-WEB-0001", "MSQ-WEB-0018"
PORTS = {"port458": "Hay Point", "port398": "Gladstone", "port0": "Abbot Point"}
# Berths that identify the port when a past voyage has already left the in-port list.
BERTHS = {
    "port458": r"DBCT|HPS",
    "port398": r"Clinton Coal|WICET|South Trees|Boyne|Fishermans? Landing|Auckland Point|Barney",
    "port0": r"Abbot Point (?:\d|To Be)",
}
AEST = timezone(timedelta(hours=10))  # Queensland has no daylight saving.
BULK = "BULK CARRIER"
# Released, completed, under way, then invoiced and closed some weeks later.
DONE = {"RELS", "COMP", "ACTV", "INVC", "CLOS"}
OPEN = {"PLAN", "SCHD", "CONF", "CANC"}
LIMIT = 2500
LOOKBACK = 126


def anchored(place):
    return bool(re.search(r"Anchorage|Fairway Buoy", place or ""))


def moment(value):
    m = re.fullmatch(r"/Date\((\d+)[+-]\d{4}\)/", value or "")
    return datetime.fromtimestamp(int(m[1]) / 1000, AEST) if m else None


def arrival(value):
    return datetime.strptime(value, "%a %d %b %Y %H:%M").replace(tzinfo=AEST)


def as_of(value, now):
    """'10:25 on Dec 31' has no year. Take the one closest to the request."""
    local = now.astimezone(AEST)
    stamps = [
        datetime.strptime(f"{value} {local.year + n}", "%H:%M on %b %d %Y").replace(
            tzinfo=AEST
        )
        for n in (-1, 0, 1)
    ]
    stamp = min(stamps, key=lambda t: abs(t - now))
    if abs(stamp - now) > timedelta(minutes=30):
        raise ValueError("stale in-port list")
    return stamp


def rows(table, need):
    names = [c["Name"] for c in table["MetaData"]["Columns"]]
    if not need <= set(names):
        raise ValueError("changed columns")
    if len(table["Data"]) >= LIMIT:
        raise ValueError("truncated list")
    return [dict(zip(names, r)) for r in table["Data"]]


class Qships:
    """The guest session that the public page opens, asking what its own buttons ask."""

    def __init__(self):
        self.web = build_opener(HTTPCookieProcessor(CookieJar()))
        self.web.addheaders = [("User-Agent", "Mozilla/5.0")]
        self.web.open(URL, timeout=25).read()

    def ask(self, report, **values):
        values = {"DOMAIN_ID": -1, **values, "TOP": LIMIT}
        body = dict(
            token=None,
            reportCode=report,
            dataSource=None,
            filterName=None,
            metaVersion=0,
            parameters=[
                {
                    "__type": "ParameterValueDTO:#WebX.Core.DTO",
                    "sName": k,
                    "iValueType": 0,
                    "aoValues": [
                        {"__type": "ValueItemDTO:#WebX.Core.DTO", "Value": v}
                    ],
                }
                for k, v in values.items()
            ],
        )
        request = Request(
            URL + "services/wxdata.svc/GetDataX",
            json.dumps(body).encode(),
            {"Content-Type": "application/json; charset=utf-8"},
        )
        return json.load(self.web.open(request, timeout=40))["d"]["Tables"][0]

    def moves(self, start, days=7):
        table = self.ask(
            MOVES,
            DATE_TIME=6,
            START_DATE=f"{start}T00:00:00",
            END_DATE=f"{start + timedelta(days=days)}T00:00:00",
        )
        return rows(
            table,
            {
                "VOYAGE_ID",
                "ID",
                "VESSEL_ID",
                "MSQ_SHIP_TYPE",
                "START_TIME",
                "END_TIME",
                "FROM_LOCATION_NAME",
                "TO_LOCATION_NAME",
                "STATUS_TYPE_CODE",
            },
        )

    def in_port(self):
        table = self.ask(IN_PORT)
        return table["AsOfDate"], rows(
            table, {"ARR_DATE", "BERTH", "PORT", "VESSEL_ID"}
        )


def ship_types(site, vessels, now):
    """Read only the weeks in which a still unidentified vessel arrived."""
    types, seen = {}, set()
    today = now.astimezone(AEST).date()
    # Planned moves of the next week identify most ships in one request.
    types.update(
        (r["VESSEL_ID"], r["MSQ_SHIP_TYPE"])
        for r in site.moves(today)
        if r["MSQ_SHIP_TYPE"]
    )
    while True:
        missing = [v for v in vessels if v["VESSEL_ID"] not in types]
        weeks = {(today - arrival(v["ARR_DATE"]).date()).days // 7 for v in missing}
        weeks = sorted(w for w in weeks if 0 <= w * 7 < LOOKBACK)
        weeks = [w for w in weeks if w not in seen]
        if not weeks:
            break
        seen.add(weeks[0])
        for r in site.moves(today - timedelta(days=weeks[0] * 7 + 6)):
            if r["MSQ_SHIP_TYPE"]:
                types[r["VESSEL_ID"]] = r["MSQ_SHIP_TYPE"]
    return types


def summarise(vessels, types, observed):
    """One entry per port. A port with too many unidentified ships is left out."""
    out = {}
    for pid, name in PORTS.items():
        here = [v for v in vessels if v["PORT"] == name]
        if not here:
            continue
        waiting = [v for v in here if anchored(v["BERTH"])]
        bulk = [v for v in waiting if types.get(v["VESSEL_ID"]) == BULK]
        unknown = sum(v["VESSEL_ID"] not in types for v in waiting)
        if unknown * 20 > len(waiting):
            continue
        ages = [(observed - arrival(v["ARR_DATE"])).total_seconds() / 86400 for v in bulk]
        out[pid] = dict(
            kind="qships",
            url=URL,
            observed=observed.astimezone(timezone.utc).isoformat(),
            anchor=len({v["VESSEL_ID"] for v in bulk}),
            inside=len(
                {
                    v["VESSEL_ID"]
                    for v in here
                    if not anchored(v["BERTH"]) and types.get(v["VESSEL_ID"]) == BULK
                }
            ),
            unknown=unknown,
            elapsed=round(median(ages), 1) if len(ages) >= 3 else None,
        )
    return out


def queensland(now, site=None):
    site = site or Qships()
    stamp, vessels = site.in_port()
    observed = as_of(stamp, now)
    vessels = [v for v in vessels if v["PORT"] in PORTS.values()]
    return summarise(vessels, ship_types(site, vessels, now), observed)


def stays(moves, vessels):
    """Anchorage stays per port as (port, vessel, start, end). An open stay has no end."""
    current = {v["VESSEL_ID"]: v["PORT"] for v in vessels}
    ids = {name: pid for pid, name in PORTS.items()}
    voyages = defaultdict(dict)
    for r in moves:
        if r["STATUS_TYPE_CODE"] not in DONE | OPEN:
            raise ValueError("unknown movement status")
        voyages[r["VOYAGE_ID"]][r["ID"]] = r
    latest = {}
    for voyage, found in voyages.items():
        for r in found.values():
            t = moment(r["START_TIME"])
            if t and r["STATUS_TYPE_CODE"] in DONE:
                latest[r["VESSEL_ID"]] = max(
                    latest.get(r["VESSEL_ID"], (t, voyage)), (t, voyage)
                )
    entries = defaultdict(list)
    for r in moves:
        if r["TO_LOCATION_NAME"] in ids and r["STATUS_TYPE_CODE"] in DONE:
            if moment(r["START_TIME"]):
                entries[r["VESSEL_ID"]].append(moment(r["START_TIME"]))
    out = []
    for voyage, found in voyages.items():
        done = [
            r
            for r in found.values()
            if r["STATUS_TYPE_CODE"] in DONE and moment(r["START_TIME"])
        ]
        if not done or done[0]["MSQ_SHIP_TYPE"] != BULK:
            continue
        vessel = done[0]["VESSEL_ID"]
        places = [
            r[k] or ""
            for r in found.values()
            for k in ("FROM_LOCATION_NAME", "TO_LOCATION_NAME")
        ]
        pid = next(
            (p for p, rule in BERTHS.items() if any(re.match(rule, x) for x in places)),
            None,
        )
        if not pid and latest[vessel][1] == voyage:
            pid = ids.get(current.get(vessel))
        if not pid:
            continue
        start = None
        for n, r in enumerate(sorted(done, key=lambda r: moment(r["START_TIME"]))):
            here = anchored(r["TO_LOCATION_NAME"])
            if n == 0 and anchored(r["FROM_LOCATION_NAME"]):
                # No record of anchoring. Use the ship's last entry to the port area.
                # Without that either, the stay has no known start and is not counted.
                t = moment(r["START_TIME"])
                start = max((e for e in entries[vessel] if e <= t), default=None)
            if start and not here:
                out.append((pid, vessel, start, moment(r["START_TIME"])))
                start = None
            elif here and not start:
                start = moment(r["END_TIME"]) or moment(r["START_TIME"])
        if start:
            out.append((pid, vessel, start, None))
    return out


def count(found, pid, at):
    return len(
        {v for p, v, a, b in found if p == pid and a <= at and (b is None or b > at)}
    )


def rebuild(now, days=95):
    """Past counts at the hour of the daily refresh (07:17 KST, 08:17 in Queensland)."""
    from port_queue import SEED

    site = Qships()
    _, vessels = site.in_port()
    today = now.astimezone(AEST).date()
    moves = []
    for week in range(LOOKBACK // 7):
        moves += site.moves(today - timedelta(days=week * 7 + 6))
        time.sleep(0.5)
    found = stays(moves, vessels)
    seed = json.loads(SEED.read_text())
    live = queensland(now)
    for pid in PORTS:
        series = []
        for n in range(days, 0, -1):
            day = today - timedelta(days=n)
            at = datetime(day.year, day.month, day.day, 8, 17, tzinfo=AEST)
            series.append([str(day), count(found, pid, at), "QSHIPS"])
        seed[pid] = series
        print(pid, "rebuilt now", count(found, pid, now), "listed", live.get(pid))
    blocks = (
        f"  {json.dumps(pid)}: [\n"
        + ",\n".join("    " + json.dumps(row, ensure_ascii=False) for row in series)
        + "\n  ]"
        for pid, series in seed.items()
    )
    SEED.write_text("{\n" + ",\n".join(blocks) + "\n}\n")


if __name__ == "__main__":
    if sys.argv[1:] != ["--seed"]:
        sys.exit(__doc__)
    rebuild(datetime.now(timezone.utc))
