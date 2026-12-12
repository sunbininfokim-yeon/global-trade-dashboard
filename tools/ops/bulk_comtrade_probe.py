#!/usr/bin/env python3
"""One-off probe: bulk-cargo bilateral tonnage from UN Comtrade (2026-12 feasibility).

Pulls only what the bulk-flow design needs, in about 20 calls:
  1. annual bilateral X/M for 8 bulk HS codes, ~50 reporters (2025, then 2024)
  2. monthly data availability (getDA) for the same reporters, last 12 months
  3. mode-of-transport split for crude/iron ore/coal (is "sea" separable?)

Writes a gzipped CSV of rows plus a JSON summary into
`New for anti/scripts/shipping_capacity/generated/bulk_probe/`.
Needs COMTRADE_API_KEY. Not part of any pipeline.
"""
from __future__ import annotations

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
from datetime import date, datetime, timezone
from pathlib import Path

BASE = "https://comtradeapi.un.org/data/v1"
OUT = Path(__file__).resolve().parents[2] / "New for anti/scripts/shipping_capacity/generated/bulk_probe"

HS = {
    "2601": "iron_ore", "2701": "coal", "1001": "wheat", "1005": "maize",
    "1201": "soybeans", "2709": "crude_oil", "271111": "lng", "2606": "bauxite",
}
# ISO3 -> Comtrade reporter code (India 699, France 251 per Comtrade).
REPORTERS = {
    "AUS": "36", "BRA": "76", "CHN": "156", "IND": "699", "JPN": "392", "KOR": "410",
    "IDN": "360", "MYS": "458", "VNM": "704", "THA": "764", "PHL": "608", "SGP": "702",
    "RUS": "643", "UKR": "804", "KAZ": "398", "GIN": "324", "ZAF": "710", "CAN": "124",
    "USA": "842", "ARG": "32", "SAU": "682", "IRQ": "368", "ARE": "784", "KWT": "414",
    "QAT": "634", "IRN": "364", "OMN": "512", "NGA": "566", "AGO": "24", "NOR": "579",
    "NLD": "528", "DEU": "276", "FRA": "251", "ITA": "380", "ESP": "724", "GBR": "826",
    "TUR": "792", "EGY": "818", "MEX": "484", "CHL": "152", "PER": "604", "COL": "170",
    "MNG": "496", "PAK": "586", "BGD": "50", "POL": "616", "BEL": "56", "PAN": "591",
}
CODE_TO_ISO = {v: k for k, v in REPORTERS.items()}


class Client:
    def __init__(self, key: str):
        self.key = key
        self.calls = 0
        self.log: list[dict] = []

    def get(self, path: str, params: dict[str, str]) -> dict:
        url = f"{BASE}/{path}?{urllib.parse.urlencode(params)}"
        for attempt in range(5):
            time.sleep(2.5)
            self.calls += 1
            req = urllib.request.Request(url, headers={
                "Ocp-Apim-Subscription-Key": self.key,
                "User-Agent": "global-trade-dashboard/1.0", "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=180) as r:
                    body = json.load(r)
                self.log.append({"path": path, "params": {k: v for k, v in params.items() if k != "reporterCode"},
                                 "rows": len(body.get("data") or []), "truncated": bool(body.get("mayBeTruncated")),
                                 "error": body.get("error")})
                return body
            except urllib.error.HTTPError as e:
                if e.code in (429, 500, 502, 503, 504) and attempt < 4:
                    time.sleep(15 * (attempt + 1))
                    continue
                self.log.append({"path": path, "params": {k: v for k, v in params.items() if k != "reporterCode"},
                                 "http_error": e.code})
                return {"data": [], "error": f"HTTP {e.code}"}
            except Exception as e:  # noqa: BLE001
                if attempt < 4:
                    time.sleep(10)
                    continue
                self.log.append({"path": path, "error": repr(e)[:200]})
                return {"data": [], "error": repr(e)[:200]}
        return {"data": []}


def num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def main() -> int:
    key = os.environ.get("COMTRADE_API_KEY")
    if not key:
        print("COMTRADE_API_KEY missing", file=sys.stderr)
        return 1
    c = Client(key)
    OUT.mkdir(parents=True, exist_ok=True)
    reporters = ",".join(REPORTERS.values())
    rows: list[list] = []
    annual: dict = {}

    # 1. Annual bilateral, 2025 then 2024 (whichever a reporter has).
    for year in ("2025", "2024"):
        for hs in HS:
            body = c.get("get/C/A/HS", {
                "reporterCode": reporters, "period": year, "cmdCode": hs, "flowCode": "X,M",
                "partner2Code": "0", "customsCode": "C00", "motCode": "0", "includeDesc": "false"})
            got = defaultdict(int)
            for r in body.get("data") or []:
                if str(r.get("partnerCode")) == "0":
                    continue
                rep = str(r.get("reporterCode"))
                got[CODE_TO_ISO.get(rep, rep)] += 1
                rows.append([year, hs, CODE_TO_ISO.get(rep, rep), str(r.get("partnerCode")), r.get("flowCode"),
                             num(r.get("netWgt")), num(r.get("primaryValue")),
                             int(bool(r.get("isNetWgtEstimated"))), str(r.get("motCode", "0"))])
            annual[f"{year}:{hs}"] = {"rows": sum(got.values()), "reporters_with_rows": sorted(got),
                                      "truncated": bool(body.get("mayBeTruncated")), "error": body.get("error")}

    # 2. Monthly availability for the last 12 months.
    today = date.today()
    periods = []
    y, m = today.year, today.month
    for _ in range(14):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        periods.append(f"{y}{m:02d}")
    avail = c.get("getDA/C/M/HS", {"reporterCode": reporters, "period": ",".join(periods)})
    monthly: dict[str, list[str]] = defaultdict(list)
    for d in avail.get("data") or []:
        rep = str(d.get("reporterCode"))
        monthly[CODE_TO_ISO.get(rep, rep)].append(str(d.get("period")))
    monthly_latest = {k: max(v) for k, v in monthly.items()}

    # 3. Mode of transport: can sea be separated from pipeline/rail/road?
    mot: dict = {}
    for hs in ("2709", "2601", "2701"):
        body = c.get("get/C/A/HS", {
            "reporterCode": reporters, "period": "2025", "cmdCode": hs, "flowCode": "X,M",
            "partner2Code": "0", "customsCode": "C00", "includeDesc": "false"})  # motCode omitted = all modes
        agg = defaultdict(lambda: defaultdict(float))
        for r in body.get("data") or []:
            if str(r.get("partnerCode")) == "0":
                continue
            rep = CODE_TO_ISO.get(str(r.get("reporterCode")), str(r.get("reporterCode")))
            agg[rep][str(r.get("motCode"))] += num(r.get("netWgt")) or 0
        mot[hs] = {rep: {k: round(v / 1e6, 3) for k, v in modes.items()} for rep, modes in agg.items()}

    with gzip.open(OUT / "bulk_bilateral_annual.csv.gz", "wt", newline="") as f:
        w = csv.writer(f)
        w.writerow(["year", "hs", "reporter", "partner_code", "flow", "net_wgt_kg", "value_usd", "wgt_estimated", "mot"])
        w.writerows(rows)
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "calls": c.calls, "hs": HS, "reporters": REPORTERS,
        "annual": annual, "monthly_periods_queried": periods,
        "monthly_available": {k: sorted(v) for k, v in sorted(monthly.items())},
        "monthly_latest": dict(sorted(monthly_latest.items())),
        "monthly_missing": sorted(set(REPORTERS) - set(monthly)),
        "mot_kt_2025": mot, "call_log": c.log,
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1))
    print(json.dumps({k: summary[k] for k in ("calls", "monthly_latest", "monthly_missing")}, ensure_ascii=False))
    for k, v in annual.items():
        print(k, v["rows"], "truncated" if v["truncated"] else "", v["error"] or "", len(v["reporters_with_rows"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
