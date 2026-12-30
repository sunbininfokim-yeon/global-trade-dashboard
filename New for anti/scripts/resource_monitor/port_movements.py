"""Public movement tables. Retain only aggregates and berth times, never vessel names."""

from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from statistics import median
from zoneinfo import ZoneInfo
import re
import subprocess

NSW = {"port816": "newcastle-harbour", "port959": "port-kembla"}
ZA = "https://africaports.co.za/"
UTC = timezone.utc


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.rows = []
        self.cell = None
        self.links = []
        self.words = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        if tag in ("td", "th"):
            self.cell = []
        if tag == "a":
            self.links.append(dict(attrs).get("href") or "")

    def handle_data(self, value):
        if self.cell is not None:
            self.cell.append(value)
        if value.strip():
            self.words.append(value.strip())

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split()))
            self.cell = None
        if tag == "tr":
            self.rows.append(self.row)


def fetch(url):
    args = ["curl", "-fsS", "--compressed", "--max-time", "25", "--max-filesize", "4000000", url]
    try:
        return subprocess.check_output(args).decode()
    except subprocess.CalledProcessError as exc:
        if exc.returncode != 28:
            raise
        # Discard any partial bytes before retrying a timeout.
        return subprocess.check_output(args).decode()


def local_time(value, now):
    zone = ZoneInfo("Australia/Sydney")
    day = now.astimezone(zone)
    for year in (day.year, day.year + 1, day.year - 1):
        try:
            t = datetime.strptime(value + " " + str(year), "%a %d %b %H:%M %Y").replace(tzinfo=zone)
        except ValueError:
            continue
        if t.strftime("%a") == value[:3] and abs((t - day).days) <= 31:
            if t.utcoffset() != t.replace(fold=1).utcoffset():
                return None
            return t.astimezone(UTC)
    return None


def schedule(html, now):
    page = Page(html)
    header = [
        "Date & Time",
        "Expected",
        "ARR / DEP",
        "Vessel",
        "Vessel type",
        "Agent",
        "From",
        "To",
        "In port",
    ]
    if header not in page.rows:
        raise ValueError("changed NSW format")
    moves = set()
    for row in page.rows:
        if (
            len(row) != 9
            or row[4] != "Bulk Carrier"
            or row[2] not in ("Arrival", "Departure")
        ):
            continue
        at = local_time(row[0], now)
        if not at or at < now or at > now + timedelta(days=7):
            continue
        arrival = row[2] == "Arrival"
        berth = re.search(r"\(([A-Z0-9-]{1,10})\)$", row[7 if arrival else 6])
        if not berth or not row[3]:
            continue
        moves.add((at, arrival, berth[1], row[3].casefold()))
    if not moves:
        raise ValueError("no dated bulk schedule")
    groups = defaultdict(list)
    for t, arr, b, name in sorted(moves):
        groups[(b, name)].append((t, arr))
    spans = defaultdict(list)
    for (b, _), seq in groups.items():
        if len(seq) == 2 and seq[0][1] and not seq[1][1] and seq[1][0] > seq[0][0]:
            spans[b].append((seq[1][0] - seq[0][0]).total_seconds() / 3600)
    return dict(
        at=now.isoformat(),
        events=[[int(t.timestamp()), int(arr), b] for t, arr, b, _ in sorted(moves)],
        plans=[
            dict(berth=b, n=len(h), hours=round(median(h), 1))
            for b, h in sorted(spans.items())
            if len(h) >= 2
        ],
    )


def names(value):
    if value.casefold() == "nil":
        return 0
    parts = {x.strip().casefold() for x in value.strip(" ,").split(",")}
    if not all(re.fullmatch(r"[\w .’'/-]{1,45}", x) and any(c.isalpha() for c in x) for x in parts):
        raise ValueError("unrecognised vessel list")
    return len(parts)


def rbct(html, now):
    text = " ".join(" ".join(Page(html).words).split())
    match = re.search(
        r"SHIP MOVEMENTS AT THE RICHARDS BAY COAL TERMINAL\s*[-–—]\s*as at (\d{1,2} \w+ \d{4}) SHIPS IN PORT (.*?) SHIPS DUE TO BERTH TODAY",
        text,
        re.I,
    )
    if not match:
        raise ValueError("unknown RBCT layout")
    day = datetime.strptime(match[1], "%d %B %Y").date()
    if day > (now + timedelta(hours=2)).date():
        raise ValueError("future RBCT sheet")
    fields = re.split(r"\b(30[1-6]):\s*", match[2])
    if fields[1::2] != [str(i) for i in range(301, 307)]:
        raise ValueError("incomplete berths")
    extra = {}
    dated = r"\s*[-–—]\s*as at " + re.escape(match[1]) + " "
    for key, heading, stop in (
        ("today", "SHIPS DUE TO BERTH TODAY", "SHIPS BERTHING WITHIN 24 HOURS"),
        ("within24", "SHIPS BERTHING WITHIN 24 HOURS", "SHIPS AT THE ANCHORAGE"),
    ):
        section = re.search(heading + dated + "(.*?) " + stop, text, re.I)
        if section:
            parts = re.split(r"\b(30[1-6]):\s*", section[1])
            if parts[1::2] == fields[1::2]:
                extra[key] = sum(bool(re.search("[a-zA-Z]", x)) for x in parts[2::2])
    anchorage = re.search(
        "SHIPS AT THE ANCHORAGE:" + dated + "(.*?) SHIPS EXPECTED IN THE PORT OF RICHARDS BAY", text, re.I
    )
    if anchorage:
        extra["anchor"] = names(anchorage[1])
    return dict(
        **extra,
        day=str(day),
        listed=[
            b
            for b, value in zip(fields[1::2], fields[2::2])
            if re.search("[a-zA-Z]", value)
        ],
    )


def update(pid, now):
    if pid in NSW:
        slug = NSW[pid]
        url = f"https://www.portauthoritynsw.com.au/port-operations/{slug}/{slug}-daily-vessel-movements"
        return dict(schedule(fetch(url), now), url=url)
    index = Page(fetch(ZA + "category/richards-bay/"))
    links = [
        x
        for x in index.links
        if re.fullmatch(re.escape(ZA) + r"20\d\d/\d\d/\d\d/richards-bay[a-z0-9-]*/", x)
    ]
    url = max(links)
    return dict(rbct(fetch(url), now), url=url, at=now.isoformat())


def collect(ports, old, now):
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {
            k: pool.submit(update, k, now) for k in (*NSW, "port1099") if k in ports
        }
        for k, job in jobs.items():
            prev = old.get(k, {}).get("movements")
            ports[k].pop("movements", None)
            try:
                data = job.result()
                if prev and data.get("day", "") < prev.get("day", ""):
                    raise ValueError("older report")
                ports[k]["movements"] = data
            except Exception as exc:
                print(f"::warning::movements {k} {type(exc).__name__}")
                if prev:
                    ports[k]["movements"] = dict(prev, fallback=True)


def sizes(rows):
    by = defaultdict(set)
    conflict = set()
    for v in rows:
        code = (v.get("vesselConstruction") or {}).get("vesselTypeCode")
        if code != 60:
            if code is not None:
                conflict.add(str(v.get("imoLloyds")))
            continue
        n = (v.get("vesselDimensions") or {}).get("deathWeight")
        if v.get("imoLloyds") and isinstance(n, (int, float)) and 0 < n < 500000:
            by[str(v["imoLloyds"])].add(n)
    return {k: next(iter(v)) for k, v in by.items() if len(v) == 1 and k not in conflict}


def turnover(visits, now, dwt):
    from port_baltic import band

    groups = defaultdict(list)
    for _, end, b, start, _, imo in visits:
        if not (
            b
            and start
            and end
            and now - timedelta(days=168) < end <= now
            and start < end
        ):
            continue
        for size in ("전체", band(dwt.get(str(imo)))):
            hours = (end - start).total_seconds() / 3600
            groups[b, size].append(hours)
    return [
        dict(
            area=str(b[0]),
            berth=str(b[1]),
            size=size,
            n=len(hours),
            hours=round(median(hours), 1),
            daily=round(len(hours) / 168, 3),
        )
        for (b, size), hours in sorted(groups.items(), key=lambda x: str(x[0]))
        if len(hours) >= 4 and size != "미상"
    ]


def flow(series):
    weeks = series["history"] + series["weeks"]
    if len(weeks) < 12:
        return None
    count = sum(w[0] for w in weeks[-4:])
    prior = sum(w[0] for w in weeks[-12:-4])
    return dict(
        calls=count, daily=round(count / 28, 2), priorDaily=round(prior / 56, 2)
    )
