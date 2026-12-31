"""Aggregate public port schedules, movements and dated notices without vessel identifiers."""

import csv
import io
import subprocess
from email.utils import parsedate_to_datetime
import json
import re
from collections import Counter
from statistics import median
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from port_baltic import band
from port_movements import Page, fetch, names, ZA
import port_korea
import port_queensland

AU = "https://www.southernports.com.au/in-port/shipping-schedule"
BR = "https://www.portodesantos.com.br/informacoes-operacionais/operacoes-portuarias/navegacao-e-movimento-de-navios/atracacoes-programadas/"
ID = "https://monitoring-inaportnet.dephub.go.id/monitoring/byPort/"
RU = "https://ampvanino.ru/vanino/ledokolnaya-provodka/"
WEST = {"port190": "bunbury", "port331": "esperance"}
INDO = {
    "port102": "IDBPN",
    "port112": "IDBDJ",
    "port1137": "IDSRI",
    "port1270": "IDSGQ",
}
AFRICA = {
    "port1133": ("Saldanha-Bay", "saldanha"),
    "port311": ("Durban", "durban"),
    "port948": ("Port-Elizabeth", "portelizabeth"),
}


class SouthernPage(Page):
    props = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("data-js-inject-react") == "ShippingSchedule":
            self.props = json.loads(a["data-props"])


def southern(rows, slug, now):
    zone = ZoneInfo("Australia/Perth")
    active = {}
    dates = []
    for v in rows:
        if v["portId"] != slug or v["status"] == "Departed":
            continue
        state = v["status"]
        if state not in ("Due", "At anchor", "In port"):
            raise ValueError("unknown status")
        if v["vesselType"] != "Bulk Carrier":
            continue
        start = datetime.fromisoformat(v["eta"]).replace(tzinfo=zone)
        end = datetime.fromisoformat(v["etd"]).replace(tzinfo=zone)
        if end <= start or end < now - timedelta(days=1):
            raise ValueError("stale schedule")
        dates.append(start if state == "Due" else end)
        plan = v.get("berthing")
        at = datetime.fromisoformat(plan).replace(tzinfo=zone) if plan else None
        if at and start <= at <= end:
            dates.append(at)
        key = str(v["vesselImo"])
        item = (
            state,
            int(start.timestamp()),
            int(at.timestamp()) if at and start <= at <= end else None,
        )
        if not re.fullmatch(r"[1-9]\d{6}", key) or active.setdefault(key, item) != item:
            raise ValueError("ambiguous vessel")
    if not dates or min(abs(t - now) for t in dates) > timedelta(days=2):
        raise ValueError("no nearby bulk movement")
    return dict(
        kind="southern",
        url=AU,
        anchor=sum(s == "At anchor" for s, _, _ in active.values()),
        inside=sum(s == "In port" for s, _, _ in active.values()),
        due=sorted(t for s, t, _ in active.values() if s == "Due"),
        plans=sorted(t for s, _, t in active.values() if s == "At anchor" and t),
    )


# Match explicit dry cargo labels only. Re-berthing isn't an additional arrival.
DRY = {
    "MILHO A GRANEL",
    "SOJA A GRANEL",
    "TRIGO A GRANEL",
    "ACUCAR A GRANEL",
    "ENXOFRE A GRANEL",
    "PELLETS A GRANEL",
    "MINERIO DE FERRO A GRANEL",
    "CARVAO A GRANEL",
}


def santos(html, now):
    zone = ZoneInfo("America/Sao_Paulo")
    moves = {}
    header = False
    for row in Page(html).rows:
        if (
            len(row) >= 10
            and row[5] == "IMO"
            and row[9] == "DUV"
            and row[7].startswith("Evento")
        ):
            header = True
        if len(row) < 10 or row[7] != "ATRACACAO":
            continue
        day = datetime.strptime(row[0], "%d/%m/%Y").replace(tzinfo=zone)
        a, b = [datetime.strptime(h, "%H:%M") for h in row[1].split("/")]
        start = day.replace(hour=a.hour, minute=a.minute)
        end = start.replace(hour=b.hour, minute=b.minute) + timedelta(days=int(b < a))
        if (
            not header
            or not row[9].isdigit()
            or not 0 < (end - start).total_seconds() <= 86400
        ):
            raise ValueError("invalid berth window")
        key = row[9]
        slot = (int(start.timestamp()), int(end.timestamp()))
        prev = moves.setdefault(key, (slot, False))
        if prev[0] != slot:
            raise ValueError("multiple windows")
        moves[key] = (slot, prev[1] or row[6] in DRY)
    counts = Counter(s for s, _ in moves.values())
    dry = Counter(s for s, d in moves.values() if d)
    windows = [
        [a, b, n, dry[a, b]]
        for (a, b), n in sorted(counts.items())
        if b > now.timestamp() and a < (now + timedelta(days=3)).timestamp()
    ]
    if not windows:
        raise ValueError("expired plan")
    return dict(kind="santos", url=BR, windows=windows)


def indonesia(code, now, get=fetch, previous=None):
    # Count departures as dated by the registry. No arrival times inferred from ETA.
    today = now.astimezone(ZoneInfo("Asia/Makassar")).date()
    begin = today - timedelta(days=7)
    months = sorted({d.strftime("%Y/%m") for d in (begin, today)})
    calls = {}
    loads = {}
    for month in months:
        table = json.loads(get(f"{ID}list/{code}/ln/{month}"))
        if len(table["data"]) != int(table["recordsTotal"]):
            raise ValueError("partial list")
        for row in table["data"]:
            key = row["nomor_pkk"]
            loads.update(coal_load(row))
            if row["pelabuhan_kode"] != code or not key.startswith(f"PKK.LN.{code}."):
                raise ValueError("incorrect registry")
            if not row["ais_atd"]:
                continue
            day = datetime.fromisoformat(row["ais_atd"]).date()
            size = str(row.get("dwt"))
            group = band(
                int(size) if size.isdigit() and 0 < int(size) < 500000 else None
            )
            if calls.setdefault(key, (day, group)) != (day, group):
                raise ValueError("conflicting record")
    seen = [(day, size) for day, size in calls.values() if begin <= day < today]
    if not seen:
        raise ValueError("no recent departure sample")
    return dict(
        kind="inaport",
        url=f"{ID}{code}/ln/{months[-1]}",
        start=str(begin),
        end=str(today - timedelta(days=1)),
        day=str(max(day for day, _ in seen)),
        n=len(seen),
        sizes=dict(sorted(Counter(size for _, size in seen).items())),
        coal=coal_stay(code, loads, months, today, get, previous),
    )


def coal_load(row):
    """A bulk carrier that loaded 20,000 t or more, with its reported arrival and departure."""
    if row.get("tipe_kapal") != "1.1.1" or not row.get("ais_atd") or not row.get("eta"):
        return {}
    if float(row.get("total_muat_ton") or 0) < 20000:
        return {}
    leave = datetime.fromisoformat(row["ais_atd"])
    days = (leave - datetime.fromisoformat(row["eta"])).total_seconds() / 86400
    return {row["nomor_pkk"]: (leave.date(), days)} if 0 <= days < 60 else {}


def coal_stay(code, loads, months, today, get, previous=None):
    """Median days in port of ships that left in the last 7 days, against the 12 weeks before."""
    begin = today - timedelta(days=7 * 13)
    fresh = [(str(day), round(days, 2)) for day, days in loads.values()]
    kept = [
        (day, days)
        for day, days in (previous or {}).get("loads", [])
        if day[:7].replace("-", "/") not in months
    ]
    if not kept:
        # First run: read the closed months once. Later runs reuse the dates and days.
        for month in sorted(
            {(begin + timedelta(days=n)).strftime("%Y/%m") for n in range(91)} - set(months)
        ):
            try:
                table = json.loads(get(f"{ID}list/{code}/ln/{month}"))
                if len(table["data"]) != int(table["recordsTotal"]):
                    raise ValueError("partial list")
                older = {}
                for row in table["data"]:
                    older.update(coal_load(row))
                kept += [(str(day), round(days, 2)) for day, days in older.values()]
            except Exception as exc:
                # An incomplete past would never be read again, so do not keep it.
                print(f"::warning::coal stays {code} {month} {type(exc).__name__}")
                kept = []
                break
    rows = sorted(r for r in fresh + kept if str(begin) <= r[0] <= str(today))
    weeks = [
        [d for day, d in rows if 7 * n < (today - date.fromisoformat(day)).days <= 7 * (n + 1)]
        for n in range(13)
    ]
    result = dict(n=len(weeks[0]), loads=[list(r) for r in rows] if kept else [])
    if len(weeks[0]) < 5:
        return result
    result["days"] = round(median(weeks[0]), 1)
    past = [median(w) for w in weeks[1:] if len(w) >= 5]
    if kept and len(past) >= 8:
        base = median(past)
        # Same rule as the anchor counts: a change must exceed the port's own scatter.
        margin = max(1.0, 2 * median(abs(v - base) for v in past), 0.15 * base)
        gap = result["days"] - base
        result.update(
            base=round(base, 1),
            weeks=len(past),
            label="평소보다 김" if gap >= margin else "평소보다 짧음" if gap <= -margin else "평소 범위",
        )
    return result


def vanino(html, now):
    days = [
        datetime.strptime(m[1], "%d%m%Y").date()
        for url in Page(html).links
        if (
            m := re.fullmatch(
                r"/wp-content/getinfo/vanino/\d{4}/\d{2}/ICESTATE-(\d{8})\.pdf", url
            )
        )
    ]
    day = max(
        d for d in days if d <= now.astimezone(ZoneInfo("Asia/Vladivostok")).date()
    )
    return dict(kind="ice", day=str(day), url=RU)


def africa(slug, html, now):
    text = " ".join(" ".join(Page(html).words).split())
    patterns = {
        "saldanha": r"Ships in Port \(on berth\): as at (\d+ \w+ \d{4}) (.*?) Ships at the Inner Anchorage: as at \1 (.*?) Ships at the OPL:",
        "durban": r"Maydon Wharf MPT Ships in port: as at (\d+ \w+ \d{4}) (.*?) Drydock:",
        "portelizabeth": r"Ships in port (\d+ \w+ \d{4}) Ships at the Tanker berth : .*? Ships at the Manganese berth : (.*?) Ships elsewhere in the port : .*? Ships at the anchorage (.*?) SEND YOUR NEWS",
    }
    match = re.search(patterns[slug], text, re.I)
    if not match:
        raise ValueError("unrecognised bulletin")
    day = datetime.strptime(match[1], "%d %B %Y").date()
    if day > now.astimezone(ZoneInfo("Africa/Johannesburg")).date():
        raise ValueError("future report")
    result = dict(kind=slug, day=str(day), inside=names(match[2]))
    if len(match.groups()) > 2:
        result["anchor"] = names(match[3])
    return result


def bulletin(pid, now):
    category, slug = AFRICA[pid]
    links = Page(fetch(f"{ZA}category/{category}/")).links
    url = max(
        x
        for x in links
        if re.fullmatch(re.escape(ZA) + r"20\d\d/\d\d/\d\d/" + slug + r"[a-z0-9-]*/", x)
    )
    return dict(africa(slug, fetch(url), now), url=url)


GERALD = "https://www.midwestports.com.au/operations/shipping/shipping-arrivals.aspx"
GERALD_CSV = "https://www.midwestports.com.au/profiles/midwestports/Assets/ModuleData/FTP/trans/shipping-arrivals.csv"


def geraldton(raw, now):
    header, body = raw.split(b"\r\n\r\n", 1)
    while body.startswith(b"HTTP/"):
        header, body = body.split(b"\r\n\r\n", 1)
    modified = re.search(rb"(?im)^last-modified:[ \t]*([^\r\n]+)", header)
    if not modified:
        raise ValueError("missing publication date")
    observed = parsedate_to_datetime(modified[1].decode("ascii"))
    if not -timedelta(minutes=3) <= now - observed < timedelta(hours=30):
        raise ValueError("expired ship list")
    states = {}
    unmatched = 0
    ore = set()
    wheat = set()
    for row in csv.reader(io.StringIO(body.decode("utf-8-sig"))):
        if not row:
            continue
        if len(row) != 11 or row[9] not in {
            "IN_PORT",
            "AT_ANCHOR",
            "SHIP_LIST",
            "DEPARTED",
        }:
            raise ValueError("invalid shipping status")
        if row[9] not in {"IN_PORT", "AT_ANCHOR"}:
            continue
        key = row[1]
        if not key and row[9] == "IN_PORT":
            unmatched += 1
            continue
        if (
            not re.fullmatch(r"[1-9]\d{6}", key)
            or states.setdefault(key, row[9]) != row[9]
        ):
            raise ValueError("invalid or conflicting vessel")
        if row[9] == "AT_ANCHOR":
            if re.search(r"(?:^|\|)Iron Ore\b", row[7], re.I):
                ore.add(key)
            if re.search(r"(?:^|\|)Wheat\b", row[7], re.I):
                wheat.add(key)
    if not states:
        raise ValueError("empty ship list")
    count = Counter(states.values())
    return dict(
        kind="geraldton",
        observed=observed.isoformat(),
        inside=count["IN_PORT"],
        unidentified=unmatched,
        anchor=count["AT_ANCHOR"],
        ore=len(ore),
        wheat=len(wheat),
        url=GERALD,
    )


def fetch_geraldton(now):
    raw = subprocess.check_output(
        ["curl", "-fsSi", "--max-time", "20", "--max-filesize", "1000000", GERALD_CSV]
    )
    return geraldton(raw, now)


DURBAN_AIS = "https://dues.co.za/vessel-finder"


def durban_sample(html, now):
    """Public aggregate only. The relative age applies to the entire feed."""
    text = " ".join(" ".join(Page(html).words).split())
    report = re.findall(
        r"Latest report (\d+) (min|minute|hour|day|hr)s? ago AIS, (\d+) ships heard",
        text,
    )
    if len(report) != 1:
        raise ValueError("missing AIS age")
    number, unit, heard = report[0]
    scale = {"min": 1, "minute": 1, "hr": 60, "hour": 60, "day": 1440}[unit]
    totals = {}
    for name in ("Durban", "Cape Town"):
        rows = re.findall(
            name + r" (\d+) at anchor · (\d+) at the quay · (\d+) moving", text
        )
        if len(rows) != 1:
            raise ValueError("missing or duplicate port totals")
        totals[name] = list(map(int, rows[0]))
    if not int(heard) or sum(sum(v) for v in totals.values()) != int(heard):
        raise ValueError("AIS total mismatch")
    # A relative age is not a vessel timestamp. Never pass it to the queue engine.
    sample = dict(at=now.isoformat(), ageMinutes=int(number) * scale)
    if sample["ageMinutes"] < 60:
        sample["anchored"], sample["quay"], sample["moving"] = totals["Durban"]
    return sample


def durban_update(site, previous, job, now):
    site.pop("durbanSample", None)
    try:
        site["durbanSample"] = durban_sample(job.result(), now)
    except Exception as exc:
        print(f"::warning::Durban AIS {type(exc).__name__}")
        if previous.get("durbanSample"):
            site["durbanSample"] = dict(previous["durbanSample"], fallback=True)


def collect(ports, old, now):
    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = {}
        durban = pool.submit(fetch, DURBAN_AIS) if "port311" in ports else None
        # Both WA ports share a single schedule.
        if WEST.keys() & ports.keys():
            source = pool.submit(lambda: SouthernPage(fetch(AU)).props["vessels"])
            for pid in WEST.keys() & ports.keys():
                jobs[pid] = pool.submit(
                    lambda slug: southern(source.result(), slug, now), WEST[pid]
                )
        # The Queensland coal ports share a single in-port list.
        if port_queensland.PORTS.keys() & ports.keys():
            state = pool.submit(port_queensland.queensland, now)
            for pid in port_queensland.PORTS.keys() & ports.keys():
                jobs[pid] = pool.submit(lambda key: state.result()[key], pid)
        # One request at a time: the Korean server drops connections made together.
        if port_korea.PORTS.keys() & ports.keys():
            korea = pool.submit(port_korea.collected, now, port_korea.PORTS.keys() & ports.keys())
            for pid in port_korea.PORTS.keys() & ports.keys():
                jobs[pid] = pool.submit(lambda key: korea.result()[key], pid)
        if "port391" in ports:
            jobs["port391"] = pool.submit(fetch_geraldton, now)
        if "port1160" in ports:
            jobs["port1160"] = pool.submit(lambda: santos(fetch(BR), now))
        if "port187" in ports:
            jobs["port187"] = pool.submit(lambda: vanino(fetch(RU), now))
        for pid in AFRICA.keys() & ports.keys():
            jobs[pid] = pool.submit(bulletin, pid, now)
        for pid in INDO.keys() & ports.keys():
            jobs[pid] = pool.submit(
                indonesia,
                INDO[pid],
                now,
                previous=(old.get(pid, {}).get("regional") or {}).get("coal"),
            )
        for pid, job in jobs.items():
            prev = old.get(pid, {}).get("regional")
            ports[pid].pop("regional", None)
            try:
                data = job.result()
                if prev and data.get("day", "") < prev.get("day", ""):
                    raise ValueError("older report")
                if prev and data.get("observed", "") < prev.get("observed", ""):
                    raise ValueError("older lineup")
                ports[pid]["regional"] = dict(data, at=now.isoformat())
            except Exception as exc:
                print(f"::warning::regional {pid} {type(exc).__name__}")
                if prev:
                    ports[pid]["regional"] = dict(prev, fallback=True)
        if durban:
            durban_update(ports["port311"], old.get("port311", {}), durban, now)
