"""Iranian and Venezuelan crude: what official statistics say (해운 › 그림자 선대).

KSE and CREA cover Russia only. Two regular public sources exist for the others, and
neither measures the shadow fleet, so no shadow share is derived here:

* US EIA, crude oil imports by country of origin (monthly, thousand barrels a day):
  Venezuelan crude landed in the United States. US government data, public domain.
  Needs EIA_API_KEY. EIA's edge refuses custom User-Agents, so urllib's default is
  used, as in scripts/crude_stocks.
* UN Comtrade annual HS 2709 imports as filed by the buyers. No request is made
  here: ``bulk_trade_mix`` already stores those rows each month.

A source that fails keeps its previous part.

    EIA_API_KEY=... python -m shipping_capacity.shadow_origins
    python -m shipping_capacity.shadow_origins --offline   # Comtrade part only
"""

from __future__ import annotations

import argparse
import csv
import gzip
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlencode

from shipping_capacity import bulk_trade_mix as bulk

OUTPUT_PATH = bulk.DATA / "shadow_origin_flows_v1.json"
RAW_META_PATH = bulk.ROOT / "generated" / "bulk_trade_raw_meta.json"
SCHEMA_VERSION = "shadow_origin_flows_v1"
EIA_API = "https://api.eia.gov/v2/petroleum/move/impcus/data/"
EIA_FACETS = {"duoarea": "NUS-NVE", "product": "EPC0", "process": "IM0"}  # US <- Venezuela, crude oil, imports
EIA_MONTHS = 36
ORIGINS = {"IRN": "364", "VEN": "862"}
CRUDE_HS = "2709"
CHINA = "156"
MIN_TONNES = 1000  # samples and misfiled grams are not trade


def eia_url(key: str) -> str:
    query = {"api_key": key, "frequency": "monthly", "data[0]": "value",
             **{f"facets[{k}][]": v for k, v in EIA_FACETS.items()},
             "sort[0][column]": "period", "sort[0][direction]": "desc", "length": EIA_MONTHS * 2}
    return f"{EIA_API}?{urlencode(query)}"


def parse_eia(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Oldest-first [{month, kbd}]. The route answers both MBBL and MBBL/D; only the daily rate is kept."""
    out: dict[str, float] = {}
    for row in payload["response"]["data"]:
        if any(row.get(k) != v for k, v in EIA_FACETS.items()):
            raise ValueError("EIA row outside the requested series")
        if row.get("units") != "MBBL/D" or row.get("value") in (None, ""):
            continue
        month = row["period"]
        if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", month) or month in out:
            raise ValueError("EIA period changed or repeated")
        value = float(row["value"])
        if not 0 <= value < 5000:
            raise ValueError("EIA value out of range")
        out[month] = value
    if len(out) < 2:
        raise ValueError("too few EIA months")
    return [{"month": m, "kbd": out[m]} for m in sorted(out)][-EIA_MONTHS:]


def get_json(url: str, *, opener: Callable = urllib.request.urlopen, sleep: Callable = time.sleep) -> dict[str, Any]:
    for attempt in range(2):
        try:
            with opener(url, timeout=60) as res:
                return json.load(res)
        except urllib.error.HTTPError as exc:
            if exc.code not in (429, 503) or attempt:
                raise
            sleep(60)
    raise AssertionError("unreachable")


def comtrade_imports(rows: list[dict[str, str]], names: dict[str, str]) -> dict[str, Any]:
    """Crude the buyers say came from Iran or Venezuela, by year. ``china_filed`` tells "China filed
    and named none" apart from "China has not filed yet"."""
    crude = [r for r in rows if r["hs"] == CRUDE_HS and r["flow"] == "M"]
    filed: dict[str, set[str]] = {}
    for r in crude:
        filed.setdefault(r["year"], set()).add(r["reporter"])
    countries = {}
    for iso, code in ORIGINS.items():
        years = {}
        for year in sorted(filed):
            buyers = [{"m49": r["reporter"], "name_ko": names.get(r["reporter"], r["reporter"]),
                       "tonnes": round(float(r["net_wgt_kg"] or 0) / 1000)}
                      for r in crude if r["year"] == year and r["partner"] == code]
            buyers = sorted((b for b in buyers if b["tonnes"] >= MIN_TONNES), key=lambda b: -b["tonnes"])
            years[year] = {"buyers": buyers, "reporters_filed": len(filed[year]), "china_filed": CHINA in filed[year]}
        countries[iso] = years
    return countries


def read_raw(path: Path) -> list[dict[str, str]]:
    with gzip.open(path, "rt", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def build(eia: dict[str, Any], comtrade: dict[str, Any], now: datetime) -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now.isoformat(timespec="seconds"),
        "eia": {"name": "미국 EIA — 원산지별 원유 수입 (월별)", "origin": "VEN", "unit": "thousand barrels per day",
                "url": "https://www.eia.gov/dnav/pet/pet_move_impcus_a2_nus_epc0_im0_mbbl_m.htm",
                "license_ko": "미국 정부 공개 자료(출처 표시).", **eia},
        "comtrade": {"name": "UN Comtrade — 수입국이 신고한 원유(HS 2709)", "url": "https://comtradeplus.un.org/", **comtrade},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--offline", action="store_true", help="no request: rebuild the Comtrade part only")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    now = datetime.now(timezone.utc)
    old = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else {}
    keep = ("months", "fetched_at", "status")
    eia = {k: v for k, v in (old.get("eia") or {}).items() if k in keep} or {"months": [], "fetched_at": None, "status": "not_collected"}
    key = os.environ.get("EIA_API_KEY")
    if not args.offline:
        try:
            if not key:
                raise ValueError("EIA_API_KEY is not set")
            eia = {"months": parse_eia(get_json(eia_url(key))), "fetched_at": now.isoformat(timespec="seconds"), "status": "ok"}
        except urllib.error.HTTPError as exc:
            eia["status"] = "error"
            print(f"::warning::EIA answered HTTP {exc.code}; kept the previous months", file=sys.stderr)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            # Type name only: some messages could carry the request URL and its key.
            eia["status"] = "error"
            print(f"::warning::EIA part failed ({type(exc).__name__}); kept the previous months", file=sys.stderr)
    config = json.loads(bulk.CONFIG_PATH.read_text(encoding="utf-8"))
    iso = bulk.code_to_iso(config)
    ko = {c["iso3"]: c["name_ko"] for c in config["countries"]}
    names = {code: ko.get(i, i) for code, i in iso.items()}
    comtrade = {"fetched_at": json.loads(RAW_META_PATH.read_text(encoding="utf-8")).get("fetched_at"),
                "countries": comtrade_imports(read_raw(bulk.RAW_PATH), names)}
    args.output.write_text(json.dumps(build(eia, comtrade, now), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"eia {eia['status']} {len(eia['months'])} months; comtrade years "
          + ", ".join(f"{i} {y}: {len(d['buyers'])} buyers" for i, ys in comtrade["countries"].items() for y, d in ys.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
