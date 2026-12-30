"""Public Brazilian line-ups. Persist aggregate counts and intervals only."""

from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import re
from statistics import median
from zoneinfo import ZoneInfo

from port_baltic import band
from port_movements import Page, fetch
from port_regional import DRY

APPA = (
    "https://www.appaweb.appa.pr.gov.br/appaweb/pesquisa.aspx?WCI=relLineUpRetroativo"
)
SANTOS = "https://www.portodesantos.com.br/informacoes-operacionais/operacoes-portuarias/navegacao-e-movimento-de-navios/navios-fundeados/"
SOURCES = {"port885": APPA, "port1160": SANTOS}
GRAIN = {
    "SOJA",
    "FARELO DE SOJA",
    "MILHO",
    "FARELO DE MILHO - DDGS",
    "MALTE",
    "TRIGO (EXC.TRIGO DURO OU P/SEM",
}
BULK = GRAIN | {
    "UREIA",
    "SULFATO DE AMONIO",
    "NITRATO DE AMONIO",
    "CLORETOS DE POTASSIO",
    "MAP",
    "ADUBOS OU FERTILIZANTES C/NITR",
}
ZONE = ZoneInfo("America/Sao_Paulo")


def local(value, seconds=False):
    pattern = "%d/%m/%Y %H:%M" + (":%S" if seconds else "")
    return (
        datetime.strptime(value, pattern).replace(tzinfo=ZONE).astimezone(timezone.utc)
    )


def summary(ships, stamp):
    # Only unambiguous arrival times enter the elapsed-time sample.
    ages = []
    sizes = Counter()
    for times, weights in ships.values():
        if len(times) == 1 and next(iter(times)) <= stamp:
            ages.append((stamp - next(iter(times))).total_seconds() / 86400)
        if len(weights) == 1:
            sizes[band(next(iter(weights)))] += 1
    return dict(
        anchor=len(ships),
        sizes=dict(sorted(sizes.items())),
        timed=len(ages),
        daysOffshore=round(median(ages), 1) if len(ages) >= 3 else None,
        over7=sum(v >= 7 for v in ages),
    )


def appa(html, now):
    rows = Page(html).rows
    header = " ".join(rows[0])
    match = re.search(r"Período selecionado: (\d+/\d+/\d{4} \d+:\d+)", header)
    if not match or "PARANAGUÁ E ANTONINA" not in header:
        raise ValueError("unknown APPA report")
    stamp = local(match[1])
    if not timedelta(0) <= now - stamp < timedelta(hours=30):
        raise ValueError("expired report")
    occupied, outer = {}, {}
    for label, stop, table in [
        ("ATRACADOS", "PROGRAMADOS", occupied),
        ("AO LARGO", "ESPERADOS", outer),
    ]:
        first = rows.index([label]) + 1
        columns = rows[first]
        cargo = columns.index("Mercadoria")
        if columns[2:8] != [
            "DUV",
            "Berço",
            "Embarcação",
            "IMO",
            "LOA",
            "DWT",
        ] or columns[cargo + 1 : cargo + 3] != (
            ["Atracação", "Chegada"] if table is occupied else ["ETA", "Chegada"]
        ):
            raise ValueError("unexpected columns")
        key = None
        for row in rows[first + 1 : rows.index([stop], first)]:
            # Subsequent commodities in a merged ship cell omit the first eight fields.
            if (
                len(row) == len(columns) - (9 if table is occupied else 8)
                and key is not None
            ):
                table[key]["cargo"].add(row[cargo - 8])
                continue
            if len(row) != len(columns) or not re.fullmatch(r"[1-9]\d{6}", row[5]):
                raise ValueError("incomplete ship record")
            key = row[5]
            item = table.setdefault(
                key,
                dict(
                    cargo=set(), times=set(), weights=set(), moored=set(), berths=set()
                ),
            )
            item["cargo"].add(row[cargo])
            item["berths"].add(row[3])
            if row[cargo + 2]:
                item["times"].add(local(row[cargo + 2]))
            if table is occupied and row[cargo + 1]:
                item["moored"].add(local(row[cargo + 1]))
            if re.fullmatch(r"\d[\d.]*,\d+", row[7]):
                dwt = float(row[7].replace(".", "").replace(",", "."))
                if 0 < dwt < 500000:
                    item["weights"].add(dwt)
        if not table:
            raise ValueError("empty section")
    # A vessel that has already berthed may also be listed for a subsequent operation.
    offshore = {k: v for k, v in outer.items() if k not in occupied}
    selected = {
        k: (v["times"], v["weights"]) for k, v in offshore.items() if v["cargo"] & BULK
    }
    paired = []
    berths = set()
    for v in occupied.values():
        if not v["cargo"] & BULK:
            continue
        berths.update(b for b in v["berths"] if b.isdigit())
        if len(v["times"]) == len(v["moored"]) == 1:
            arrival, berth = next(iter(v["times"])), next(iter(v["moored"]))
            if arrival <= berth <= stamp:
                paired.append((berth - arrival).total_seconds() / 86400)
    return dict(
        kind="appa",
        observed=stamp.isoformat(),
        inside=len(occupied),
        offshore=len(offshore),
        used=len(berths),
        pairs=len(paired),
        arrivalToBerth=round(median(paired), 1) if len(paired) >= 3 else None,
        **summary(selected, stamp),
    )


def santos(html, now):
    rows = Page(html).rows
    if (
        rows[0][0] != "Navio Ship"
        or rows[0][4] != "Cheg/Arrival d/m/y"
        or rows[0][8] != "Tipo Type"
    ):
        raise ValueError("changed Santos columns")
    selected = defaultdict(lambda: (set(), set()))
    latest = None
    for row in rows[1:]:
        if len(row) != 14 or not row[0]:
            raise ValueError("invalid anchor list")
        if row[8] not in DRY | {"SAL A GRANEL", "SORGO A GRANEL"}:
            continue
        times, _ = selected[row[0].casefold()]
        if row[4]:
            arrival = local(row[4], True)
            if arrival > now:
                raise ValueError("future arrival")
            times.add(arrival)
            latest = max(latest or arrival, arrival)
    if not latest or now - latest >= timedelta(hours=48):
        raise ValueError("no recent dated arrival")
    return dict(kind="santos", latest=latest.isoformat(), **summary(selected, now))


def collect(ports, old, now, compare):
    def read(pid):
        html = fetch(SOURCES[pid])
        return (appa if pid == "port885" else santos)(html, now)

    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = {pid: pool.submit(read, pid) for pid in SOURCES.keys() & ports.keys()}
        for pid, job in jobs.items():
            prior = old.get(pid, {}).get("lineup", {})
            site = ports[pid]
            site.pop("lineup", None)
            try:
                result = job.result()
                if result.get("observed", "") < prior.get("observed", ""):
                    raise ValueError("older list")
                result.update(at=now.isoformat(), url=SOURCES[pid])
                compare(result, prior, result, now)
                site["lineup"] = result
            except Exception as exc:
                print(f"::warning::lineup {pid} {type(exc).__name__}")
                if prior:
                    site["lineup"] = dict(prior, fallback=True)
