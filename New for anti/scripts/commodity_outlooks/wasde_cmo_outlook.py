#!/usr/bin/env python3
"""USDA crop balances and World Bank price forecasts for 정책 › 원자재 보고서
-> public/data/commodity_outlooks_wasde_cmo_v1.json. Keyless.

WASDE (monthly): the XML of the current month's report gives the world tables, its PDF the
release date and the year's release calendar. Not read again until the next listed date.
CMO (April and October): the Open Knowledge Repository's API names the newest issue; Table 1
of its PDF gives the prices. Every row is checked against the percent change printed beside it.

    python3 wasde_cmo_outlook.py            # refresh what is due
    python3 wasde_cmo_outlook.py --force    # re-read the current issues

The two are independent: one that fails keeps its previous figures and the run exits 1.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from http.client import HTTPException
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent.parent / "public" / "data" / "commodity_outlooks_wasde_cmo_v1.json"
WASDE = "https://www.usda.gov/oce/commodity/wasde/wasde{:%m%y}.{}"
UA = "GlobalTradeDashboard-CommodityReports/1.0 (+research; official sources only)"
OKR = "https://openknowledge.worldbank.org"
SEARCH = OKR + "/server/api/discover/search/objects?query=%22Commodity%20Markets%20Outlook%22&dsoType=item&sort=dc.date.issued,DESC&size=10"
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]

# title of the WASDE table, commodity, name in the label, plausible production in Mt
CROPS = [("World Wheat Supply and Use", "wheat", "밀", (600, 1100)), ("World Corn Supply and Use", "corn", "옥수수", (900, 1800)),
         ("World Soybean Supply and Use", "soybeans", "대두", (300, 650)), ("World Soybean Meal Supply and Use", "soybean_meal", "대두박", (200, 450)),
         ("World Rice Supply and Use", "rice", "쌀", (400, 750))]
# row of CMO Table 1, commodity, label, note
PRICES = [
    ("Crude oil, Brent", "oil", "브렌트유 가격", None), ("Coal, Australia", "thermal_coal", "호주 연료탄 가격", None),
    ("Natural gas, Europe", "gas", "유럽 가스 가격", None),
    ("Aluminum", "aluminum", "알루미늄 가격", None), ("Copper", "copper", "구리 가격", None),
    ("Iron ore", "iron_ore", "철광석 명목 가격", "건조 톤 기준."), ("Lead", "lead", "납 가격", None), ("Nickel", "nickel", "니켈 가격", None),
    ("Tin", "tin", "주석 가격", None), ("Zinc", "zinc", "아연 가격", None),
    ("Gold", "gold", "금 가격", None), ("Silver", "silver", "은 가격", None), ("Platinum", "platinum", "백금 가격", None),
    ("Wheat, United States, HRW", "wheat", "밀 가격", "미국산 경질 적색 겨울밀."), ("Maize", "corn", "옥수수 가격", None),
    ("Soybeans", "soybeans", "대두 가격", None), ("Soybean meal", "soybean_meal", "대두박 가격", None),
    ("Rice, Thailand, 5%", "rice", "쌀 가격", "태국산 5% 싸라기."),
    ("Urea, E. Europe", "urea", "요소 가격", "동유럽 기준."), ("Potassium chloride", "potash", "염화칼륨 가격", None),
    ("Sugar, World", "sugar", "설탕 가격", None), ("Coffee, Arabica", "coffee", "아라비카 커피 가격", None), ("Cocoa", "cocoa", "코코아 가격", None),
    ("Cotton", "cotton", "면화 가격", None), ("Oranges", "orange", "오렌지 가격", None), ("Palm oil", "palm_oil", "팜유 가격", None),
    ("Rubber, TSR20", "rubber", "천연고무 가격", "TSR20 등급."),
]
UNITS = {"$/mt": "달러/톤", "$/dmt": "달러/톤", "$/kg": "달러/kg", "$/toz": "달러/온스", "$/bbl": "달러/배럴", "$/mmbtu": "달러/MMBtu"}


def fetch(url: str) -> bytes:
    """The request feed_probe.py got 200 with from an Actions runner (2026-12-26)."""
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as answer:
            return answer.read()
    except (OSError, HTTPException) as error:
        raise RuntimeError(f"{url}: {error}") from error


def pages(pdf: bytes) -> list[str]:
    from pypdf import PdfReader
    return [page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf)).pages]


def forecast(commodity, name, unit, report, edition, published, values, url, note=None) -> dict:
    return {"commodity": commodity, "metric_ko": name, "unit": unit, "report": report, "edition": edition, "published": published,
            "values": [{"period": p, "value": v} for p, v in values], "basis": "official", "source_url": url, "note_ko": note}


# --- WASDE -----------------------------------------------------------------------------------

def attribute(node: ET.Element, prefix: str) -> str | None:
    """The report writer numbers its attributes per table (region1, region2 ...)."""
    return next((re.sub(r"\s+", " ", v).strip() for k, v in node.attrib.items() if k.startswith(prefix)), None)


def world_rows(root: ET.Element, title: str) -> dict[str, dict[str, float]]:
    """{season: {"Production": .., "Ending Stocks": ..}} for the world; this month's column of the projection."""
    out = {}
    for sheet in root.iter("Report"):
        if not re.match(re.escape(title) + r"\s*(\(|1/|$)", re.sub(r"\s+", " ", sheet.get("sub_report_title") or "").strip()):
            continue
        if "Million Metric Tons" not in (sheet.get("sub_report_subtitle") or ""):
            raise ValueError(f"{title}: unit is {sheet.get('sub_report_subtitle')!r}")
        month = sheet.get("Report_Month", "")[:3]
        for matrix in (m for m in sheet if m.tag.startswith("matrix")):
            season = re.match(r"20\d\d/\d\d", attribute(matrix, "region_header") or "")
            region = next((g for g in matrix.iter() if re.fullmatch(r"World( \d/)?", attribute(g, "region") or "")), None)
            if season is None or region is None:
                continue
            columns = [g for g in region.iter() if attribute(g, "forecast_month")]
            if columns:
                region = next((g for g in columns if attribute(g, "forecast_month")[:3] == month), None)
                if region is None:
                    raise ValueError(f"{title} {season.group(0)}: no {month} column")
            row = {}
            for group in region.iter():
                cell = next((c for c in group.iter("Cell") if attribute(c, "cell_value")), None) if attribute(group, "attribute") else None
                if cell is not None:
                    row.setdefault(attribute(group, "attribute"), float(attribute(cell, "cell_value").replace(",", "")))
            out[season.group(0)] = row
    return out


def release_calendar(text: str) -> list[str]:
    """'In 2027 the WASDE report will be released on Jan 12, Feb 10, ... and Dec 10.'"""
    m = re.search(r"In (20\d\d),? the WASDE report will be released on ([^.]*(?:\.(?=\s*\d)[^.]*)*)", text)
    if not m:
        return []
    names = [n[:3] for n in MONTHS]
    return [date(int(m.group(1)), names.index(mon) + 1, int(day)).isoformat()
            for mon, day in re.findall(r"([A-Z][a-z]{2})[a-z]*\.?\s+(\d{1,2})", m.group(2)) if mon in names]


def build_wasde(xml: bytes, pdf_text: str, issue: date) -> dict:
    root = ET.fromstring(xml)
    label = f"{MONTHS[issue.month - 1]} {issue.year}"
    stamps = {r.get("Report_Month") for r in root.iter("Report") if r.get("Report_Month")}
    if stamps != {label}:
        raise ValueError(f"asked for {label}, file says {sorted(stamps)}")
    m = re.search(rf"{MONTHS[issue.month - 1]}\s+(\d{{1,2}}),\s+{issue.year}", pdf_text)
    if not m:
        raise ValueError("no release date in the PDF")
    published = issue.replace(day=int(m.group(1))).isoformat()
    edition, url = f"{issue.year}년 {issue.month}월호", WASDE.format(issue, "pdf")
    rows = []
    for title, commodity, name, (low, high) in CROPS:
        seasons = world_rows(root, title)
        last = sorted(seasons)[-2:]
        if len(last) != 2 or int(last[1][:4]) not in (issue.year, issue.year - 1) or int(last[1][:4]) != int(last[0][:4]) + 1:
            raise ValueError(f"{title}: seasons {sorted(seasons)}")
        for column, what in (("Production", "생산"), ("Ending Stocks", "기말재고")):
            values = [(s, seasons[s][column]) for s in last]
            floor, ceiling = (low, high) if column == "Production" else (0.01 * low, high)
            if not all(floor <= v <= ceiling for _, v in values):
                raise ValueError(f"{title} {column}: {values}")
            rows.append(forecast(commodity, f"세계 {name} {what}", "백만 톤", "usda-wasde", edition, published, values, url))
    upcoming = next((d for d in release_calendar(pdf_text) if d > published), None)
    return {"report": {"issue": f"{issue:%Y-%m}", "latest": {"edition": edition, "published": published, "url": url}, "next_release": upcoming}, "forecasts": rows}


def refresh_wasde(old: dict | None, today: date, force: bool) -> dict | None:
    """None when there is nothing newer than what is kept."""
    kept = (old or {}).get("report", {})
    if not force and kept.get("next_release") and today.isoformat() < kept["next_release"]:
        return None
    issue = today.replace(day=1)
    if not force and kept.get("issue") == f"{issue:%Y-%m}":
        return None
    try:
        xml = fetch(WASDE.format(issue, "xml"))
    except RuntimeError:
        if kept.get("next_release", "9") <= today.isoformat():
            raise
        xml = b""  # no release date known: this month's file may simply not exist yet
    if b"<Report" not in xml:
        # Before the release (noon Eastern) USDA answers 200 with a "not yet available" page.
        print(f"WASDE {issue:%Y-%m} is not out yet")
        return None
    return build_wasde(xml, "\n".join(pages(fetch(WASDE.format(issue, "pdf")))), issue)


# --- World Bank ------------------------------------------------------------------------------

def newest_issue(search: dict) -> tuple[date, str, str]:
    """(issue month, date issued, item id) of the newest Commodity Markets Outlook in a search answer."""
    found = []
    for hit in search["_embedded"]["searchResult"]["_embedded"]["objects"]:
        item = hit["_embedded"]["indexableObject"]
        m = re.match(r"Commodity Markets Outlook, ([A-Z][a-z]+) (20\d\d)\b", item["name"])
        issued = item["metadata"].get("dc.date.issued")
        if m and m.group(1) in MONTHS and issued:
            found.append((date(int(m.group(2)), MONTHS.index(m.group(1)) + 1, 1), issued[0]["value"], item["uuid"]))
    if not found:
        raise ValueError("no Commodity Markets Outlook in the search answer")
    return max(found)


def report_url(bundles: dict) -> str:
    """The full report: the biggest PDF of the original files (summary and special focus are separate PDFs)."""
    files = [f for b in bundles["_embedded"]["bundles"] if b["name"] == "ORIGINAL"
             for f in b["_embedded"]["bitstreams"]["_embedded"]["bitstreams"] if f["name"].lower().endswith(".pdf")]
    if not files:
        raise ValueError("no PDF on the item")
    return max(files, key=lambda f: f["sizeBytes"])["_links"]["content"]["href"]


def price_table(text: str) -> dict[str, tuple[str, list[tuple[str, float]]]]:
    """{row: (unit, [(first forecast year, price), (second, price)])} out of Table 1.

    Columns: actual years, forecast years (2026f), the percent change of each forecast year, then
    the previous issue's figures.
    """
    # The extractor splits tightly set ones and sevens: '17.5' comes out as '1 7. 5', '1.10' as '1. 10'.
    text = re.sub(r"(?<![\d.])1 (?=\d{1,2}\. ?\d)", "1", text)
    text = re.sub(r"(?<=\d)\. (?=\d)", ".", text)
    out, years = {}, None
    for line in text.split("\n"):
        header = re.match(r"\s*Commodity\s+Unit\s+((?:20\d\df?\s*)+)$", line)
        if header:
            years = list(dict.fromkeys(header.group(1).split()))
            continue
        row = re.match(r"\s*(\S.*?)\s+(\$/[a-z]+)\s+(.*)$", line)
        if not years or not row:
            continue
        ahead = [i for i, y in enumerate(years) if y.endswith("f")]
        cells = [None if re.search(r"[^\d.,\-−]", c) or not re.search(r"\d", c) else float(c.replace(",", "").replace("−", "-")) for c in row.group(3).split()]
        if len(ahead) < 2 or len(cells) < len(years) + len(ahead):
            continue
        first, second = cells[ahead[0]], cells[ahead[1]]
        change = cells[len(years) + 1]
        name = re.sub(r"\s+\d$", "", row.group(1)).replace("U.S.", "United States")  # footnote number; spelling varies
        if None in (first, second, change) or first <= 0:
            continue
        # Prices are printed rounded; allow for that and nothing more.
        step = 10 ** -max(len(c.partition(".")[2]) for c in (row.group(3).split()[ahead[0]], row.group(3).split()[ahead[1]]))
        if abs((second / first - 1) * 100 - change) > 0.1 + 100 * step * (1 + second / first) / first:
            print(f"{name}: {first} -> {second} is not the printed {change}%, row dropped")
            continue
        out[name] = (row.group(2), [(years[ahead[0]][:4], first), (years[ahead[1]][:4], second)])
    return out


def build_cmo(table: dict, issue: date, published: str, url: str) -> dict:
    edition = f"{issue.year}년 {issue.month}월호"
    rows = []
    for row, commodity, name, note in PRICES:
        if row not in table:
            raise ValueError(f"Table 1 has no usable row {row!r}")
        unit, values = table[row]
        if values[0][0] != str(issue.year):
            raise ValueError(f"{row}: first forecast year {values[0][0]} in the {issue:%Y-%m} issue")
        rows.append(forecast(commodity, name, UNITS[unit], "wb-cmo", edition, published, values, url, note))
    return {"report": {"issue": f"{issue:%Y-%m}", "latest": {"edition": edition, "published": published, "url": url}, "next_release": None}, "forecasts": rows}


def refresh_cmo(old: dict | None, today: date, force: bool) -> dict | None:
    kept = (old or {}).get("report", {})
    issue, published, item = newest_issue(json.loads(fetch(SEARCH)))
    if not force and kept.get("issue", "") >= f"{issue:%Y-%m}":
        return None
    url = report_url(json.loads(fetch(f"{OKR}/server/api/core/items/{item}/bundles?embed=bitstreams")))
    text = "\n".join(t for t in pages(fetch(url)) if re.search(r"Commodity\s+Unit\s+20\d\d", t))
    return build_cmo(price_table(text), issue, published, url)


SOURCES = {"wb-cmo": refresh_cmo, "usda-wasde": refresh_wasde}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    old = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {"reports": {}, "forecasts": []}
    now, failed, changed = datetime.now(timezone.utc), False, False
    parts = {}
    for source, refresh in SOURCES.items():
        kept = {"report": old["reports"][source], "forecasts": [f for f in old["forecasts"] if f["report"] == source]} if source in old["reports"] else None
        try:
            new = refresh(kept, now.date(), args.force)
        except (RuntimeError, ValueError, KeyError, IndexError, ET.ParseError) as error:
            print(f"::warning::{source} outlook not refreshed: {error}")
            new, failed = None, True
        if new and new != kept:
            changed = True
            print(f"{source} {new['report']['latest']['edition']}: " + ", ".join(f"{f['metric_ko']} {[v['value'] for v in f['values']]}" for f in new["forecasts"]))
        else:
            print(f"{source}: no change")
        if new or kept:
            parts[source] = new or kept
    if changed:
        doc = {"schema_version": "commodity_outlooks_auto_v1", "generated_at": now.isoformat(timespec="seconds"),
               "reports": {s: p["report"] for s, p in parts.items()}, "forecasts": [f for p in parts.values() for f in p["forecasts"]]}
        args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
