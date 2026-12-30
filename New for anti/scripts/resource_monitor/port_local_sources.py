"""Public port notices and weekly terminal aggregates. These never supply queue labels."""

import re
from datetime import datetime, timedelta, date
from html import unescape
from zoneinfo import ZoneInfo

from port_movements import Page, fetch

ORDERS = "https://ampvanino.ru/vanino/rasporyazheniya-kapitana-porta/"
EWC = "https://ewc.org.za/"
NEWS = EWC + "category/news/"
PAGES = re.compile(re.escape(EWC) + r"cargo-movement-update-\d{1,2}-[a-z]+-20\d\d/")
PDF = re.compile(
    re.escape(EWC)
    + r"wp-content/uploads/20\d\d/\d\d/BUSA-Cargo-Movement-Update-(20\d\d-\d\d-\d\d)\.pdf",
    re.I,
)
TERMINALS = {"port1099": "RBCT", "port311": "MPT", "port948": "PECT"}


def vanino(html, now):
    rows = {}
    today = now.astimezone(ZoneInfo("Asia/Vladivostok")).date()
    for item in re.findall(r"<p\b[^>]*>(.*?)</p>", html, re.S | re.I):
        body = " ".join(unescape(re.sub("<[^>]+>", " ", item)).split())
        number = re.search(
            r"капитана морского порта Ванино № (\d+)/КМП от (\d\d\.\d\d\.20\d\d)", body
        )
        if not number or not re.search(
            r"ледового плавания|ледокольных проводок", body, re.I
        ):
            continue
        stamp = datetime.strptime(number[2], "%d.%m.%Y").date()
        if stamp > today or stamp < today - timedelta(days=120):
            continue
        links = [
            href
            for href in Page(item).links
            if re.fullmatch(
                r"https://ampvanino\.ru/wp-content/uploads/20\d\d/\d\d/[\w-]+\.pdf",
                href,
            )
        ]
        zones = set(re.findall(r"на участке № (\d+)\b", body))
        if (
            len(links) != 1
            or len(zones) != 1
            or len(re.findall(r"№ \d+/КМП", body)) != 1
        ):
            continue
        zone = next(iter(zones))
        if not re.search(r"ограничен|отмен|окончании|изменени", body, re.I):
            continue
        # Record headings, not inferred start time, active order or navigation status.
        action = (
            "end"
            if re.search("отмен|окончании", body, re.I)
            else "introduce"
            if "введении ограничений" in body
            else "review"
        )
        key = (str(stamp), int(number[1]))
        if zone not in rows or key > rows[zone][0]:
            rows[zone] = (
                key,
                dict(
                    day=str(stamp),
                    number=int(number[1]),
                    zone=zone,
                    action=action,
                    url=links[0],
                ),
            )
    if not rows:
        raise ValueError("no dated ice notices")
    return dict(
        url=ORDERS, at=now.isoformat(), items=[rows[k][1] for k in sorted(rows)]
    )


def collect(ports, old, now):
    if "port187" not in ports:
        return
    p = ports["port187"]
    prior = old.get("port187", {}).get("iceNotices")
    p.pop("iceNotices", None)
    try:
        item = vanino(fetch(ORDERS), now)
        today = now.astimezone(ZoneInfo("Asia/Vladivostok")).date()
        current = {x["zone"]: (x["day"], x["number"]) for x in item["items"]}
        if prior and any(
            current.get(x["zone"], ("", 0)) < (x["day"], x["number"])
            for x in prior["items"]
            if today - date.fromisoformat(x["day"]) <= timedelta(days=120)
        ):
            raise ValueError("order list regressed")
        p["iceNotices"] = item
    except Exception as exc:
        print(f"::warning::Vanino notice {type(exc).__name__}")
        if prior:
            p["iceNotices"] = dict(prior, fallback=True)


def saaff(text, url, now):
    link = PDF.fullmatch(url)
    if not link:
        raise ValueError("invalid report URL")
    day = datetime.strptime(link[1], "%Y-%m-%d").date()
    data = " ".join(text.split())
    if (
        day > now.astimezone(ZoneInfo("Africa/Johannesburg")).date()
        or day.weekday() != 6
    ):
        raise ValueError("invalid weekly date")
    if not all(
        x in data[:400]
        for x in (
            "www.saaff.org.za",
            "www.busa.org.za",
            "Cargo Movement Update",
            f"Date: {day.day} {day:%B %Y} Weekly",
        )
    ):
        raise ValueError("wrong report")
    results = {}
    rates = re.findall(
        r"Richards Bay At RBCT, t\s*he daily average coal throughput for the week (?:increased|decreased|remained) [^.;]{0,79}?([1-9]\d{1,2},\d{3}) tons [^.;]{0,42}?per day\.",
        data,
    )
    if len(rates) == 1:
        results["port1099"] = dict(day=str(day), coal=int(rates[0].replace(",", "")))
    # Table timestamps differ from the report's week end. Never use a train target
    # or the adjacent container terminal row as bulk waiting evidence.
    table = re.findall(
        r"Average Time at Anchorage \(days\) Average Time at Berth \(days\) (.{1,410}?) Source: (?:Calculated from|Calculated using) Marine Traffic AIS data, 20\d\d\s*\. Updated (\d{2}/\d{2}/20\d\d)",
        data,
    )
    if len(table) == 1:
        body, stamp = table[0]
        updated = datetime.strptime(stamp, "%d/%m/%Y").date()
        if (
            abs((updated - day).days) <= 7
            and updated <= now.astimezone(ZoneInfo("Africa/Johannesburg")).date()
        ):
            for key, label in [
                ("port311", "Durban MPT"),
                ("port948", "Port Elizabeth PECT"),
            ]:
                values = re.findall(
                    re.escape(label) + r" (\d{1,2}\.\d) (\d{1,2}\.\d)(?= |$)", body
                )
                if len(values) == 1:
                    anchor, alongside = map(float, values[0])
                    results[key] = dict(
                        day=str(updated), anchorage=anchor, berth=alongside
                    )
    if not results:
        raise ValueError("no recognised metrics")
    return {
        pid: dict(row, url=url, week=str(day), terminal=TERMINALS[pid])
        for pid, row in results.items()
    }


def reports(previous, now, read):
    pages = list(
        dict.fromkeys(href for href in Page(fetch(NEWS)).links if PAGES.fullmatch(href))
    )
    if not pages:
        raise ValueError("no public updates")
    # The news archive is newest first. Read at most four issues, preserve the
    # report date even when the same file stays on top for a month.
    history = {
        pid: (previous.get(pid, {}).get("saWeekly") or {}).get("rows", [])
        for pid in TERMINALS
    }
    rows = {pid: {r["week"]: r for r in entries} for pid, entries in history.items()}
    refreshed = set()
    reports_seen = 0
    # Retry missing terminal rows without reparsing older issues every day.
    for link in pages[:4]:
        try:
            url = next(href for href in Page(fetch(link)).links if PDF.fullmatch(href))
            week = PDF.fullmatch(url)[1]
            stamp = date.fromisoformat(week)
            name = link.rstrip("/").split("/")[-1].lower()
            if name not in {
                f"cargo-movement-update-{d}-{stamp:%B-%Y}".lower()
                for d in (stamp.day, stamp.strftime("%d"))
            }:
                raise ValueError("year mismatch")
            if reports_seen and all(week in r for r in rows.values()):
                break
            figures = saaff(read(url), url, now)
            for pid, r in figures.items():
                if rows[pid] and week < max(rows[pid]) and pid not in refreshed:
                    continue
                rows[pid][week] = r
                refreshed.add(pid)
            reports_seen += 1
        except Exception as exc:
            print(f"::warning::SAAFF weekly {type(exc).__name__}")
    if not reports_seen:
        raise ValueError("no verified update")
    result = {}
    for pid in sorted(refreshed):
        values = rows[pid]
        result[pid] = dict(
            rows=[values[d] for d in sorted(values)[-8:]], at=now.isoformat()
        )
    return result


def dry_bulk(rows, end):
    """Completed dry-bulk port calls only. A zero day needs a real row."""
    counts = [rows[end - timedelta(days=i)][0] for i in range(63)]
    dates = [str(end - timedelta(days=i)) for i, n in enumerate(counts) if n]
    recent = sum(counts[:7])
    base = [sum(counts[i : i + 7]) for i in range(7, 63, 7)]
    return dict(
        last=dates[0] if dates else None,
        days=sum(n > 0 for n in counts[:28]),
        week=recent,
        previous=base,
        span=63,
    )
