"""Aggregate public port schedules, movements and dated notices without vessel identifiers."""

import json
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from port_baltic import band
from port_movements import Page, fetch, names, ZA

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


def indonesia(code, now, get=fetch):
    # Count departures as dated by the registry. No arrival times inferred from ETA.
    today = now.astimezone(ZoneInfo("Asia/Makassar")).date()
    begin = today - timedelta(days=7)
    months = sorted({d.strftime("%Y/%m") for d in (begin, today)})
    calls = {}
    for month in months:
        table = json.loads(get(f"{ID}list/{code}/ln/{month}"))
        if len(table["data"]) != int(table["recordsTotal"]):
            raise ValueError("partial list")
        for row in table["data"]:
            key = row["nomor_pkk"]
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
    )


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


def collect(ports, old, now):
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = {}
        # Both WA ports share a single schedule.
        if WEST.keys() & ports.keys():
            source = pool.submit(lambda: SouthernPage(fetch(AU)).props["vessels"])
            for pid in WEST.keys() & ports.keys():
                jobs[pid] = pool.submit(
                    lambda slug: southern(source.result(), slug, now), WEST[pid]
                )
        if "port1160" in ports:
            jobs["port1160"] = pool.submit(lambda: santos(fetch(BR), now))
        if "port187" in ports:
            jobs["port187"] = pool.submit(lambda: vanino(fetch(RU), now))
        for pid in AFRICA.keys() & ports.keys():
            jobs[pid] = pool.submit(bulletin, pid, now)
        for pid in INDO.keys() & ports.keys():
            jobs[pid] = pool.submit(indonesia, INDO[pid], now)
        for pid, job in jobs.items():
            prev = old.get(pid, {}).get("regional")
            ports[pid].pop("regional", None)
            try:
                data = job.result()
                if prev and data.get("day", "") < prev.get("day", ""):
                    raise ValueError("older report")
                ports[pid]["regional"] = dict(data, at=now.isoformat())
            except Exception as exc:
                print(f"::warning::regional {pid} {type(exc).__name__}")
                if prev:
                    ports[pid]["regional"] = dict(prev, fallback=True)
