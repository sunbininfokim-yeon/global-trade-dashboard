"""What moves in boxes between intra-Asian economies: UN Comtrade HS-2 mix.

Per ordered country pair (origin -> destination): trailing 12 reported months
of trade by HS chapter, from the origin's export declarations or, when the
origin has not reported, the destination's import declarations (mirror).
Chapters are classed container_core / mixed / bulk_liquid; the mix is shown
for container cargo only.

Slow by nature (2-6 months behind): this is the structure that the weekly
PortWatch observations are read against, never a "current" figure. Writes only
``intra_asia_trade_mix_v1.json``. Fail-closed like the port monitor: a failed
reporter keeps its previous pairs (stale); nothing fetched -> nothing written.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "intra_asia_trade_mix.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "intra_asia_trade_mix_v1.json"
LANES_PATH = ROOT.parents[1] / "public" / "data" / "intra_asia_lanes_v1.json"
MONITOR_PATH = ROOT.parents[1] / "public" / "data" / "intra_asia_shipping_v1.json"
# Same laden-box weight the engine's cascade uses, so TEU here and there agree.
CASCADE_CONFIG_PATH = ROOT / "config" / "container_cascade.json"
SNAPSHOT_PATH = ROOT.parents[1] / "public" / "data" / "shipping_capacity_v1.json"
TOP_CORRIDOR_CHAPTERS = 5
TOP_CORRIDOR_PAIRS = 5
SCHEMA_VERSION = "intra_asia_trade_mix_v1"
API_URL = "https://comtradeapi.un.org/data/v1/get/C/M/HS"
ANNUAL_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"
# HS-2 aggregates carry no weight, so tonnes come from each reporter's own
# HS-6 annual world exports: $/kg per chapter. Refreshed at most yearly.
DENSITY_MAX_AGE_DAYS = 365
DENSITY_MIN_WEIGHED_SHARE = 0.5
# A reporter's $/kg more than this many times off the cross-reporter median is a
# unit error, not a price (China's HS 22 came out at $0.0036/kg against a
# median of $1.36, which made beverages 58% of all tonnes): use the median.
DENSITY_OUTLIER_FACTOR = 8.0
# Partners whose imports give a mirror density (one call, so a few large ones).
DENSITY_MIRROR_REPORTERS = 8
TOP_CHAPTERS = 8
CALL_SPACING_SECONDS = 1.5
RETRY_WAITS_SECONDS = (10, 30)  # transient errors: rate limit, 5xx, timeouts


# A reporter with fewer months than this in the lookback is behind: read further back, a year
# at a time, rather than annualize one month or lose it once that month leaves the lookback.
# China's monthly declarations stop at December 2024, Vietnam's and Kenya's at December 2023.
MIN_REPORTED_MONTHS = 6
MAX_LOOKBACK_MONTHS = 48
# The two sides of a pair declare different amounts (country of origin, transit, FOB against CIF),
# so a change of side is a jump in the figure, not in the trade. Keep last run's side unless the
# other one reaches more than this many months further.
STEADY_LAG_MONTHS = 3


class NoRows(Exception):
    """Comtrade answered but had nothing for a reporter that supplied figures last run."""


def _transient(exc: Exception) -> bool:
    if isinstance(exc, urllib.error.HTTPError):
        return exc.code == 429 or exc.code >= 500
    return isinstance(exc, (urllib.error.URLError, TimeoutError, ConnectionError))


def fetch_with_retry(client: Any, sleep: Callable[[float], None], method: str = "fetch", **kwargs: Any) -> list[dict[str, Any]]:
    """One Comtrade call, retried on transient errors only (a bad request fails at once)."""

    call = getattr(client, method)
    for wait in (*RETRY_WAITS_SECONDS, None):
        try:
            return call(**kwargs)
        except Exception as exc:
            if wait is None or not _transient(exc):
                raise
            sleep(wait)
    raise AssertionError("unreachable")


def _month_index(period: str) -> int:
    return int(period[:4]) * 12 + int(period[4:6])


def keeps_side(kept: dict[str, Any], other: dict[str, Any]) -> bool:
    """Whether last run's side of a pair still stands against the other side's declarations."""

    if not kept.get("period_to"):
        return False
    months = kept.get("months_reported") or 0
    return (_month_index(other["period_to"]) - _month_index(kept["period_to"]) <= STEADY_LAG_MONTHS
            and months >= min(MIN_REPORTED_MONTHS, other["months_reported"]))


def month_list(end: date, count: int) -> list[str]:
    """``count`` YYYYMM periods ending at ``end``'s month, oldest first."""

    year, month = end.year, end.month
    out = []
    for _ in range(count):
        out.append(f"{year}{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return out[::-1]


class ComtradeClient:
    def __init__(self, api_key: str, timeout_seconds: int = 90) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    def _get(self, url: str, params: dict[str, str]) -> list[dict[str, Any]]:
        request = urllib.request.Request(
            url + "?" + urllib.parse.urlencode(params),
            headers={"Ocp-Apim-Subscription-Key": self.api_key, "User-Agent": "global-trade-dashboard/1.0", "Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            body = json.load(response)
        if not isinstance(body, dict) or body.get("error") or not isinstance(body.get("data"), list):
            raise RuntimeError(f"Comtrade error: {str(body.get('error') if isinstance(body, dict) else body)[:200]}")
        if body.get("mayBeTruncated"):
            raise RuntimeError("Comtrade response may be truncated")
        return body["data"]

    def fetch_annual_hs6_exports(self, *, reporter: str, year: int) -> list[dict[str, Any]]:
        return self._get(ANNUAL_URL, {
            "reporterCode": reporter, "partnerCode": "0", "period": str(year), "cmdCode": "AG6", "flowCode": "X",
            "partner2Code": "0", "customsCode": "C00", "motCode": "0", "includeDesc": "false",
        })

    def fetch_annual_hs6_imports_from(self, *, reporters: list[str], partner: str, year: int) -> list[dict[str, Any]]:
        return self._get(ANNUAL_URL, {
            "reporterCode": ",".join(reporters), "partnerCode": partner, "period": str(year), "cmdCode": "AG6", "flowCode": "M",
            "partner2Code": "0", "customsCode": "C00", "motCode": "0", "includeDesc": "false",
        })

    def fetch(self, *, reporter: str, partners: list[str], flow: str, periods: list[str]) -> list[dict[str, Any]]:
        params = {
            "reporterCode": reporter,
            "partnerCode": ",".join(partners),
            "period": ",".join(periods),
            "cmdCode": "AG2",
            "flowCode": flow,
            "partner2Code": "0",
            "customsCode": "C00",
            "motCode": "0",
            "includeDesc": "false",
        }
        return self._get(API_URL, params)


def _value(row: dict[str, Any], field: str) -> float | None:
    value = row.get(field)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value < 0:
        return None
    return float(value)


def tidy(rows: list[dict[str, Any]], *, reporter: str, flow: str) -> dict[tuple[str, str], dict[str, dict[str, float]]]:
    """{(partner, period): {chapter: {usd, kg}}} for well-formed total rows only."""

    out: dict[tuple[str, str], dict[str, dict[str, float]]] = {}
    for row in rows:
        chapter = str(row.get("cmdCode") or "")
        if (
            str(row.get("reporterCode")) != reporter
            or str(row.get("flowCode")) != flow
            or len(chapter) != 2 or not chapter.isdigit()
            or str(row.get("partner2Code", "0")) != "0"
            or str(row.get("customsCode", "C00")) != "C00"
            or str(row.get("motCode", "0")) != "0"
        ):
            continue
        usd = _value(row, "primaryValue")
        if usd is None:
            continue
        cell = out.setdefault((str(row.get("partnerCode")), str(row.get("period"))), {})
        kg = _value(row, "netWgt")
        cell[chapter] = {"usd": usd, "kg": kg if kg else None}  # 0 kg = not reported
    return out


def value_density(rows: list[dict[str, Any]], reporter: str, field: str = "reporterCode") -> dict[str, float]:
    """$/kg per HS chapter from HS-6 rows that declare both value and weight.

    A chapter counts only if rows with weight cover at least half its value.
    ``field="partnerCode"`` reads partners' imports from ``reporter`` (mirror).
    """

    usd: dict[str, float] = {}
    weighed: dict[str, list[float]] = {}
    for row in rows:
        code = str(row.get("cmdCode") or "")
        if str(row.get(field)) != reporter or len(code) != 6 or not code.isdigit():
            continue
        value, kg = _value(row, "primaryValue"), _value(row, "netWgt")
        if not value:
            continue
        chapter = code[:2]
        usd[chapter] = usd.get(chapter, 0.0) + value
        if kg:
            cell = weighed.setdefault(chapter, [0.0, 0.0])
            cell[0] += value
            cell[1] += kg
    return {
        chapter: round(v / kg, 4)
        for chapter, (v, kg) in sorted(weighed.items())
        if usd[chapter] and v / usd[chapter] >= DENSITY_MIN_WEIGHED_SHARE and kg > 0
    }


def pooled_density(by_reporter: dict[str, dict[str, Any]]) -> dict[str, float]:
    """Median $/kg per chapter across reporters (for Taiwan and missing chapters)."""

    chapters: dict[str, list[float]] = {}
    for entry in by_reporter.values():
        for chapter, value in (entry.get("usd_per_kg") or {}).items():
            chapters.setdefault(chapter, []).append(value)
    out = {}
    for chapter, values in sorted(chapters.items()):
        values.sort()
        mid = len(values) // 2
        out[chapter] = round(values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2, 4)
    return out


def pair_mix(
    months: dict[str, dict[str, dict[str, float]]],
    classes: dict[str, str],
    names: dict[str, str],
    window: int,
    density: dict[str, float] | None = None,
    top_chapters: int = TOP_CHAPTERS,
    monthly: bool = True,
) -> dict[str, Any] | None:
    """Trailing ``window`` reported months for one pair, container-class mix."""

    every = sorted(months)
    reported = every[-window:]
    if not reported:
        return None
    totals: dict[str, dict[str, float]] = {}
    for period in reported:
        for chapter, cell in months[period].items():
            agg = totals.setdefault(chapter, {"usd": 0.0, "kg": 0.0, "kg_months": 0})
            agg["usd"] += cell["usd"]
            if cell.get("kg") is not None:
                agg["kg"] += cell["kg"]
                agg["kg_months"] += 1
    # Container-core tonnes: declared weight where a cell has it, else value /
    # the origin's $/kg for that chapter; scaled up by value to what neither
    # covers, and only if at least half the value is covered.
    density = density or {}
    core_usd = core_usd_weighed = core_kg = 0.0
    for period in reported:
        for chapter, cell in months[period].items():
            if classes.get(chapter) != "container_core":
                continue
            core_usd += cell["usd"]
            if cell.get("kg") is not None:
                core_usd_weighed += cell["usd"]
                core_kg += cell["kg"]
            elif density.get(chapter):
                core_usd_weighed += cell["usd"]
                core_kg += cell["usd"] / density[chapter]
    coverage = core_usd_weighed / core_usd if core_usd else 0.0
    core_t = core_kg / 1000 * core_usd / core_usd_weighed if coverage >= 0.5 else None
    by_class = {"container_core": 0.0, "mixed": 0.0, "bulk_liquid": 0.0}
    for chapter, agg in totals.items():
        by_class[classes.get(chapter, "mixed")] += agg["usd"]
    total = sum(by_class.values())
    core = by_class["container_core"]
    if total <= 0:
        return None
    ranked = sorted(
        ((chapter, agg) for chapter, agg in totals.items() if classes.get(chapter) == "container_core"),
        key=lambda item: item[1]["usd"],
        reverse=True,
    )
    return {
        "period_from": reported[0],
        "period_to": reported[-1],
        "months_reported": len(reported),
        "total_usd": round(total),
        "container_core_usd": round(core),
        # Comparable across pairs with short coverage (China's monthly series
        # stops early): scaled to the window. Corridor sums use this.
        "container_core_usd_annualized": round(core * window / len(reported)),
        "weight_coverage": round(coverage, 4),
        "container_core_t_est_annualized": round(core_t * window / len(reported)) if core_t is not None else None,
        "class_share": {key: round(value / total, 4) for key, value in by_class.items()},
        # Every reported month in the lookback (not just the window), $M.
        # (empty when the config turns the series off: the global view has 30x more pairs)
        "monthly_container_core_usd_m": [
            [period, round(sum(c["usd"] for ch, c in months[period].items() if classes.get(ch) == "container_core") / 1e6, 1)]
            for period in every
        ] if monthly else [],
        "top_container_chapters": [
            {
                "hs2": chapter,
                "name_ko": names.get(chapter, f"HS {chapter}"),
                "usd": round(agg["usd"]),
                "share_of_container_core": round(agg["usd"] / core, 4) if core else None,
                # Weight only when every month in the window reported it.
                "kg": round(agg["kg"]) if agg["kg_months"] == len(reported) else None,
            }
            for chapter, agg in ranked[:top_chapters]
        ],
    }


def compact_chapters(pairs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Top chapters as [hs2, usd, share, kg] rows (names live once, top level)."""

    return [{**p, "top_container_chapters": [[c["hs2"], c["usd"], c["share_of_container_core"], c["kg"]]
                                              for c in p.get("top_container_chapters", [])]} for p in pairs]


def expand_chapters(pair: dict[str, Any], names: dict[str, str]) -> dict[str, Any]:
    """Read either form of top chapters back as dicts (a compact previous file)."""

    rows = pair.get("top_container_chapters", [])
    if rows and isinstance(rows[0], list):
        pair = {**pair, "top_container_chapters": [
            {"hs2": h, "name_ko": names.get(h, f"HS {h}"), "usd": u, "share_of_container_core": sh, "kg": kg} for h, u, sh, kg in rows]}
    return pair


def split_specs(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Countries drawn as more than one port node, from config["node_splits"].

    The intra-Asia config predates node_splits and carries china_split
    (CHN_N / CHN_S); it is read as the same thing.
    """

    if "node_splits" in config:
        return config["node_splits"]
    legacy = config.get("china_split")
    if not legacy:
        return {}
    north = legacy.get("default_north_share", 0.65)
    return {"CHN": {"nodes": legacy.get("node_hubs", {}), "default": {"CHN_N": north, "CHN_S": round(1 - north, 4)},
                    "partner_overrides": legacy.get("partner_overrides", {})}}


def node_shares(config: dict[str, Any], monitor: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Each split country's share per node.

    From the hubs' year-average container port calls (or tonnes, per the
    split's "metric") in the port monitor
    (Shanghai, Ningbo, Qingdao vs Shenzhen, Guangzhou for China). Port calls,
    not PortWatch's draught-based tonnes: on real data the tonnes put
    Shenzhen's imports at 1/25 of its exports and the import split at 96%
    north, while calls give about 72% north, close to published TEU
    throughput (about 2/3). The configured default applies where a node has
    no hub data, and wherever any one listed hub is missing: a node that
    lost one of its hubs would otherwise look smaller than it is.

    Region overrides are written against the default (US trade with Asia
    leans West: 0.65 vs a 0.45 default). On observed shares they become a
    tilt: each node's observed share times override / default, renormalized,
    so the observation moves every region and a one-sided override (Europe
    all East Coast) stays one-sided.
    """

    hubs = {h.get("id"): h for h in (monitor or {}).get("hub_ports", []) if isinstance(h, dict)}
    out = {}
    for iso3, spec in split_specs(config).items():
        metric = spec.get("metric", "container_port_calls")
        totals, complete = {}, True
        for node, ids in (spec.get("nodes") or {}).items():
            means = [hub_mean(hubs.get(i), metric) for i in ids]
            complete = complete and bool(ids) and all(isinstance(v, (int, float)) and v > 0 for v in means)
            totals[node] = sum(v for v in means if isinstance(v, (int, float)))
        observed = sum(totals.values())
        default = dict(spec.get("default") or {})
        regions = spec.get("region_overrides", {})
        if totals and complete and all(v > 0 for v in totals.values()):
            shares, basis = {n: round(v / observed, 4) for n, v in totals.items()}, SPLIT_BASIS[metric]
            regions = {region: tilt(shares, default, override) for region, override in regions.items()}
        else:
            shares, basis = default, "config_default"
        out[iso3] = {"shares": shares, "basis": basis, "partner_overrides": spec.get("partner_overrides", {}),
                     "region_overrides": regions}
    return out


SPLIT_BASIS = {"container_port_calls": "portwatch_hub_port_calls_365d", "container_tonnes": "portwatch_hub_container_tonnes_365d"}


def hub_mean(hub: dict[str, Any] | None, metric: str) -> float | None:
    """A hub's year-average for the split metric.

    container_tonnes is PortWatch's draught-based import + export tonnes.
    Calls understate ports served by the largest ships (US West Coast: 35%
    of the eight US hubs' calls but about 48% of their tonnes, close to
    published TEU); tonnes are skewed where draught readings are (Shenzhen),
    so each split picks its metric in config.
    """

    metrics = (hub or {}).get("metrics") or {}
    if metric == "container_tonnes":
        parts = [(metrics.get(k) or {}).get("trailing_365d_mean") for k in ("container_import_t", "container_export_t")]
        return sum(parts) if all(isinstance(v, (int, float)) for v in parts) else None
    if metric not in SPLIT_BASIS:
        raise ValueError(f"unknown node split metric {metric!r}")
    return (metrics.get(metric) or {}).get("trailing_365d_mean")


def tilt(observed: dict[str, float], default: dict[str, float], override: dict[str, float]) -> dict[str, float]:
    """A region override re-expressed as a tilt on observed node shares."""

    if not all(default.get(node, 0) > 0 for node in override):
        return dict(override)  # nothing to scale against: keep it absolute
    weights = {node: observed.get(node, 0.0) * override.get(node, 0.0) / default[node] for node in observed}
    total = sum(weights.values())
    return {node: round(w / total, 4) for node, w in weights.items()} if total > 0 else dict(override)


def china_split(config: dict[str, Any], monitor: dict[str, Any] | None) -> dict[str, Any]:
    """The intra-Asia screen's view of China's split (north share, both directions)."""

    spec = split_specs(config).get("CHN", {})
    chn = node_shares(config, monitor).get("CHN")
    north = chn["shares"].get("CHN_N", 0.0) if chn else 0.0
    basis = chn["basis"] if chn else "config_default"
    return {
        "node_hubs": spec.get("nodes", {}),
        "north_share": {"exports": north, "imports": north},
        "basis": {"exports": basis, "imports": basis},
    }


def sea_share(pair: dict[str, Any], by_nodes: dict[frozenset, dict[str, Any]]) -> float:
    """Share of a pair's value on sea legs (a leg with no lane counts as sea)."""

    legs = pair.get("legs") or [{"a": pair["origin"], "b": pair["destination"], "share": 1.0}]
    return sum(leg["share"] for leg in legs if not (by_nodes.get(frozenset((leg["a"], leg["b"]))) or {}).get("overland"))


def trade_totals(pairs: list[dict[str, Any]], lanes: dict[str, Any] | None = None) -> dict[str, Any]:
    """All pairs, annualized: container value and the laden TEU where weight allows."""

    value = lambda p: p.get("container_core_usd_annualized", p["container_core_usd"])
    usd = sum(value(p) for p in pairs)
    weighed = [p for p in pairs if p.get("container_core_teu_est_annualized") is not None]
    by_nodes = {frozenset((lane["a"], lane["b"])): lane for lane in (lanes or {}).get("lanes", [])}
    return {
        "container_core_usd": round(usd),
        "sea_container_core_usd": round(sum(value(p) * sea_share(p, by_nodes) for p in pairs)),
        # null, not 0, when no pair has weight: Comtrade's HS-2 aggregates carry
        # no netWgt, and "0 TEU" would read as a measurement.
        "teu_est": round(sum(p["container_core_teu_est_annualized"] for p in weighed)) if weighed else None,
        # Share of the value whose pairs carry a TEU estimate (the TEU total covers only those).
        "teu_value_coverage": round(sum(value(p) for p in weighed) / usd, 4) if usd else None,
    }


def trade_lanes(pairs: list[dict[str, Any]], lanes: dict[str, Any] | None, groups: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """Sea container trade between region groups, each direction separately.

    The ocean trade lanes (Asia-Europe, transpacific, transatlantic) that the
    chokepoint view misses when they cross no strait. Values and TEU are the
    seaborne part only (overland legs out), so Mexico-US barely registers.
    Directions differ a lot (Asia ships far more to Europe than back); the
    gap in TEU is roughly what moves back as empty containers.
    """

    if not groups:
        return None
    group_of = {iso3: g["id"] for g in groups for iso3 in g.get("members", [])}
    by_nodes = {frozenset((lane["a"], lane["b"])): lane for lane in (lanes or {}).get("lanes", [])}
    value = lambda p: p.get("container_core_usd_annualized", p["container_core_usd"])
    cells: dict[tuple[str, str], dict[str, Any]] = {}
    for p in pairs:
        a, b = group_of.get(p["origin"]), group_of.get(p["destination"])
        if not a or not b:
            continue
        sea = sea_share(p, by_nodes)
        cell = cells.setdefault((a, b), {"from": a, "to": b, "usd": 0.0, "sea_usd": 0.0, "sea_teu": 0.0, "teu_known": True, "pairs": []})
        cell["usd"] += value(p)
        cell["sea_usd"] += value(p) * sea
        teu = p.get("container_core_teu_est_annualized")
        if teu is None:
            cell["teu_known"] = False
        else:
            cell["sea_teu"] += teu * sea
        cell["pairs"].append((value(p) * sea, p["origin"], p["destination"]))
    out = []
    for cell in cells.values():
        top = sorted(cell.pop("pairs"), reverse=True)[:3]
        known = cell.pop("teu_known")
        out.append({**cell, "usd": round(cell["usd"]), "sea_usd": round(cell["sea_usd"]),
                    "sea_teu": round(cell["sea_teu"]) if known else None,
                    "top_pairs": [{"origin": o, "destination": d, "sea_usd": round(v)} for v, o, d in top if v > 0]})
    out.sort(key=lambda c: -c["sea_usd"])
    return {"groups": [{"id": g["id"], "name_ko": g["name_ko"], "members": g.get("members", [])} for g in groups], "flows": out}


def pair_legs(origin: str, dest: str, shares: dict[str, dict[str, Any]], regions: dict[str, str] | None = None) -> list[dict[str, Any]]:
    """Node-level legs for a country pair; split countries fan out to their nodes.

    A split country's shares can depend on the partner: a named partner
    (Hong Kong goes to south China) or the partner's region (US trade with
    Asia leans to the West Coast, with Europe to the East Coast).
    """

    regions = regions or {}

    def nodes(iso3: str, partner: str) -> list[tuple[str, float]]:
        spec = shares.get(iso3)
        if not spec:
            return [(iso3, 1.0)]
        chosen = (spec["partner_overrides"].get(partner)
                  or spec["region_overrides"].get(regions.get(partner, ""))
                  or spec["shares"])
        return [(node, share) for node, share in chosen.items() if share > 0]

    return [
        {"a": a, "b": b, "share": round(sa * sb, 4)}
        for a, sa in nodes(origin, dest)
        for b, sb in nodes(dest, origin)
        if sa * sb > 0
    ]


def corridor_exposure(pairs: list[dict[str, Any]], lanes: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Container trade over each corridor: each pair's legs whose lane crosses it.

    A pair with China splits across its CHN_N / CHN_S legs by share; overland
    legs (Hong Kong <-> south China) cross nothing. Chapter totals add each
    pair's top chapters only, so a corridor's chapter shares are of what those
    top lists cover (the bulk of container value).
    """

    if not lanes:
        return []
    by_nodes = {frozenset((lane["a"], lane["b"])): lane for lane in lanes.get("lanes", [])}
    value = lambda p: p.get("container_core_usd_annualized", p["container_core_usd"])
    # Shares are of seaborne trade: overland legs (Mexico/Canada-US, Hong Kong-
    # south China, EU neighbours) would otherwise swell the denominator.
    total = sum(value(p) * sea_share(p, by_nodes) for p in pairs)
    out = []
    for corridor in lanes.get("corridors", []):
        usd = teu = 0.0
        teu_known = True
        chapters: dict[str, dict[str, Any]] = {}
        contributions: list[tuple[float, dict[str, Any]]] = []
        for p in pairs:
            share = sum(
                leg["share"] for leg in p.get("legs", [])
                if corridor["id"] in (by_nodes.get(frozenset((leg["a"], leg["b"]))) or {}).get("corridors", [])
            )
            if share <= 0:
                continue
            usd += value(p) * share
            if p.get("container_core_teu_est_annualized") is None:
                teu_known = False
            else:
                teu += p["container_core_teu_est_annualized"] * share
            contributions.append((value(p) * share, p))
            scale = value(p) * share / p["container_core_usd"] if p["container_core_usd"] else 0
            for c in p.get("top_container_chapters", []):
                agg = chapters.setdefault(c["hs2"], {"hs2": c["hs2"], "name_ko": c["name_ko"], "usd": 0.0})
                agg["usd"] += c["usd"] * scale
        for agg in chapters.values():
            agg["usd"] = round(agg["usd"])
        listed = sum(c["usd"] for c in chapters.values())
        out.append({
            "id": corridor["id"],
            "name_ko": corridor["name_ko"],
            "strait_monitor_id": corridor.get("strait_monitor_id"),
            "pairs": len(contributions),
            "container_core_usd": round(usd),
            "share_of_intra_asia": round(usd / total, 4) if total else None,
            # Laden TEU a year, estimated; null if any contributing pair lacks weight.
            "container_core_teu_est": round(teu) if teu_known and contributions else None,
            "top_chapters": [
                {**c, "share": round(c["usd"] / listed, 4)}
                for c in sorted(chapters.values(), key=lambda c: c["usd"], reverse=True)[:TOP_CORRIDOR_CHAPTERS]
            ] if listed else [],
            "top_pairs": [
                {"origin": p["origin"], "destination": p["destination"], "container_core_usd": round(v)}
                for v, p in sorted(contributions, key=lambda item: item[0], reverse=True)[:TOP_CORRIDOR_PAIRS]
            ],
        })
    return out


def refresh_densities(
    countries: list[dict[str, Any]],
    previous: dict[str, Any] | None,
    client: Any,
    today: date,
    sleep: Callable[[float], None],
) -> tuple[dict[str, dict[str, Any]], list[dict[str, str]]]:
    """Per country $/kg by chapter, reusing last year's unless older than a year.

    Tries last year, then the year before (annual data lands late). A country
    with no HS-6 weights of its own (Vietnam and the UAE stopped filing
    annual HS-6; Taiwan never reports) gets a mirror density: its partners'
    imports from it (CIF, so a few percent above FOB). A failure keeps the
    previous densities and never fails the run: tonnes are optional.
    """

    old = ((previous or {}).get("value_density") or {}).get("by_reporter") or {}
    out: dict[str, dict[str, Any]] = {}
    errors: list[dict[str, str]] = []
    mirror_pool = [c["m49"] for c in countries if c.get("reports")]
    for country in countries:
        prior = old.get(country["iso3"])
        try:
            fresh_enough = prior and (today - date.fromisoformat(prior["fetched_on"])).days < DENSITY_MAX_AGE_DAYS
        except (KeyError, TypeError, ValueError):
            fresh_enough = False
        if fresh_enough:
            out[country["iso3"]] = prior
            continue
        try:
            attempts = [("reporter_exports", year) for year in (today.year - 1, today.year - 2)] if country.get("reports") else []
            attempts += [("mirror_partner_imports", year) for year in (today.year - 1, today.year - 2)]
            reporters = [m for m in mirror_pool if m != country["m49"]][:DENSITY_MIRROR_REPORTERS]
            for basis, year in attempts:
                sleep(CALL_SPACING_SECONDS)
                if basis == "reporter_exports":
                    rows = fetch_with_retry(client, sleep, method="fetch_annual_hs6_exports", reporter=country["m49"], year=year)
                    density = value_density(rows, country["m49"])
                else:
                    rows = fetch_with_retry(client, sleep, method="fetch_annual_hs6_imports_from", reporters=reporters, partner=country["m49"], year=year)
                    density = value_density(rows, country["m49"], field="partnerCode")
                if density:
                    out[country["iso3"]] = {"year": year, "fetched_on": today.isoformat(), "usd_per_kg": density, "basis": basis}
                    break
            else:
                raise RuntimeError("no HS-6 weights in the last two years, own or mirrored")
        except Exception as exc:
            errors.append({"id": country["iso3"], "error": str(exc)[:200]})
            if prior:
                out[country["iso3"]] = prior
    return out, errors


CLOSURE_SPEED_KN = 16.0  # service speed of intra-Asia feeders/regional ships
CLOSURE_LOAD_FACTOR = 0.8  # laden share of slots on the round voyage


def corridor_closures(pairs: list[dict[str, Any]], lanes: dict[str, Any] | None, deployed_teu: float | None) -> list[dict[str, Any]]:
    """If a corridor with a configured detour closes: cargo affected and ships needed.

    Each leg crossing it takes its lane's detour. Extra capacity on the water =
    sum(annual laden TEU x extra sea days) / 365 / load factor: the slots tied
    up by the longer voyages, comparable with the cascade's deployed intra-Asia
    TEU. Legs whose port is inside the corridor have no detour and are counted
    as stranded instead.
    """

    if not lanes:
        return []
    by_nodes = {frozenset((lane["a"], lane["b"])): lane for lane in lanes.get("lanes", [])}
    value = lambda p: p.get("container_core_usd_annualized", p["container_core_usd"])
    out = []
    for corridor in lanes.get("corridors", []):
        detour = corridor.get("closure_detour")
        if not detour:
            continue
        usd = teu = stranded_usd = teu_days = nm_weighted = 0.0
        exit_usd = exit_nm = exit_teu_days = 0.0
        teu_known = True
        for p in pairs:
            for leg in p.get("legs", []):
                lane = by_nodes.get(frozenset((leg["a"], leg["b"])))
                d = ((lane or {}).get("closure_detours") or {}).get(corridor["id"])
                if not d:
                    continue
                leg_usd = value(p) * leg["share"]
                if d.get("no_alternative"):
                    stranded_usd += leg_usd
                    # The milder case (only the far end shut): out the open end instead.
                    if exit_ := d.get("inside_exit"):
                        exit_usd += leg_usd
                        exit_nm += leg_usd * exit_["extra_nm"]
                        exit_teu_days += (p.get("container_core_teu_est_annualized") or 0) * leg["share"] * exit_["extra_nm"] / (CLOSURE_SPEED_KN * 24)
                    continue
                usd += leg_usd
                nm_weighted += leg_usd * d["extra_nm"]
                leg_teu = p.get("container_core_teu_est_annualized")
                if leg_teu is None:
                    teu_known = False
                    continue
                teu += leg_teu * leg["share"]
                teu_days += leg_teu * leg["share"] * d["extra_nm"] / (CLOSURE_SPEED_KN * 24)
        extra_capacity = teu_days / 365 / CLOSURE_LOAD_FACTOR if teu_known else None
        exit_cfg = detour.get("inside_exit")
        partial = {
            "scenario_ko": exit_cfg.get("scenario_ko"),
            "via_ko": exit_cfg.get("via_ko"),
            "rerouted_usd": round(exit_usd),
            "avg_extra_nm": round(exit_nm / exit_usd) if exit_usd else None,
            "still_stranded_usd": round(stranded_usd - exit_usd),
            # On top of the full closure's detours: the far end is shut in both cases.
            "extra_capacity_teu": round((teu_days + exit_teu_days) / 365 / CLOSURE_LOAD_FACTOR) if teu_known else None,
        } if exit_cfg else None
        out.append({
            "id": corridor["id"],
            "name_ko": corridor["name_ko"],
            "via_ko": detour.get("via_ko"),
            "affected_usd": round(usd),
            "affected_teu": round(teu) if teu_known else None,
            "stranded_usd": round(stranded_usd),
            "avg_extra_nm": round(nm_weighted / usd) if usd else None,
            "avg_extra_days": round(nm_weighted / usd / (CLOSURE_SPEED_KN * 24), 2) if usd else None,
            "extra_capacity_teu": round(extra_capacity) if extra_capacity is not None else None,
            "share_of_intra_asia_deployed_pct": round(extra_capacity / deployed_teu * 100, 2) if extra_capacity is not None and deployed_teu else None,
            "assumptions": {"speed_kn": CLOSURE_SPEED_KN, "load_factor": CLOSURE_LOAD_FACTOR, "intra_asia_deployed_teu": deployed_teu},
            **({"far_end_only": partial} if partial else {}),
        })
    return out


OBSERVED_MIN_DAYS = 300  # of the last 365: a shorter record is not a year


def observed_check(corridors: list[dict[str, Any]], chokepoints_live: dict[str, Any] | None,
                   tonnes_per_teu: float | None, spec: dict[str, Any] | None) -> dict[str, Any] | None:
    """Each corridor's modelled cargo against PortWatch's observed container transits.

    The model routes every leg by the shortest sea route; ships may not (the
    Red Sea diversion round the Cape). Observed = PortWatch's estimated
    container trade tonnes over the last 365 days at the chokepoint, which
    also carries trade outside the 30 economies and transshipment, so it
    normally exceeds the model. The ratio is therefore read against its usual
    level: the median over baseline corridors where routing is undisturbed.
    ``vs_baseline`` near 1 = the model's routing holds; well below = cargo is
    going round; well above = diverted cargo arriving.
    """

    if not spec or not chokepoints_live or not tonnes_per_teu:
        return None
    rows = []
    for corridor in corridors:
        live = chokepoints_live.get(corridor["id"]) or {}
        history = (((live.get("metric_histories") or {}).get("container") or {}).get("history")) or []
        values = [x.get("value") for x in history[-365:] if isinstance(x.get("value"), (int, float))]
        teu = corridor.get("container_core_teu_est")
        if len(values) < OBSERVED_MIN_DAYS or not teu:
            continue
        observed = sum(values) / len(values) * 365
        model = teu * tonnes_per_teu
        rows.append({"id": corridor["id"], "observed_container_t": round(observed), "model_container_t": round(model),
                     "ratio": round(observed / model, 3), "days": len(values), "latest_date": history[-1].get("date")})
    baseline_ids = spec.get("baseline_corridors", [])
    ratios = sorted(r["ratio"] for r in rows if r["id"] in baseline_ids)
    if not ratios:
        return None
    mid = len(ratios) // 2
    baseline = ratios[mid] if len(ratios) % 2 else (ratios[mid - 1] + ratios[mid]) / 2
    for r in rows:
        r["vs_baseline"] = round(r["ratio"] / baseline, 3)
    return {"baseline_corridors": baseline_ids, "baseline_ratio": round(baseline, 3), "window_days": 365,
            "source": "PortWatch chokepoint capacity_container (estimated trade tonnes)", "corridors": rows}


def collect(
    config: dict[str, Any],
    previous: dict[str, Any] | None,
    *,
    client: Any,
    lanes: dict[str, Any] | None = None,
    monitor: dict[str, Any] | None = None,
    tonnes_per_teu: float | None = None,
    deployed_teu: float | None = None,
    chokepoints_live: dict[str, Any] | None = None,
    today: date | None = None,
    now: datetime | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    today = today or datetime.now(timezone.utc).date()
    countries = config["countries"]
    by_m49 = {c["m49"]: c for c in countries}
    classes = {chapter: cls for cls, chapters in config["chapter_classes"].items() for chapter in chapters}
    names = config.get("chapter_names_ko", {})
    window = int(config.get("window_months", 12))
    lookback = int(config.get("lookback_months", 24))
    # The current month is never reported yet: end at last month. Comtrade takes
    # at most 12 periods per call, so the lookback goes in 12-month chunks.
    periods = month_list(date(today.year, today.month, 1) - timedelta(days=1), lookback)
    chunks = [periods[i:i + 12] for i in range(0, len(periods), 12)]
    further = month_list(date(today.year, today.month, 1) - timedelta(days=1), max(lookback, MAX_LOOKBACK_MONTHS))[:-lookback]
    earlier = [further[max(0, i - 12):i] for i in range(len(further), 0, -12)]  # latest year first

    exports: dict[tuple[str, str], dict[str, dict]] = {}   # (origin, dest) -> {period: chapters}
    imports: dict[tuple[str, str], dict[str, dict]] = {}   # (origin, dest) as seen by dest
    errors: list[dict[str, str]] = []
    densities, density_errors = refresh_densities(countries, previous, client, today, sleep)
    # The median is of reporters' own exports; mirrored (CIF) densities don't vote.
    pooled = pooled_density({k: v for k, v in densities.items() if v.get("basis", "reporter_exports") == "reporter_exports"})
    density_outliers: list[dict[str, Any]] = []

    def density_for(iso3: str) -> dict[str, float]:
        own = densities.get(iso3, {}).get("usd_per_kg") or {}
        merged = dict(pooled)
        for chapter, value in own.items():
            median = pooled.get(chapter)
            if median and not (median / DENSITY_OUTLIER_FACTOR <= value <= median * DENSITY_OUTLIER_FACTOR):
                continue  # unit error: keep the median
            merged[chapter] = value
        return merged

    for iso3, entry in densities.items():
        for chapter, value in (entry.get("usd_per_kg") or {}).items():
            median = pooled.get(chapter)
            if median and not (median / DENSITY_OUTLIER_FACTOR <= value <= median * DENSITY_OUTLIER_FACTOR):
                density_outliers.append({"reporter": iso3, "hs2": chapter, "usd_per_kg": value, "median_usd_per_kg": median})
    old_pairs = {(p.get("origin"), p.get("destination")): expand_chapters(p, names)
                 for p in (previous or {}).get("pairs", []) if isinstance(p, dict)}
    # Reporters whose declarations stand behind last run's figures.
    suppliers = {o if p.get("basis") == "origin_exports_fob" else d for (o, d), p in old_pairs.items()}
    fetched_reporters: set[str] = set()
    first = True

    def fetch_reporter(reporter: dict[str, Any]) -> None:
        nonlocal first
        partners = [c["m49"] for c in countries if c["m49"] != reporter["m49"]]
        any_months = False
        for flow in ("X", "M"):
            seen: set[str] = set()

            def read(chunk: list[str]) -> None:
                nonlocal first
                if not first:
                    sleep(CALL_SPACING_SECONDS)
                first = False
                rows = fetch_with_retry(client, sleep, reporter=reporter["m49"], partners=partners, flow=flow, periods=chunk)
                for (partner, period), chapters in tidy(rows, reporter=reporter["m49"], flow=flow).items():
                    if partner not in by_m49:
                        continue
                    seen.add(period)
                    key = (reporter["m49"], partner) if flow == "X" else (partner, reporter["m49"])
                    (exports if flow == "X" else imports).setdefault(key, {})[period] = chapters

            for chunk in chunks:
                read(chunk)
            for chunk in earlier:
                if len(seen) >= MIN_REPORTED_MONTHS:
                    break
                read(chunk)
            any_months = any_months or bool(seen)
        if not any_months and reporter["iso3"] in suppliers:
            raise NoRows("Comtrade returned no rows")
        fetched_reporters.add(reporter["m49"])

    # One reporter's outage must not erase the rest. Comtrade's slow spells pass,
    # so whoever failed gets one more go after everyone else.
    queue = [c for c in countries if c.get("reports")]
    failed: dict[str, dict[str, str]] = {}
    for attempt in range(2):
        again = []
        for reporter in queue:
            try:
                fetch_reporter(reporter)
                failed.pop(reporter["iso3"], None)
            except Exception as exc:
                failed[reporter["iso3"]] = {"id": reporter["iso3"], "error": str(exc)[:300]}
                if _transient(exc) or isinstance(exc, NoRows):
                    again.append(reporter)
        queue = again
        # Everyone failing is an outage, not a slow spell: don't go round again.
        if not queue or not fetched_reporters:
            break
    errors.extend(failed.values())

    # Pairs whose origin declares mostly other countries' goods.
    mirror_only = {(p["origin"], p["destination"]) for p in config.get("mirror_only_pairs", [])}
    pairs = []
    for origin in countries:
        for dest in countries:
            if origin is dest:
                continue
            key = (origin["m49"], dest["m49"])
            prior = old_pairs.get((origin["iso3"], dest["iso3"]))
            # Last run's side stays while it keeps up (keeps_side). Otherwise the
            # freshest wins: the origin's exports or the destination's imports,
            # whichever reaches a later month (then more months, then the
            # origin's own declaration). China's exports stop in 2024 while its
            # partners' imports from China run on.
            sides = [(exports, "origin_exports_fob"), (imports, "mirror_destination_imports_cif")]
            if (origin["iso3"], dest["iso3"]) in mirror_only:
                sides = sides[1:]
            candidates = [
                (mix, basis)
                for source, basis in sides
                if key in source and (mix := pair_mix(source[key], classes, names, window, density_for(origin["iso3"]),
                                                      int(config.get("top_chapters", TOP_CHAPTERS)),
                                                      bool(config.get("monthly_series", True)))) is not None
            ]
            mix, basis = max(
                candidates,
                key=lambda c: (c[0]["period_to"], c[0]["months_reported"], c[1] == "origin_exports_fob"),
                default=(None, None),
            )
            for kept, side in candidates:
                if prior and side == prior.get("basis") and keeps_side(kept, mix):
                    mix, basis = kept, side
                    break
            base = {"origin": origin["iso3"], "destination": dest["iso3"]}
            # The reporter behind last run's figure failed this time: keep that
            # figure unless what is left reaches further. Germany timing out
            # must not drop China->Germany, nor swap ten reported months for
            # one month of the partner's data annualized.
            if prior:
                supplier = origin if prior.get("basis") == "origin_exports_fob" else dest
                reach = lambda m: (m.get("period_to") or "", m.get("months_reported") or 0)
                if supplier["iso3"] in failed and (mix is None or reach(mix) <= reach(prior) or keeps_side(prior, mix)):
                    pairs.append({**prior, "status": "stale_fallback"})
                    continue
            if mix is not None:
                pairs.append({**base, "status": "fresh", "basis": basis, **mix})

    if not fetched_reporters:
        raise RuntimeError(f"no Comtrade reporter could be fetched; previous file kept: {errors}")
    split = china_split(config, monitor)
    shares = node_shares(config, monitor)
    regions = {c["iso3"]: c.get("region", "") for c in countries}
    for p in pairs:
        p["legs"] = pair_legs(p["origin"], p["destination"], shares, regions)
        tonnes = p.get("container_core_t_est_annualized")
        p["container_core_teu_est_annualized"] = round(tonnes / tonnes_per_teu) if tonnes is not None and tonnes_per_teu else None
    return {
        "schema_version": config.get("schema_version", SCHEMA_VERSION),
        "generated_at": (now or datetime.now(timezone.utc)).isoformat(),
        "status": "fetched" if not errors else "partial_with_fallback",
        "source": config.get("source", {}),
        "boundary_ko": config.get("boundary_ko"),
        "window_months": window,
        "value_density": {"by_reporter": densities, "pooled_usd_per_kg": pooled, "outliers_replaced": density_outliers, "errors": density_errors},
        "countries": [{"iso3": c["iso3"], "name_ko": c["name_ko"], "reports_to_comtrade": bool(c.get("reports")),
                       **({"lane_group": g} if (g := next((x["id"] for x in config.get("trade_lane_groups", []) if c["iso3"] in x.get("members", [])), None)) else {})}
                      for c in countries],
        "totals": trade_totals(pairs, lanes),
        "china_split": split,
        "node_splits": {iso3: {"shares": v["shares"], "basis": v["basis"]} for iso3, v in shares.items()},
        "tonnes_per_teu": tonnes_per_teu,
        "pairs": compact_chapters(pairs) if config.get("compact_chapters") else pairs,
        **({"chapter_names_ko": names} if config.get("compact_chapters") else {}),
        "corridors": (corridors := corridor_exposure(pairs, lanes)),
        "closures": corridor_closures(pairs, lanes, deployed_teu),
        **({"trade_lanes": tl} if (tl := trade_lanes(pairs, lanes, config.get("trade_lane_groups"))) else {}),
        **({"observed_check": check} if (check := observed_check(corridors, chokepoints_live, tonnes_per_teu, config.get("observed_check"))) else {}),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    # The same collector serves the global view with its own config and lanes.
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    parser.add_argument("--lanes", type=Path, default=LANES_PATH)
    parser.add_argument("--monitor", type=Path, default=MONITOR_PATH)
    args = parser.parse_args(argv)
    key = os.environ.get("COMTRADE_API_KEY") or os.environ.get("COMTRADE_SUBSCRIPTION_KEY")
    if not key:
        print("::notice::COMTRADE_API_KEY not configured; trade mix not refreshed (previous file kept)")
        return 0
    config = json.loads(args.config.read_text(encoding="utf-8"))
    try:
        previous = json.loads(args.output.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = None
    try:
        lanes = json.loads(args.lanes.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        lanes = None  # corridor exposure is optional; pairs still publish
    try:
        monitor = json.loads(args.monitor.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        monitor = None  # China split falls back to the configured default
    tonnes_per_teu = json.loads(CASCADE_CONFIG_PATH.read_text(encoding="utf-8")).get("cargo_tonnes_per_teu")
    try:
        snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        cascade = snapshot.get("container_cascade") or {}
        deployed_teu = next((d.get("deployed_teu") for d in cascade.get("donor_trades", []) if d.get("is_local")), None)
        chokepoints_live = snapshot.get("chokepoints_live")
    except (OSError, ValueError):
        deployed_teu = chokepoints_live = None
    try:
        payload = collect(config, previous, client=ComtradeClient(key), lanes=lanes, monitor=monitor,
                          tonnes_per_teu=tonnes_per_teu, deployed_teu=deployed_teu, chokepoints_live=chokepoints_live)
    except RuntimeError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {args.output} ({payload['status']}; {len(payload['pairs'])} pairs)")
    for error in payload["errors"]:
        print(f"::warning::{error['id']}: {error['error']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
