"""Korea's bulk imports and exports by month, partner and 10-digit item, from Korea Customs.

UN Comtrade stops months short for Korea and knows only six digits. The customs service's own
open API (data.go.kr, 품목별 국가별 수출입실적) is current to last month and splits bituminous coal by
the Korean 10-digit code. The key is read from ``KOREA_CUSTOMS_SERVICE_KEY`` and never printed.

Only the partners the annual map has for Korea are asked for: one call a partner, item and year.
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
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
from xml.etree import ElementTree as ET

from shipping_capacity import bulk_trade_mix as bulk

URL = "https://apis.data.go.kr/1220000/nitemtrade/getNitemtradeList"
KEY_ENV = "KOREA_CUSTOMS_SERVICE_KEY"
RAW_PATH = bulk.ROOT / "generated" / "korea_customs_monthly.csv.gz"
META_PATH = bulk.ROOT / "generated" / "korea_customs_monthly_meta.json"
FIELDS = ["period", "hsk", "partner_iso3", "flow", "net_wgt_kg", "value_usd"]
WINDOW = 27
WORKERS = 3
GIVE_UP = 12  # this many failures in a row with no success: the key or the service, not one item
ISO2 = dict(x.split(":") for x in (
    "AGO:AO ARE:AE ARG:AR AUS:AU BEL:BE BGD:BD BHR:BH BRA:BR BRN:BN CAN:CA CHL:CL CHN:CN CIV:CI CMR:CM COG:CG COL:CO DEU:DE DNK:DK DZA:DZ ECU:EC EGY:EG "
    "ESP:ES FIN:FI FRA:FR GAB:GA GBR:GB GHA:GH GIN:GN GNQ:GQ GRC:GR GUY:GY HKG:HK HRV:HR IDN:ID IND:IN IRN:IR IRQ:IQ ISR:IL ITA:IT JAM:JM JOR:JO JPN:JP KAZ:KZ "
    "KEN:KE KWT:KW LBR:LR LBY:LY LKA:LK LTU:LT MAR:MA MEX:MX MLT:MT MMR:MM MNG:MN MOZ:MZ MRT:MR MYS:MY NGA:NG NLD:NL NOR:NO NZL:NZ OMN:OM PAK:PK PAN:PA "
    "PER:PE PHL:PH PNG:PG POL:PL PRT:PT QAT:QA ROU:RO RUS:RU SAU:SA SEN:SN SGP:SG SLE:SL SWE:SE THA:TH TTO:TT TUN:TN TUR:TR TWN:TW TZA:TZ UKR:UA URY:UY USA:US "
    "VEN:VE VNM:VN YEM:YE ZAF:ZA").split())


class CustomsError(RuntimeError):
    pass


def parse(document: bytes) -> list[dict[str, Any]]:
    """The rows of one answer; the service's own error text (never the query) when it refuses."""
    if b"<!DOCTYPE" in document.upper() or b"<!ENTITY" in document.upper():
        raise CustomsError("XML entities")
    try:
        root = ET.fromstring(document)
    except ET.ParseError:
        raise CustomsError("answer is not XML") from None
    code = root.findtext("./header/resultCode")
    if code != "00":
        reason = root.findtext(".//returnAuthMsg") or root.findtext(".//resultMsg") or root.findtext(".//errMsg") or "no reason given"
        raise CustomsError(f"refused: {code or root.findtext('.//returnReasonCode')} {reason}"[:120])
    out = []
    for item in root.findall("./body/items/item"):
        get = lambda k: (item.findtext(k) or "").strip()
        period = get("year").replace(".", "")
        if len(period) != 6 or not period.isdigit() or not get("hsCd").isdigit():  # the total line
            continue
        number = lambda k: float(get(k).replace(",", "") or 0)
        for flow, prefix in (("X", "exp"), ("M", "imp")):
            kg, usd = number(prefix + "Wgt"), number(prefix + "Dlr")
            if kg > 0 or usd > 0:
                out.append({"period": period, "hsk": get("hsCd"), "name": get("statKor"), "flow": flow, "net_wgt_kg": round(kg), "value_usd": round(usd)})
    return out


def call(key: str, iso2: str, hs: str, start: str, end: str, timeout: int = 60) -> bytes:
    query = urllib.parse.urlencode({"serviceKey": urllib.parse.unquote(key), "strtYymm": start, "endYymm": end, "cntyCd": iso2, "hsSgn": hs})
    request = urllib.request.Request(URL + "?" + query, headers={"Accept": "application/xml", "User-Agent": "global-trade-dashboard/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        raise CustomsError(f"HTTP {exc.code}") from None  # the error itself carries the URL, key included
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise CustomsError(f"network: {type(exc).__name__}") from None


def jobs_for(config: dict[str, Any], annual: dict[str, Any], periods: list[str]) -> list[tuple[str, str, str, str]]:
    """(partner, HS code, first month, last month): at most twelve months a call."""
    hs_of = {s["id"]: s["hs"] for s in bulk.segments(config)}
    asked = {(p["origin"] if p["destination"] == "KOR" else p["destination"], hs) for p in annual["pairs"]
             if "KOR" in (p["origin"], p["destination"]) and p.get("mix") for hs in hs_of[p["segment"]]}
    spans = [(periods[i], periods[min(i + 11, len(periods) - 1)]) for i in range(0, len(periods), 12)]
    return [(c, hs, a, b) for c, hs in sorted(asked) if c in ISO2 for a, b in spans]


def fetch(jobs: list[tuple[str, str, str, str]], ask: Callable[[str, str, str, str], bytes], sleep: Callable[[float], None] = time.sleep) -> tuple[list[dict[str, Any]], dict[str, str], list[str]]:
    state = {"ok": 0, "failed": 0}

    def one(job: tuple[str, str, str, str]) -> tuple[list[dict[str, Any]] | None, str]:
        country, hs, start, end = job
        error = "stopped"
        for attempt in range(3):
            if not state["ok"] and state["failed"] >= GIVE_UP:
                break
            sleep(0.3)
            try:
                rows = parse(ask(ISO2[country], hs, start, end))
                state["ok"] += 1
                return [{**r, "partner_iso3": country} for r in rows], ""
            except CustomsError as exc:
                error = str(exc)
                state["failed"] += 1
                sleep(3 * (attempt + 1))
        return None, error

    rows, names, errors = [], {}, []
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        for job, (got, error) in zip(jobs, pool.map(one, jobs)):
            if got is None:
                errors.append(f"{job[0]} {job[1]} {job[2]}: {error}")
            for r in got or []:
                names[r["hsk"]] = r.pop("name") or names.get(r["hsk"], "")
                rows.append(r)
    return rows, names, errors


def main() -> int:
    from shipping_capacity.bulk_monthly import window

    key = os.environ.get(KEY_ENV)
    if not key:
        print(f"{KEY_ENV} is not set", file=sys.stderr)
        return 1
    now = datetime.now(timezone.utc)
    config, annual = json.loads(bulk.CONFIG_PATH.read_text(encoding="utf-8")), bulk._load(bulk.OUTPUT_PATH)
    periods = window(now.date(), WINDOW)
    jobs = jobs_for(config, annual, periods)
    rows, names, errors = fetch(jobs, lambda c, hs, a, b: call(key, c, hs, a, b))
    print(f"{len(rows)} rows from {len(jobs)} calls; {len(errors)} failed", file=sys.stderr)
    for e in errors[:5]:
        print("  " + e, file=sys.stderr)
    if not rows or len(errors) > len(jobs) * 0.1:  # a thin answer must not replace a full one
        return 1
    with gzip.open(RAW_PATH, "wt", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    META_PATH.write_text(json.dumps({"fetched_at": now.isoformat(timespec="seconds"), "periods": periods, "last": max(r["period"] for r in rows),
                                     "asked": sorted({f"{c}|{hs}" for c, hs, *_ in jobs}), "failed": errors, "names": dict(sorted(names.items()))},
                                    ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
