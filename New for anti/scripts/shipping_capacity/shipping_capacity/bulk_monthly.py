"""Month-by-month tonnes behind the bulk cargo map, every cargo on it, between economies.

The annual map (``bulk_trade_mix``) says how much moves in a year. Crops, heating coal and LNG
are seasonal, so this gives each country pair its months from UN Comtrade's monthly HS trade, and
each port its months of dry bulk and tanker tonnes from IMF PortWatch (whole port, never one
commodity). The screen scales the annual pair, its ports and ship sizes to the chosen month: the
split over ports stays the annual one.

A month neither side has filed is ``null``, never a twelfth of the year. So is a month where only
the side that sees little of the pair has filed (an exporter that hides its partners, for example).
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable

from shipping_capacity import bulk_trade_mix as bulk
from shipping_capacity.country_ports import DAILY, SAFE_ISO3, SAFE_PORT_ID, PortWatchPortsClient, _as_date

SEGMENTS = ("iron_ore", "coal", "wheat", "corn", "soybean", "bauxite", "crude", "products", "lng", "lpg")
# Coal by kind: HS six digits under 2701 (briquettes, 270120, and rows without a weight stay "unspecified").
# Coking and steam coal share 270112; no worldwide code tells them apart.
COAL_KINDS = (("anthracite", "270111", "무연탄"), ("bituminous", "270112", "유연탄"), ("other", "270119", "기타 석탄"))
KIND_OF = {hs: kind for kind, hs, _ in COAL_KINDS}
KINDS_AGREE = 0.8  # overlap of the two countries' splits below which they classify the same coal differently
# India files nearly every coal cargo, coking coal included, as 270119: the exporter's split is used there.
UNSORTED_IMPORTERS = ("IND",)
KINDS_YEAR_PATH = bulk.ROOT / "generated" / "bulk_coal_kinds_raw.csv.gz"
MONTHLY_URL = "https://comtradeapi.un.org/data/v1/get/C/M/HS"
RAW_PATH = bulk.ROOT / "generated" / "bulk_monthly_raw.csv.gz"
META_PATH = bulk.ROOT / "generated" / "bulk_monthly_meta.json"
PORTS_PATH = bulk.ROOT / "generated" / "bulk_port_months.json"
OUTPUT_PATH = bulk.DATA / "bulk_trade_monthly_v1.json"
FIELDS = ["period", "hs", "reporter", "partner", "flow", "net_wgt_kg", "value_usd"]
WINDOW = 27  # months back from the last full one: two years to compare, plus the reporting lag
PERIODS_PER_CALL = 3
MIN_KG = 500_000  # a smaller month between two economies is dropped (it reads as zero)
MIN_USD = 200_000  # a row without a weight above this value makes the month unknown, not zero
SEES_ENOUGH = 0.7  # one side alone counts when it saw this much of the pair's annual tonnes
UNIT_CHECK_MIN_KG = 20_000_000
PORT_FIELDS = ("import_dry_bulk", "export_dry_bulk", "import_tanker", "export_tanker")
PORT_BATCH = 10
PORT_BUDGET_SECONDS = 15 * 60
PORT_ROW_LIMIT = 1000  # ArcGIS page size: a full page means a cut answer


def window(today: date, count: int = WINDOW) -> list[str]:
    """The last ``count`` full months, oldest first, as YYYYMM."""
    last = today.year * 12 + today.month - 2
    return [f"{i // 12}{i % 12 + 1:02d}" for i in range(last - count + 1, last + 1)]


def hs_codes(config: dict[str, Any]) -> dict[str, str]:
    return {hs: seg for hs, seg in bulk.hs_to_segment(config).items() if seg in SEGMENTS}


# ---------------------------------------------------------------------- fetch

class ComtradeMonthly:
    def __init__(self, api_key: str, timeout_seconds: int = 180) -> None:
        self.api_key, self.timeout_seconds, self.calls = api_key, timeout_seconds, 0

    def monthly(self, *, hs: str, periods: list[str], reporters: list[str]) -> list[dict[str, Any]]:
        params = {"reporterCode": ",".join(reporters), "period": ",".join(periods), "cmdCode": hs, "flowCode": "X,M",
                  "partner2Code": "0", "customsCode": "C00", "motCode": "0", "includeDesc": "false"}
        request = urllib.request.Request(MONTHLY_URL + "?" + urllib.parse.urlencode(params), headers={
            "Ocp-Apim-Subscription-Key": self.api_key, "User-Agent": "global-trade-dashboard/1.0", "Accept": "application/json"})
        self.calls += 1
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            body = json.load(response)
        if not isinstance(body, dict) or body.get("error") or not isinstance(body.get("data"), list):
            raise RuntimeError(f"Comtrade error: {str(body.get('error') if isinstance(body, dict) else body)[:200]}")
        if body.get("mayBeTruncated"):
            raise RuntimeError(f"Comtrade response may be truncated ({hs} {periods})")
        return body["data"]


def fetch(config: dict[str, Any], client: Any, periods: list[str], sleep: Callable[[float], None] = time.sleep) -> tuple[list[dict[str, Any]], dict[str, list[str]]]:
    """Rows between two economies, and which reporters filed anything at all per month."""
    reporters = sorted(bulk.reporter_codes(config).values(), key=int)
    rows: list[dict[str, Any]] = []
    filed: dict[str, set[str]] = defaultdict(set)
    for hs in [*sorted(hs_codes(config)), *KIND_OF]:
        for i in range(0, len(periods), PERIODS_PER_CALL):
            for attempt in range(4):
                sleep(2.5)
                try:
                    data = client.monthly(hs=hs, periods=periods[i:i + PERIODS_PER_CALL], reporters=reporters)
                    break
                except urllib.error.HTTPError as exc:
                    if exc.code not in (429, 500, 502, 503, 504) or attempt == 3:
                        raise
                    sleep(15 * (attempt + 1))
            print(f"{hs} {periods[i]}..: {len(data)} rows", file=sys.stderr, flush=True)
            for r in data:
                period, reporter, partner = str(r.get("period")), str(r.get("reporterCode")), str(r.get("partnerCode"))
                filed[period].add(reporter)
                if partner == "0":
                    continue
                kg, usd = bulk._num(r.get("netWgt")) or 0, bulk._num(r.get("primaryValue")) or 0
                if not kg and r.get("qtyUnitCode") == 8:  # the quantity itself is in kg
                    kg = bulk._num(r.get("qty")) or 0
                if kg >= MIN_KG or (not kg and usd >= MIN_USD):
                    rows.append({"period": period, "hs": hs, "reporter": reporter, "partner": partner, "flow": r.get("flowCode"),
                                 "net_wgt_kg": round(kg), "value_usd": round(usd)})
    return rows, {p: sorted(v, key=int) for p, v in sorted(filed.items())}


def fetch_kind_years(config: dict[str, Any], client: Any, years: list[str], sleep: Callable[[float], None] = time.sleep) -> list[dict[str, Any]]:
    """The annual rows of the three kinds of coal, for the years the annual map uses."""
    reporters = sorted(bulk.reporter_codes(config).values(), key=int)
    rows = []
    for year in years:
        for hs in KIND_OF:
            for attempt in range(4):
                sleep(2.5)
                try:
                    data = client.annual(hs=hs, year=year, reporters=reporters)
                    break
                except urllib.error.HTTPError as exc:
                    if exc.code not in (429, 500, 502, 503, 504) or attempt == 3:
                        raise
                    sleep(15 * (attempt + 1))
            print(f"{hs} {year}: {len(data)} rows", file=sys.stderr, flush=True)
            rows += [{"period": year, "hs": hs, "reporter": str(r.get("reporterCode")), "partner": str(r.get("partnerCode")), "flow": r.get("flowCode"),
                      "net_wgt_kg": round(bulk._num(r.get("netWgt")) or 0), "value_usd": round(bulk._num(r.get("primaryValue")) or 0)}
                     for r in data if str(r.get("partnerCode")) != "0"]
    return rows


def write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    with gzip.open(path, "wt", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def read_rows(path: Path) -> list[dict[str, Any]]:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [{**r, "net_wgt_kg": float(r["net_wgt_kg"]), "value_usd": float(r["value_usd"] or 0)} for r in csv.DictReader(f)]


def fetch_ports(iso3: list[str], periods: list[str], client: Any, sleep: Callable[[float], None] = time.sleep) -> dict[str, Any]:
    """portid -> month -> [dry in, dry out, tanker in, tanker out] in tonnes."""
    if not all(SAFE_ISO3.match(c) for c in iso3):
        raise ValueError("unsafe ISO3")
    stats = [{"statisticType": "sum", "onStatisticField": f, "outStatisticFieldName": f"s_{f}"} for f in PORT_FIELDS]
    stats.append({"statisticType": "max", "onStatisticField": "date", "outStatisticFieldName": "latest"})
    started = time.monotonic()

    def ask(job: tuple[str, list[str]]) -> list[dict[str, Any]] | None:
        period, batch = job
        y, m = int(period[:4]), int(period[4:])
        params = {"where": "ISO3 IN (" + ",".join(f"'{c}'" for c in batch) + f") AND date >= DATE '{date(y, m, 1)}' AND date < DATE '{date(y + m // 12, m % 12 + 1, 1)}'",
                  "groupByFieldsForStatistics": "portid", "outStatistics": json.dumps(stats)}
        for attempt in range(3):
            if time.monotonic() - started > PORT_BUDGET_SECONDS:
                return None
            try:
                rows = client._query(DAILY, params)
            except Exception:  # noqa: BLE001 — retried; then this month of these countries stays unknown
                sleep(8 * (attempt + 1))
                continue
            return rows if len(rows) < PORT_ROW_LIMIT else None
        return None

    jobs = [(p, iso3[i:i + PORT_BATCH]) for p in reversed(periods) for i in range(0, len(iso3), PORT_BATCH)]
    ports: dict[str, dict[str, list[int]]] = defaultdict(dict)
    latest, missed = "", 0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for (period, _), rows in zip(jobs, pool.map(ask, jobs)):
            missed += rows is None
            for r in rows or []:
                if not SAFE_PORT_ID.match(str(r.get("portid", ""))):
                    continue
                latest = max(latest, _as_date(r.get("latest")) or "")
                values = [round(r.get(f"s_{f}") or 0) for f in PORT_FIELDS]
                if any(values):
                    ports[r["portid"]][period] = values
    if missed:
        print(f"warning: {missed} of {len(jobs)} PortWatch batches missing", file=sys.stderr)
    if not ports:
        raise RuntimeError("no PortWatch months")
    return {"source": "IMF PortWatch Daily_Ports_Data (monthly sums)", "latest_date": latest, "periods": periods,
            "ports": {k: ports[k] for k in sorted(ports, key=lambda p: int(p[4:]))}}


# ---------------------------------------------------------------------- build

def sides(config: dict[str, Any], rows: list[dict[str, Any]], period_key: str, seg_of: dict[str, str] | None = None) -> tuple[dict[tuple, float], set[tuple]]:
    """(period, segment, origin, destination, 'X' or 'M') -> tonnes, and the cells whose weight is missing."""
    seg_of, iso = seg_of or hs_codes(config), bulk.code_to_iso(config)
    name = lambda code: iso.get(code, f"m:{code}")
    hidden = set(config.get("hidden_partner_codes", []))
    hidden_by = {r: set(v) for r, v in config.get("hidden_by_reporter", {}).items()}
    excluded = {(e["reporter"], e["segment"]) for e in config.get("excluded", [])}
    out: dict[tuple, float] = defaultdict(float)
    unweighed: set[tuple] = set()
    for r in rows:
        seg = seg_of.get(r["hs"])
        if not seg or r["flow"] not in ("X", "M") or r["partner"] in hidden:
            continue
        reporter, partner = name(r["reporter"]), name(r["partner"])
        if r["flow"] == "X" and r["partner"] in hidden_by.get(reporter, set()):
            continue
        origin, dest = (reporter, partner) if r["flow"] == "X" else (partner, reporter)
        if origin == dest or (origin, "coal" if seg in KIND_OF.values() else seg) in excluded:
            continue
        key = (r[period_key], seg, origin, dest, r["flow"])
        if r["net_wgt_kg"] > 0:
            out[key] += r["net_wgt_kg"] / 1000
        else:
            unweighed.add(key)
    return out, unweighed


def sees_enough(years: dict[str, tuple[float, float]], basis_own: bool) -> bool:
    """Can the other side stand in for the one the annual figure rests on?

    Compared over the years both filed: a cargo that sails in December lands in January, so one
    year alone can look far off."""
    both = [v for v in years.values() if v[0] > 0 and v[1] > 0]
    own, mirror = sum(v[0] for v in both), sum(v[1] for v in both)
    basis, other = (own, mirror) if basis_own else (mirror, own)
    return bool(both) and other >= SEES_ENOUGH * basis


def coal_kinds(config: dict[str, Any], pairs: list[dict[str, Any]], kind_years: list[dict[str, Any]], rows: list[dict[str, Any]],
               periods: list[str], used: dict[str, list[str | None]], months: dict[str, list[int | None]]) -> dict[str, Any]:
    """Each coal pair's tonnes by kind, for the year and by month, from the same report as its total.

    What the kinds do not add up to is left over as unspecified. Where the two countries put the
    same coal under different codes, the other country's split is kept beside it, and the months
    that rest on the other report are left out: the switch would look like a change of coal."""
    year, _ = sides(config, kind_years, "period", KIND_OF)
    month, _ = sides(config, rows, "period", KIND_OF)
    names = [k for k, *_ in COAL_KINDS]
    annual, other, by_month = {}, {}, {}
    borrowed = []  # pairs whose split comes from the exporter while the tonnes are the importer's
    for p in pairs:
        key, o, d = f"coal|{p['origin']}|{p['destination']}", p["origin"], p["destination"]
        flow = "X" if p["basis"] == "origin_exports" else "M"
        mine = [year.get((p["year"], k, o, d, flow), 0.0) for k in names]
        theirs = [year.get((p["year"], k, o, d, "M" if flow == "X" else "X"), 0.0) for k in names]
        lend = flow == "M" and d in UNSORTED_IMPORTERS and sum(theirs) > 0
        if lend:
            mine, theirs = theirs, mine
            borrowed.append(key)
        if sum(mine) <= 0:
            continue
        fit = p["t"] / sum(mine)
        annual[key] = [round(v * (fit if lend else min(1.0, fit))) for v in mine]  # never more than the pair's total
        differs = sum(theirs) > 0 and sum(min(a / sum(mine), b / sum(theirs)) for a, b in zip(mine, theirs)) < KINDS_AGREE
        if differs:
            other[key] = [round(v / sum(theirs), 3) for v in theirs]
        # A month from the other report shows only the kinds both countries see alike: Australia files the
        # anthracite Korea lands as bituminous, which would read as anthracite falling to zero.
        share = lambda v: [x / sum(v) if sum(v) else None for x in v]
        alike = [b is not None and (max(a, b) < 0.01 or min(a, b) >= SEES_ENOUGH * max(a, b)) for a, b in zip(share(mine), share(theirs))]
        if key not in months:
            continue
        out: list[list[int | None]] = [[None] * len(periods) for _ in names]
        for i, m in enumerate(periods):
            side, total = used[key][i], months[key][i]
            if side is None or total is None or (differs and side != flow and not lend):
                continue
            values = [month.get((m, k, o, d, "X" if lend else side), 0.0) for k in names]
            if total > 0 and sum(values) <= 0:  # filed as coal, kind not given
                continue
            fit = total / sum(values) if sum(values) else 1.0
            fit = fit if lend else min(1.0, fit)
            for k, v in enumerate(values):
                if side == flow or lend or alike[k]:
                    out[k][i] = round(v * fit)
        by_month[key] = out
    return {"list": [{"id": k, "hs": hs, "name_ko": name} for k, hs, name in COAL_KINDS], "annual": annual, "other_report": other, "exporter_split": borrowed, "months": by_month}


def build(config: dict[str, Any], annual: dict[str, Any], annual_rows: list[dict[str, Any]], rows: list[dict[str, Any]], meta: dict[str, Any],
          port_months: dict[str, Any] | None, ports_year: dict[str, Any] | None, now: datetime,
          kind_years: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    periods = meta["periods"]
    as_year = [{**r, "year": r["period"]} for r in rows]
    fixed, repaired = bulk.repair_weights(config, as_year, UNIT_CHECK_MIN_KG)
    tonnes, unweighed = sides(config, fixed, "period")
    codes = bulk.reporter_codes(config)
    filed = {p: set(v) for p, v in meta["filed"].items()}
    annual_pairs = [p for p in annual["pairs"] if p["segment"] in SEGMENTS and p.get("mix")]
    year_rows, _ = bulk.repair_weights(config, [r for r in annual_rows if r["hs"] in hs_codes(config)])
    year_sides, _ = sides(config, year_rows, "year")

    def side(period: str, p: dict[str, Any], flow: str) -> float | None:
        reporter = codes.get(p["origin"] if flow == "X" else p["destination"])
        key = (period, p["segment"], p["origin"], p["destination"], flow)
        if reporter not in filed.get(period, set()) or key in unweighed:
            return None
        return tonnes.get(key, 0.0)

    pairs: dict[str, list[int | None]] = {}
    used: dict[str, list[str | None]] = {}  # which report each month rests on
    other_side: dict[str, int] = {}  # pair -> first month taken from the other country's report
    years = {r["year"] for r in annual_rows}
    for p in annual_pairs:
        # One side throughout, the one the annual figure rests on. Taking the larger side month by month
        # would count a cargo twice when it sails in one month and lands in the next (+11% on wheat).
        key, own = f"{p['segment']}|{p['origin']}|{p['destination']}", p["basis"] == "origin_exports"
        first, second = ("X", "M") if own else ("M", "X")
        stand_in = sees_enough({y: tuple(year_sides.get((y, p["segment"], p["origin"], p["destination"], f), 0.0) for f in ("X", "M")) for y in years}, own)
        values = [side(m, p, first) for m in periods]
        used[key] = [None if v is None else first for v in values]
        for i, m in enumerate(periods):
            if values[i] is None and stand_in:
                values[i] = side(m, p, second)
                if values[i] is not None:
                    used[key][i] = second
                    other_side.setdefault(key, i)
        if any(v is not None for v in values):
            pairs[key] = [None if v is None else round(v) for v in values]

    coverage, checks = {}, {}
    for seg in SEGMENTS:
        mine = [p for p in annual_pairs if p["segment"] == seg]
        total = sum(p["t"] for p in mine) or 1
        have = lambda p, i: (pairs.get(f"{seg}|{p['origin']}|{p['destination']}") or [None] * len(periods))[i] is not None
        coverage[seg] = [round(sum(p["t"] for p in mine if have(p, i)) / total, 3) for i in range(len(periods))]
        # Twelve months against the same year's annual figure: how well the two sources close.
        year_t = month_t = 0.0
        for p in mine:
            v = [pairs.get(f"{seg}|{p['origin']}|{p['destination']}", [None] * len(periods))[i] for i, m in enumerate(periods) if m[:4] == p["year"]]
            if len(v) == 12 and None not in v:
                year_t += p["t"]
                month_t += sum(v)
        checks[seg] = {"annual_t": round(year_t), "months_t": round(month_t), "ratio": round(month_t / year_t, 3) if year_t else None}

    observed: dict[str, dict[str, list[float | None]]] = {}
    if port_months and ports_year:
        kinds = [("dry_bulk", "import"), ("dry_bulk", "export"), ("tanker", "import"), ("tanker", "export")]
        for i, m in enumerate(periods):
            if m[:4] + "-" + m[4:] >= (port_months.get("latest_date") or "")[:7]:  # the last month seen may be half a month
                continue
            data = {"countries": [{"iso3": c["iso3"], "ports": [{**q, "year": {
                "dry_bulk": {"import_t": v[0], "export_t": v[1]}, "tanker": {"import_t": v[2], "export_t": v[3]}}}
                for q in c.get("ports", []) if (v := port_months["ports"].get(q["portid"], {}).get(m))]} for c in ports_year["countries"]]}
            for pid, cell in bulk.observed_ports(config, data).items():
                for kind, flow in kinds:
                    if f"{kind}_{flow}" in cell:
                        observed.setdefault(pid, {}).setdefault(f"{kind}_{flow}", [None] * len(periods))[i] = cell[f"{kind}_{flow}"]

    iso_of = {v: k for k, v in codes.items()}
    last = {iso_of[c]: max(m for m in periods if c in filed.get(m, set())) for c in {c for v in filed.values() for c in v} if c in iso_of}
    return {
        "schema_version": "bulk_trade_monthly_v1", "generated_at": now.isoformat(timespec="seconds"), "fetched_at": meta.get("fetched_at"),
        "source": "UN Comtrade monthly HS trade (net weight); IMF PortWatch Daily_Ports_Data (whole port, monthly sums)",
        "segments": list(SEGMENTS), "months": [f"{m[:4]}-{m[4:]}" for m in periods], "coverage": coverage, "checks": checks,
        "last_filed": {k: f"{v[:4]}-{v[4:]}" for k, v in sorted(last.items())},
        "never_filed": sorted(k for k in codes if k not in last),
        "pairs": pairs, "other_side": other_side,
        "coal_kinds": coal_kinds(config, [p for p in annual_pairs if p["segment"] == "coal"], kind_years, rows, periods, used, pairs) if kind_years else None,
        "ports": observed, "port_latest": (port_months or {}).get("latest_date"), "weight_repairs": len(repaired),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--fetch", action="store_true", help="refetch the Comtrade months")
    parser.add_argument("--fetch-ports", action="store_true", help="refetch the PortWatch months")
    args = parser.parse_args(argv)
    config = json.loads(bulk.CONFIG_PATH.read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    if args.fetch:
        key = os.environ.get("COMTRADE_API_KEY")
        if not key:
            print("COMTRADE_API_KEY missing", file=sys.stderr)
            return 1
        periods, client = window(now.date()), ComtradeMonthly(key)
        rows, filed = fetch(config, client, periods)
        if not rows:
            print("Comtrade returned no monthly rows; keeping the previous file", file=sys.stderr)
            return 1
        write_rows(RAW_PATH, rows)
        META_PATH.write_text(json.dumps({"periods": periods, "filed": filed, "fetched_at": now.isoformat(timespec="seconds"),
                                         "rows": len(rows), "calls": client.calls}, separators=(",", ":")) + "\n", encoding="utf-8")
        print(f"fetched {len(rows)} rows in {client.calls} calls", file=sys.stderr)
        years = sorted({p["year"] for p in bulk._load(bulk.OUTPUT_PATH)["pairs"] if p["segment"] == "coal"})
        write_rows(KINDS_YEAR_PATH, fetch_kind_years(config, bulk.ComtradeClient(key), years))
    if args.fetch_ports:
        try:
            ports = fetch_ports(sorted({c["iso3"] for c in config["countries"]}), window(now.date()), PortWatchPortsClient(90))
            PORTS_PATH.write_text(json.dumps(ports, separators=(",", ":")) + "\n", encoding="utf-8")
            print(f"fetched PortWatch months for {len(ports['ports'])} ports", file=sys.stderr)
        except Exception as exc:  # noqa: BLE001 — trade months stand on their own
            print(f"warning: PortWatch months not refreshed: {exc!r}"[:400], file=sys.stderr)
    meta, annual = bulk._load(META_PATH), bulk._load(bulk.OUTPUT_PATH)
    if not meta or not annual or not RAW_PATH.exists():
        print("no monthly cache; run with --fetch", file=sys.stderr)
        return 1
    rows = read_rows(RAW_PATH)
    ports = bulk._load(PORTS_PATH)
    if ports and ports["periods"] != meta["periods"]:  # kept from an earlier window: months still match by name
        print("note: PortWatch months are from an earlier run", file=sys.stderr)
    out = build(config, annual, bulk.read_raw(), rows, meta, ports, bulk._load(bulk.PORTS_YEAR_PATH), now,
                read_rows(KINDS_YEAR_PATH) if KINDS_YEAR_PATH.exists() else None)
    OUTPUT_PATH.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT_PATH.name}: {len(out['pairs'])} pairs, {len(out['ports'])} ports; closure {({k: v['ratio'] for k, v in out['checks'].items()})}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
