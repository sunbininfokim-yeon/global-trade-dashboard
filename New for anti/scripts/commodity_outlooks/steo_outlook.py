#!/usr/bin/env python3
"""EIA STEO headline forecasts for 정책 › 원자재 보고서 -> public/data/commodity_outlooks_auto_v1.json.

Keyless: the STEO workbook (STEO_m.xlsx, read with oil_balance/steo.py) gives the monthly
volumes, the report PDF gives the annual average prices, the STEO page gives the release
dates. EIA averages prices over daily quotes, so twelve monthly prices miss its published
annual figure (Brent 2026: 96.17 against 96.44). Runs with the 4-hourly commodity report
refresh and does nothing until the next release date EIA announced.

    python3 steo_outlook.py            # refresh when a release is due
    python3 steo_outlook.py --force    # re-read the current issue

Anything unexpected (a missing series or month, an implausible value, a workbook and a page
from different issues) exits 1 and leaves the previous file alone.
"""

from __future__ import annotations

import argparse
import calendar
import html
import io
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "oil_balance"))

from oil_balance import steo  # noqa: E402

DATA = ROOT.parent.parent / "public" / "data"
OUT = DATA / "commodity_outlooks_auto_v1.json"
FEED = DATA / "commodity_reports_v1.json"
PAGE = "https://www.eia.gov/outlooks/steo/"
REPORT = "https://www.eia.gov/outlooks/steo/pdf/steo_full.pdf"
# Rows of Table 2 in the PDF: twelve quarters, then the past, current and next year.
PRICE_ROWS = {"brent": r"Brent Spot Average", "henry_hub": r"Henry Hub Spot \(dollars per million Btu\)",
              # The first rows of these names are the refiner wholesale prices; retail comes later.
              "gasoline": r"(?m:^\s*Gasoline)", "diesel": r"(?m:^\s*Diesel Fuel)"}
CODES = {"brepuus": "brent", "patc_world": "demand", "nghhuus": "henry_hub", "ngexpus_lng": "lng",
         "coprpus": "us_crude", "clprpus_ton": "us_coal",
         "mgwhuus_$": "gasoline", "dswhuus_$": "diesel", "wwtcbus": "wood"}
# field, commodity, label, unit, how months make a year, decimals, plausible range of a year, note
ROWS = [
    ("brent", "oil", "브렌트유 가격", "달러/배럴", "price", 2, (15, 300), None),
    ("demand", "oil", "세계 석유 수요 증감", "백만 배럴/일", "change", 1, (-15, 15), None),
    ("us_crude", "oil", "미국 원유 생산", "백만 배럴/일", "daily", 1, (5, 25), None),
    ("henry_hub", "gas", "헨리허브 가스 가격", "달러/MMBtu", "price", 2, (0.5, 30), None),
    ("lng", "gas", "미국 LNG 수출", "십억 입방피트/일", "daily", 1, (3, 60), None),
    ("us_coal", "thermal_coal", "미국 석탄 생산", "백만 숏톤", "sum", 1, (100, 1200), "원료탄을 포함한 전체 석탄."),
    ("gasoline", "light_oils", "미국 휘발유 도매가격", "달러/갤런", "price", 2, (0.5, 10), "정유사 판매가격."),
    ("diesel", "light_oils", "미국 경유 도매가격", "달러/갤런", "price", 2, (0.5, 10), "정유사 판매가격."),
    ("wood", "biomass", "미국 목질 바이오매스 소비", "천조 Btu", "sum", 2, (0.5, 5), "발전·산업·가정용 합계."),
]


def fetch(url: str) -> bytes:
    """curl under its own name: EIA answers 403 to a bare 'Mozilla/5.0' from some networks (2026-12-26)."""
    proc = subprocess.run(["curl", "-sSL", "--fail", "-m", "120", url], check=False, capture_output=True)
    if proc.returncode != 0 or len(proc.stdout) < 10000:
        raise RuntimeError(f"{url}: curl rc={proc.returncode}, {len(proc.stdout)} bytes")
    return proc.stdout


def annual(series: dict[str, float], year: int, how: str) -> float:
    """One year out of twelve months; volumes per day are weighted by the days in each month."""
    if how == "change":
        return annual(series, year, "daily") - annual(series, year - 1, "daily")
    months = [f"{year}-{m:02d}" for m in range(1, 13)]
    missing = [m for m in months if m not in series]
    if missing:
        raise ValueError(f"missing months {missing}")
    values = [series[m] for m in months]
    if how == "sum":
        return sum(values)
    if how == "mean":
        return sum(values) / 12
    days = [calendar.monthrange(year, m)[1] for m in range(1, 13)]
    return sum(v * d for v, d in zip(values, days)) / sum(days)


def edition(workbook: bytes) -> tuple[int, int]:
    """(year, month) from 'Short-Term Energy Outlook  - December 2026' above table 1."""
    for row in steo._rows(workbook, False, "1tab")[:4]:
        for cell in row:
            m = re.search(r"Short-Term Energy Outlook\s*-\s*([A-Z][a-z]+) (20\d\d)", cell) if isinstance(cell, str) else None
            if m:
                return int(m.group(2)), steo.MON[m.group(1).lower()[:3]]
    raise ValueError("no issue month in the workbook")


def report_text(pdf: bytes) -> str:
    from pypdf import PdfReader
    pages = (page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf)).pages)
    return "\n".join(t for t in pages if "Brent Spot Average" in t)


def printed_prices(text: str) -> dict[str, tuple[float, float]]:
    """{field: (current year, next year)} as EIA printed them in Table 2."""
    out = {}
    for field, label in PRICE_ROWS.items():
        m = re.search(label + r"[ .]*((?:\s*\d+\.\d\d){15})(?!\s*\d+\.\d\d)", text)
        if not m:
            raise ValueError(f"{field}: no row of 15 figures in Table 2")
        numbers = [float(n) for n in m.group(1).split()]
        out[field] = (numbers[-2], numbers[-1])
    return out


def release_dates(page: str) -> tuple[str | None, str | None]:
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))

    def find(label: str) -> str | None:
        m = re.search(label + r"\s*:\s*([A-Z][a-z]+ \d{1,2}, 20\d\d)", text)
        return datetime.strptime(m.group(1), "%B %d, %Y").date().isoformat() if m else None

    return find(r"(?<!Next )Release Date"), find("Next Release Date")


def feed_release(issue: str) -> str | None:
    """The release date EIA's own what's-new feed gave, when the page cannot be read."""
    try:
        items = json.loads(FEED.read_text(encoding="utf-8"))["items"]
    except (OSError, ValueError, KeyError):
        return None
    dates = [str(i.get("published_at"))[:10] for i in items
             if i.get("source_id") == "us_eia_whats_new" and i["title"]["original"] == "Short-Term Energy Outlook"]
    return next((d for d in sorted(dates, reverse=True) if d.startswith(issue)), None)


def build(workbook: bytes, prices: dict[str, tuple[float, float]], published: str | None, next_release: str | None, now: datetime) -> dict:
    year, month = edition(workbook)
    issue = f"{year}-{month:02d}"
    if published and not published.startswith(issue):
        raise ValueError(f"workbook is the {issue} issue, page says released {published}")
    series = steo.parse(workbook, codes=CODES)
    label = f"{year}년 {month}월호"
    forecasts = []
    for field, commodity, name, unit, how, digits, (low, high), note in ROWS:
        values = []
        for i, y in enumerate((year, year + 1)):
            if how == "price":
                value, check = prices[field][i], annual(series.get(field, {}), y, "mean")
                # Same report, same years: the two averages differ by under a percent.
                if abs(value / check - 1) > 0.03:
                    raise ValueError(f"{field} {y}: printed {value}, monthly mean {check:.2f}")
            else:
                value = annual(series.get(field, {}), y, how)
            if not low <= value <= high:
                raise ValueError(f"{field} {y}: {value} outside {low}..{high}")
            values.append({"period": str(y), "value": round(value, digits)})
        forecasts.append({"commodity": commodity, "metric_ko": name, "unit": unit, "report": "eia-steo", "edition": label,
                          "published": published, "values": values, "basis": "official", "source_url": REPORT, "note_ko": note})
    return {"schema_version": "commodity_outlooks_auto_v1", "generated_at": now.isoformat(timespec="seconds"),
            "reports": {"eia-steo": {"issue": issue, "latest": {"edition": label, "published": published, "url": PAGE},
                                     "next_release": next_release}},
            "forecasts": forecasts}


def due(old: dict | None, today: str) -> bool:
    upcoming = (old or {}).get("reports", {}).get("eia-steo", {}).get("next_release")
    return not upcoming or today >= upcoming


def unchanged(old: dict | None, new: dict) -> bool:
    return bool(old) and {**old, "generated_at": None} == {**new, "generated_at": None}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    old = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else None
    now = datetime.now(timezone.utc)
    # EIA publishes at noon Eastern; the UTC date is never behind it.
    if not args.force and not due(old, now.date().isoformat()):
        print(f"next STEO {old['reports']['eia-steo']['next_release']}: nothing to do")
        return 0
    try:
        workbook = fetch(steo.CURRENT)
        year, month = edition(workbook)
        issue = f"{year}-{month:02d}"
        kept = (old or {}).get("reports", {}).get("eia-steo", {})
        if kept.get("issue", "") > issue:
            raise ValueError(f"workbook went back from {kept['issue']} to {issue}")
        try:
            published, upcoming = release_dates(fetch(PAGE).decode("utf-8", "replace"))
        except RuntimeError as error:
            print(f"::warning::STEO page unavailable, using the feed's date: {error}")
            published, upcoming = None, None
        published = published or feed_release(issue)
        # A page still showing the last issue's "next" date would stop the refresh for good or never.
        if upcoming and upcoming < (now - timedelta(days=1)).date().isoformat():
            upcoming = None
        new = build(workbook, printed_prices(report_text(fetch(REPORT))), published, upcoming, now)
    except (RuntimeError, ValueError, KeyError, StopIteration) as error:
        print(f"::warning::STEO outlook not refreshed: {error}")
        return 1
    if unchanged(old, new):
        print(f"{new['forecasts'][0]['edition']}: no change")
        return 0
    args.out.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{new['forecasts'][0]['edition']}: " + ", ".join(f"{f['metric_ko']} {[v['value'] for v in f['values']]}" for f in new["forecasts"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
