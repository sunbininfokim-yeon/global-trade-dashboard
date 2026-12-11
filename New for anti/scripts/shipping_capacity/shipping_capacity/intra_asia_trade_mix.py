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
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "intra_asia_trade_mix.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "intra_asia_trade_mix_v1.json"
LANES_PATH = ROOT.parents[1] / "public" / "data" / "intra_asia_lanes_v1.json"
TOP_CORRIDOR_CHAPTERS = 5
TOP_CORRIDOR_PAIRS = 5
SCHEMA_VERSION = "intra_asia_trade_mix_v1"
API_URL = "https://comtradeapi.un.org/data/v1/get/C/M/HS"
TOP_CHAPTERS = 8
CALL_SPACING_SECONDS = 1.5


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
    def __init__(self, api_key: str, timeout_seconds: int = 120) -> None:
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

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
        request = urllib.request.Request(
            API_URL + "?" + urllib.parse.urlencode(params),
            headers={"Ocp-Apim-Subscription-Key": self.api_key, "User-Agent": "global-trade-dashboard/1.0", "Accept": "application/json"},
        )
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            body = json.load(response)
        if not isinstance(body, dict) or body.get("error") or not isinstance(body.get("data"), list):
            raise RuntimeError(f"Comtrade error: {str(body.get('error') if isinstance(body, dict) else body)[:200]}")
        if body.get("mayBeTruncated"):
            raise RuntimeError("Comtrade response may be truncated")
        return body["data"]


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
        cell[chapter] = {"usd": usd, "kg": _value(row, "netWgt")}
    return out


def pair_mix(
    months: dict[str, dict[str, dict[str, float]]],
    classes: dict[str, str],
    names: dict[str, str],
    window: int,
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
        "class_share": {key: round(value / total, 4) for key, value in by_class.items()},
        # Every reported month in the lookback (not just the window), $M.
        "monthly_container_core_usd_m": [
            [period, round(sum(c["usd"] for ch, c in months[period].items() if classes.get(ch) == "container_core") / 1e6, 1)]
            for period in every
        ],
        "top_container_chapters": [
            {
                "hs2": chapter,
                "name_ko": names.get(chapter, f"HS {chapter}"),
                "usd": round(agg["usd"]),
                "share_of_container_core": round(agg["usd"] / core, 4) if core else None,
                # Weight only when every month in the window reported it.
                "kg": round(agg["kg"]) if agg["kg_months"] == len(reported) else None,
            }
            for chapter, agg in ranked[:TOP_CHAPTERS]
        ],
    }


def corridor_exposure(pairs: list[dict[str, Any]], lanes: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Container trade over each corridor: sum of the pairs whose lane crosses it.

    Chapter totals add each pair's top chapters only, so a corridor's chapter
    shares are of what those top lists cover (the bulk of container value).
    """

    if not lanes:
        return []
    crossed: dict[frozenset[str], list[str]] = {
        frozenset((lane["a"], lane["b"])): lane["corridors"] for lane in lanes.get("lanes", [])
    }
    value = lambda p: p.get("container_core_usd_annualized", p["container_core_usd"])
    total = sum(value(p) for p in pairs)
    out = []
    for corridor in lanes.get("corridors", []):
        members = [p for p in pairs if corridor["id"] in crossed.get(frozenset((p["origin"], p["destination"])), [])]
        usd = sum(value(p) for p in members)
        chapters: dict[str, dict[str, Any]] = {}
        for p in members:
            for c in p.get("top_container_chapters", []):
                agg = chapters.setdefault(c["hs2"], {"hs2": c["hs2"], "name_ko": c["name_ko"], "usd": 0})
                agg["usd"] += c["usd"] * value(p) / p["container_core_usd"] if p["container_core_usd"] else 0
        for agg in chapters.values():
            agg["usd"] = round(agg["usd"])
        listed = sum(c["usd"] for c in chapters.values())
        out.append({
            "id": corridor["id"],
            "name_ko": corridor["name_ko"],
            "strait_monitor_id": corridor.get("strait_monitor_id"),
            "pairs": len(members),
            "container_core_usd": usd,
            "share_of_intra_asia": round(usd / total, 4) if total else None,
            "top_chapters": [
                {**c, "share": round(c["usd"] / listed, 4)}
                for c in sorted(chapters.values(), key=lambda c: c["usd"], reverse=True)[:TOP_CORRIDOR_CHAPTERS]
            ] if listed else [],
            "top_pairs": [
                {"origin": p["origin"], "destination": p["destination"], "container_core_usd": value(p)}
                for p in sorted(members, key=value, reverse=True)[:TOP_CORRIDOR_PAIRS]
            ],
        })
    return out


def collect(
    config: dict[str, Any],
    previous: dict[str, Any] | None,
    *,
    client: Any,
    lanes: dict[str, Any] | None = None,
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

    exports: dict[tuple[str, str], dict[str, dict]] = {}   # (origin, dest) -> {period: chapters}
    imports: dict[tuple[str, str], dict[str, dict]] = {}   # (origin, dest) as seen by dest
    errors: list[dict[str, str]] = []
    fetched_reporters: set[str] = set()
    first = True
    for reporter in (c for c in countries if c.get("reports")):
        partners = [c["m49"] for c in countries if c["m49"] != reporter["m49"]]
        try:
            for flow in ("X", "M"):
                for chunk in chunks:
                    if not first:
                        sleep(CALL_SPACING_SECONDS)
                    first = False
                    rows = client.fetch(reporter=reporter["m49"], partners=partners, flow=flow, periods=chunk)
                    for (partner, period), chapters in tidy(rows, reporter=reporter["m49"], flow=flow).items():
                        if partner not in by_m49:
                            continue
                        key = (reporter["m49"], partner) if flow == "X" else (partner, reporter["m49"])
                        (exports if flow == "X" else imports).setdefault(key, {})[period] = chapters
            fetched_reporters.add(reporter["m49"])
        except Exception as exc:  # one reporter's outage must not erase the rest
            errors.append({"id": reporter["iso3"], "error": str(exc)[:300]})

    old_pairs = {(p.get("origin"), p.get("destination")): p for p in (previous or {}).get("pairs", []) if isinstance(p, dict)}
    pairs = []
    for origin in countries:
        for dest in countries:
            if origin is dest:
                continue
            key = (origin["m49"], dest["m49"])
            # Freshest source wins: the origin's exports or the destination's
            # imports, whichever reaches a later month (then more months, then
            # the origin's own declaration). China's exports stop in 2024 while
            # its partners' imports from China run on.
            candidates = [
                (mix, basis)
                for source, basis in ((exports, "origin_exports_fob"), (imports, "mirror_destination_imports_cif"))
                if key in source and (mix := pair_mix(source[key], classes, names, window)) is not None
            ]
            mix, basis = max(
                candidates,
                key=lambda c: (c[0]["period_to"], c[0]["months_reported"], c[1] == "origin_exports_fob"),
                default=(None, None),
            )
            base = {"origin": origin["iso3"], "destination": dest["iso3"]}
            if mix is not None:
                pairs.append({**base, "status": "fresh", "basis": basis, **mix})
                continue
            # Nothing new for this pair: keep last good only if the reporter that
            # would have supplied it failed this run (not when it simply has no trade).
            source_failed = origin["m49"] not in fetched_reporters and dest["m49"] not in fetched_reporters
            prior = old_pairs.get((origin["iso3"], dest["iso3"]))
            if prior and source_failed:
                pairs.append({**prior, "status": "stale_fallback"})

    if not fetched_reporters:
        raise RuntimeError(f"no Comtrade reporter could be fetched; previous file kept: {errors}")
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": (now or datetime.now(timezone.utc)).isoformat(),
        "status": "fetched" if not errors else "partial_with_fallback",
        "source": config.get("source", {}),
        "boundary_ko": config.get("boundary_ko"),
        "window_months": window,
        "countries": [{"iso3": c["iso3"], "name_ko": c["name_ko"], "reports_to_comtrade": bool(c.get("reports"))} for c in countries],
        "pairs": pairs,
        "corridors": corridor_exposure(pairs, lanes),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    key = os.environ.get("COMTRADE_API_KEY") or os.environ.get("COMTRADE_SUBSCRIPTION_KEY")
    if not key:
        print("::notice::COMTRADE_API_KEY not configured; trade mix not refreshed (previous file kept)")
        return 0
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    try:
        previous = json.loads(args.output.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        previous = None
    try:
        lanes = json.loads(LANES_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        lanes = None  # corridor exposure is optional; pairs still publish
    try:
        payload = collect(config, previous, client=ComtradeClient(key), lanes=lanes)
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
