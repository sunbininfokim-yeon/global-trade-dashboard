"""Bulk carriers in eight Korean ports, from the public PORT-MIS vessel call list.

PORT-MIS (Ministry of Oceans and Fisheries) answers the call list without a login.
A call has its entry and exit time and its latest berth or anchorage, so ships in port
can be counted for any past day. Anchored ships can be counted only for now, because
the berth is overwritten when a ship moves. Vessel names and numbers are not returned.

`python port_korea.py --seed` rebuilds the past daily counts in port_queue_seed.json.
"""

import json
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from statistics import median

HOME = "https://new.portmis.go.kr/portmis/"
URL = HOME + "sp/vssl/vsch/selectSpVsslAllPagingList.do"
KST = timezone(timedelta(hours=9))
PORTS = {
    "port432": ["622"],  # Gwangyang
    "port915": ["700", "701"],  # Pohang and Pohang New Port
    "port1067": ["031"],  # Pyeongtaek-Dangjin
    "port494": ["030"],  # Incheon
    "port1309": ["200"],  # Donghae
    "port608": ["500"],  # Gunsan
    "port1338": ["820"],  # Ulsan
    "port2455": ["204"],  # Okgye: none or one ship on most days, so counted but not graded.
}
BULK = "산물선(벌크선)"
BULK_CODE = "21"
TONNAGE = 10000  # Gross tonnage. Leaves out coasters.
LIMIT = 2000
LOOKBACK = 60
CARGO = {"연료, 에너지": "fuel", "광,슬랙,회": "ore", "곡물": "grain", "사료": "grain"}


def moment(value):
    return datetime.strptime(value[:12], "%Y%m%d%H%M").replace(tzinfo=KST) if value else None


def ask(code, begin, end, tries=4):
    form = dict(
        prtAgCd=code,
        ibobprtSe="1",  # International voyages.
        reqstSe="all",
        vsslKndCd=BULK_CODE,
        srchBeginEtryndDt=f"{begin:%Y%m%d}",
        srchEndEtryndDt=f"{end:%Y%m%d}",
        currentPageNo="1",
        recordCount=str(LIMIT),
        loginAt="N",
    )
    for n in range(tries):
        done = subprocess.run(
            [
                "curl", "-fsS", "--compressed", "--max-time", "25", "--tls-max", "1.2",
                "--max-filesize", "8000000",
                "-H", "Content-Type: application/json; charset=UTF-8",
                "--data-binary", json.dumps({"dmaParam": form}), URL,
            ],
            capture_output=True,
        )
        if not done.returncode:
            try:
                return check(json.loads(done.stdout)["dltInOutList"])
            except json.JSONDecodeError:
                pass
        if n + 1 < tries:
            time.sleep(6 * (n + 1))  # The server drops connections that follow closely.
    raise ConnectionError(code)


def check(rows):
    if len(rows) >= LIMIT or any(int(r["totalCount"]) != len(rows) for r in rows[:1]):
        raise ValueError("partial list")
    if any(r["vsslKindNm"] != BULK or r["ibobprtSe"] != "1" for r in rows):
        raise ValueError("unexpected ship type")
    return rows


def calls(rows, now):
    """One record per port call: entry, exit, anchored now, cargo, ship.

    A departure is settled only in a final report. When the reported exit has passed and
    the report is not final, the ship is still there, so the call is left open.
    """
    found = {}
    for r in rows:
        entry = moment(r["etryptDt"])
        if not entry or (r["grtg"] or 0) < TONNAGE:
            continue
        leave = moment(r["tkoffDt"])
        if leave and leave < entry:
            continue
        if leave and leave <= now and r["reqstSeNm"] != "최종":
            leave = None
        found[r["prtAgCd"], r["vsslInnb"], r["etryptYear"], r["etryptCo"]] = (
            entry,
            leave,
            (r["laidupFcltyCd"] or "")[:1] == "W",  # PORT-MIS's own mark of an anchorage.
            CARGO.get(r["ldadngFrghtClNm"], "other"),
            r["vsslInnb"],
        )
    return list(found.values())


def present(found, at):
    # A call left open is not kept for ever.
    return [
        c
        for c in found
        if c[0] <= at and (c[1] > at if c[1] else at - c[0] < timedelta(days=LOOKBACK))
    ]


def summarise(rows, now):
    found = calls(rows, now)
    if not found:
        raise ValueError("empty call list")
    here = present(found, now)
    stays = [
        (c[1] - c[0]).total_seconds() / 86400
        for c in found
        if c[1] and now - timedelta(days=30) <= c[1] <= now
    ]
    waiting = {c[4] for c in here if c[2]}
    return dict(
        kind="portmis",
        url=HOME,
        stock=len({c[4] for c in here}),
        waiting=len(waiting),
        cargo=dict(Counter(c[3] for c in here)),
        stay=round(median(stays), 1) if len(stays) >= 5 else None,
        stays=len(stays),
    )


def korea(now, wanted=None, budget=240):
    """All ports in turn. A port that cannot be read is left out."""
    out = {}
    today = now.astimezone(KST).date()
    stop = time.monotonic() + budget
    for pid, codes in PORTS.items():
        if wanted is not None and pid not in wanted:
            continue
        if time.monotonic() > stop:
            print(f"::warning::PORT-MIS out of time before {pid}")
            break
        try:
            rows = []
            for code in codes:
                rows += ask(code, today - timedelta(days=LOOKBACK), today)
                time.sleep(2)
            out[pid] = summarise(rows, now)
        except (ConnectionError, ValueError, KeyError, TypeError) as exc:
            print(f"::warning::PORT-MIS {pid} {type(exc).__name__}")
    return out


def rebuild(now, days=95):
    """Past counts at the hour of the daily refresh, 07:17 KST."""
    from port_queue import SCOPES, SEED, write_seed

    seed = json.loads(SEED.read_text())
    today = now.astimezone(KST).date()
    for pid, codes in PORTS.items():
        if pid not in SCOPES:
            continue
        rows = []
        for code in codes:
            rows += ask(code, today - timedelta(days=days + LOOKBACK), today, tries=12)
            time.sleep(10)
        found = calls(rows, now)
        series = []
        for n in range(days, 0, -1):
            day = today - timedelta(days=n)
            at = datetime(day.year, day.month, day.day, 7, 17, tzinfo=KST)
            series.append([str(day), len({c[4] for c in present(found, at)}), "PORT-MIS"])
        seed[pid] = series
        write_seed(seed)
        print(pid, len(rows), [r[1] for r in series][-14:], summarise(rows, now), flush=True)


if __name__ == "__main__":
    if sys.argv[1:] != ["--seed"]:
        sys.exit(__doc__)
    rebuild(datetime.now(timezone.utc))
