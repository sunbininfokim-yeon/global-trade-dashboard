"""Bulk carriers in eight Korean ports, from two public PORT-MIS lists.

PORT-MIS (Ministry of Oceans and Fisheries) answers both lists without a login. The
ships-in-port list says who is in port now and where. The call list has cargo, entry and
exit times, so ships in port can be counted for past days. Its place is the one first
reported, so it cannot tell who was at anchor. Vessel names and numbers are not returned.

`python port_korea.py --out DIR` saves today's ports for the daily refresh. The server
refuses some GitHub runners altogether, so this runs as a job of its own, and once more on
another runner for the ports still missing from DIR.
`python port_korea.py --seed` rebuilds the past daily counts in port_queue_seed.json.
"""

import json
import os
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

HOME = "https://new.portmis.go.kr/portmis/"
CALLS = ("sp/vssl/vsch/selectSpVsslAllPagingList.do", "dltInOutList")
IN_PORT = ("ct/cntl/cinq/selectCtCntlVsslStatusList.do", "dltVsslStatusList")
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
# The ships-in-port list is empty for Gwangyang. Its anchored ships are listed under Yeosu
# and Yeocheon, so they are matched to Gwangyang calls; the total comes from reported times.
GWANGYANG = "port432"
GWANGYANG_ANCHORAGE = ["620", "621"]
BULK = "산물선(벌크선)"
BULK_CODE = "21"
TONNAGE = 10000  # Gross tonnage. Leaves out coasters.
LIMIT = 2000
LOOKBACK = 60
CARGO = {"연료, 에너지": "fuel", "광,슬랙,회": "ore", "곡물": "grain", "사료": "grain"}


def moment(value):
    return datetime.strptime(value[:12], "%Y%m%d%H%M").replace(tzinfo=KST) if value else None


def ask(report, form, tries=4):
    path, name = report
    for n in range(tries):
        done = subprocess.run(
            [
                "curl", "-fsS", "--compressed", "--max-time", "25", "--tls-max", "1.2",
                "--max-filesize", "8000000",
                "-H", "Content-Type: application/json; charset=UTF-8",
                "--data-binary", json.dumps({"dmaParam": form}), HOME + path,
            ],
            capture_output=True,
        )
        if not done.returncode:
            try:
                rows = json.loads(done.stdout)[name]
            except json.JSONDecodeError:
                rows = None
            if rows is not None:
                if len(rows) >= LIMIT or any(int(x["totalCount"]) != len(rows) for x in rows[:1]):
                    raise ValueError("partial list")
                return rows
        if n + 1 < tries:
            time.sleep(6 * (n + 1))  # The server drops connections that follow closely.
    raise ConnectionError(form["prtAgCd"])


def call_list(code, begin, end, tries=4):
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
    rows = ask(CALLS, form, tries)
    if any(r["vsslKindNm"] != BULK or r["ibobprtSe"] != "1" for r in rows):
        raise ValueError("unexpected ship type")
    return rows


def in_port(code, today):
    """Bulk carriers in port now: ship -> whether it is at anchor."""
    form = dict(
        prtAgCd=code,
        etryptDtFr=f"{today - timedelta(days=180):%Y%m%d}",
        etryptDtTo=f"{today:%Y%m%d}",
        schGubun="1",
        schFcltyType="1",
        ioGubun="0",
        currentPageNo="1",
        recordCount=str(LIMIT),
    )
    return {
        r["vsslInnb"]: (r["fcltyCd"] or "")[:1] == "W"  # PORT-MIS's own mark of an anchorage.
        for r in ask(IN_PORT, form)
        if r["vsslKndNm"] == BULK
        and r["ibobprtSe"] == "외항입항"
        and (r["grtg"] or 0) >= TONNAGE
    }


def calls(rows):
    """One record per port call: entry, reported exit, cargo, ship."""
    found = {}
    for r in rows:
        entry = moment(r["etryptDt"])
        if not entry or (r["grtg"] or 0) < TONNAGE:
            continue
        leave = moment(r["tkoffDt"])
        if leave and leave < entry:
            continue
        found[r["prtAgCd"], r["vsslInnb"], r["etryptYear"], r["etryptCo"]] = (
            entry,
            leave,
            CARGO.get(r["ldadngFrghtClNm"], "other"),
            r["vsslInnb"],
        )
    return list(found.values())


def present(found, at):
    """Ship -> cargo at a moment. A call left open is not kept for ever."""
    return {
        ship: cargo
        for entry, leave, cargo, ship in found
        if entry <= at and (leave > at if leave else at - entry < timedelta(days=LOOKBACK))
    }


def summarise(found, listed, now):
    """`listed` is the ships-in-port list, or None where the port has none."""
    reported = present(found, now)
    ships = reported if listed is None else listed
    cargo = Counter(reported.get(ship, "other") for ship in ships)
    # Later calls overwrite earlier ones, so a ship keeps the cargo of its latest call.
    stays = [
        (leave - entry).total_seconds() / 86400
        for entry, leave, _, _ in found
        if leave and now - timedelta(days=30) <= leave <= now
    ]
    return dict(
        kind="portmis",
        url=HOME,
        observed=now.isoformat(),
        stock=len(ships),
        cargo=dict(cargo),
        stay=round(median(stays), 1) if len(stays) >= 5 else None,
        stays=len(stays),
        reported=listed is None,
    )


def port(pid, codes, today, now):
    found = []
    for code in codes:
        found += calls(call_list(code, today - timedelta(days=LOOKBACK), today))
        time.sleep(2)
    listed = {}
    for code in GWANGYANG_ANCHORAGE if pid == GWANGYANG else codes:
        listed.update(in_port(code, today))
        time.sleep(2)
    if pid == GWANGYANG:
        if not found:
            raise ValueError("empty call list")
        bound = present(found, now)
        waiting = sum(anchor and ship in bound for ship, anchor in listed.items())
        return dict(summarise(found, None, now), waiting=waiting)
    if not listed and present(found, now):
        raise ValueError("empty ships-in-port list")
    return dict(summarise(found, listed, now), waiting=sum(listed.values()))


def korea(now, wanted=None, budget=200):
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
            out[pid] = port(pid, codes, today, now)
        except (ConnectionError, ValueError, KeyError, TypeError) as exc:
            print(f"::warning::PORT-MIS {pid} {type(exc).__name__}")
    return out


def saved(folder, now):
    """Ports read by earlier jobs of this run. Never yesterday's."""
    out = {}
    for path in sorted(Path(folder).glob("**/korea-*.json")):
        for pid, data in json.loads(path.read_text()).items():
            if timedelta(0) <= now - datetime.fromisoformat(data["observed"]) < timedelta(hours=2):
                out[pid] = data
    return out


def collected(now, wanted):
    """What the daily refresh uses: the saved files where they exist, else a direct read."""
    folder = os.environ.get("PORT_KOREA_DIR")
    return saved(folder, now) if folder else korea(now, wanted)


def save(folder, now):
    Path(folder).mkdir(parents=True, exist_ok=True)
    missing = PORTS.keys() - saved(folder, now).keys()
    found = korea(now, missing) if missing else {}
    (Path(folder) / f"korea-{now:%H%M%S}.json").write_text(json.dumps(found, ensure_ascii=False))
    print("PORT-MIS", len(found), "of", len(missing), "missing ports read")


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
            rows += call_list(code, today - timedelta(days=days + LOOKBACK), today, tries=12)
            time.sleep(10)
        found = calls(rows)
        series = []
        for n in range(days, 0, -1):
            day = today - timedelta(days=n)
            at = datetime(day.year, day.month, day.day, 7, 17, tzinfo=KST)
            series.append([str(day), len(present(found, at)), "PORT-MIS"])
        seed[pid] = series
        write_seed(seed)
        print(pid, len(rows), [r[1] for r in series][-14:], flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--seed"]:
        rebuild(datetime.now(timezone.utc))
    elif len(sys.argv) == 3 and sys.argv[1] == "--out":
        save(sys.argv[2], datetime.now(timezone.utc))
    else:
        sys.exit(__doc__)
