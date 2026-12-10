#!/usr/bin/env python3
"""Crude steel production by country, from worldsteel's monthly press release.

worldsteel publishes "<Month> <YYYY> crude steel production" every month with
two tables: production by region (Table 1) and the top 10 producing countries
(Table 2), each with the month, the year-on-year change, the year to date and
its change. This reads the last N releases and keeps those numbers as
published -- no estimate is added, and "(e)" marks worldsteel's own estimates.

    python3 scripts/steel_output/build.py [--months 13] [--out PATH]
    python3 scripts/steel_output/build.py --fixture scripts/steel_output/fixtures/worldsteel_2026_10.txt

Output: New for anti/public/data/steel_output_v1.json
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "New for anti" / "public" / "data" / "steel_output_v1.json"
URL = "https://worldsteel.org/media/press-releases/{y}/{month}-{y}-crude-steel-production/"
MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
UA = "ChokeMonitor-SteelOutput/1.0 (+research; public press releases only)"

# worldsteel's country names -> the dashboard's (data.js M49_MAP names).
NAMES = {"United States": "USA", "Türkiye": "Turkey", "Turkey": "Turkey", "Viet Nam": "Vietnam",
         "Taiwan (China)": "Taiwan", "Russia": "Russia", "South Korea": "South Korea", "Iran": "Iran",
         "United Kingdom": "UK", "Saudi Arabia": "Saudi Arabia", "United Arab Emirates": "UAE"}

NUM = r"-?\d[\d,]*(?:\.\d+)?"
ROW = re.compile(rf"(?P<name>[A-Z][A-Za-zÀ-ÿ'’.&+\-]*(?: [A-Za-zÀ-ÿ'’.&+()\-]+)*?)(?P<e> \(e\))? "
                 rf"(?P<m>{NUM}) (?P<mc>{NUM}|-|–) (?P<y>{NUM}) (?P<yc>{NUM}|-|–)(?= |$)")


def num(s: str) -> Optional[float]:
    s = s.replace(",", "")
    return None if s in {"-", "–"} else float(s)


def visible_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def _rows(segment: str) -> List[Dict]:
    out = []
    for m in ROW.finditer(segment):
        name = m.group("name").strip()
        out.append({"name_ws": name, "name": NAMES.get(name, name), "estimated": bool(m.group("e")),
                    "mt": num(m.group("m")), "yoy_pct": num(m.group("mc")),
                    "ytd_mt": num(m.group("y")), "ytd_yoy_pct": num(m.group("yc"))})
    return out


REGIONS = ["Africa", "Asia and Oceania", "EU (27)", "Europe, Other", "Middle East", "North America",
           "Russia & other CIS + Ukraine", "South America"]
REGION_ROW = re.compile("(?P<name>" + "|".join(re.escape(r) for r in REGIONS) + rf") (?P<m>{NUM}) (?P<mc>{NUM}|-|–) (?P<y>{NUM}) (?P<yc>{NUM}|-|–)")


def _regions(segment: str) -> List[Dict]:
    return [{"name": m.group("name"), "mt": num(m.group("m")), "yoy_pct": num(m.group("mc")),
             "ytd_mt": num(m.group("y")), "ytd_yoy_pct": num(m.group("yc"))} for m in REGION_ROW.finditer(segment)]


def parse_release(text: str) -> Dict:
    """Visible text of one monthly release -> regions, top-10 countries, world."""
    head = re.search(r"Table 1\. Crude steel production by region (\w{3}) (\d{4}) \(Mt\)", text)
    if not head:
        raise ValueError("Table 1 header not found")
    t1 = text[head.end():]
    t1 = t1[: t1.find("Total ")] if "Total " in t1 else t1
    # Drop the header labels before the first row.
    t1 = re.sub(r"^.*?Jan-\w{3} \d{4} \(Mt\) % change Jan-\w{3} \d{2}/\d{2} ", "", t1)
    total = re.search(rf"Total (\d+) countries ({NUM}) ({NUM}) ({NUM}) ({NUM})", text)
    t2s = re.search(r"Table 2\. Top 10 steel-producing countries .*?% change Jan-\w{3} \d{2}/\d{2} ", text)
    if not t2s:
        raise ValueError("Table 2 not found")
    t2 = text[t2s.end():]
    end = re.search(r" e [–-] estimated|#Ends#|Notes to Editors", t2)
    t2 = t2[: end.start()] if end else t2
    countries = _rows(t2)
    if not (5 <= len(countries) <= 10):
        raise ValueError(f"expected the top-10 table, parsed {len(countries)} rows")
    month = MONTHS.index(next(m for m in MONTHS if m.startswith(head.group(1).lower()))) + 1
    world = None
    if total:
        world = {"countries": int(total.group(1)), "mt": num(total.group(2)), "yoy_pct": num(total.group(3)),
                 "ytd_mt": num(total.group(4)), "ytd_yoy_pct": num(total.group(5))}
    return {"month": f"{head.group(2)}-{month:02d}", "world": world, "regions": _regions(t1), "countries": countries}


def months_back(today: date, n: int) -> List[date]:
    out, y, m = [], today.year, today.month
    for _ in range(n):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        out.append(date(y, m, 1))
    return out


def fetch(url: str) -> Optional[str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None  # not published yet
        raise


def build(n: int) -> Dict:
    releases, errors = [], []
    for d in months_back(date.today(), n):
        url = URL.format(y=d.year, month=MONTHS[d.month - 1])
        try:
            raw = fetch(url)
        except Exception as e:  # keep the rest of the months
            errors.append({"url": url, "error": str(e)[:200]})
            continue
        if raw is None:
            continue
        text = visible_text(raw)
        if "Table 1." not in text:
            continue  # the month's page exists before its release is posted
        try:
            rel = parse_release(text)
        except ValueError as e:
            errors.append({"url": url, "error": str(e)})
            continue
        rel["url"] = url
        releases.append(rel)
        time.sleep(1.0)
    releases.sort(key=lambda r: r["month"], reverse=True)
    return {
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": {"name": "World Steel Association (worldsteel) monthly crude steel production press release",
                   "url": "https://worldsteel.org/media/press-releases/",
                   "note_ko": "세계철강협회 월간 발표의 지역별 표와 생산 상위 10개국 표를 발표값 그대로 옮겼습니다. (e)는 세계철강협회 추정치입니다."},
        "releases": releases,
        "errors": errors,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=13)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--fixture")
    a = ap.parse_args()
    if a.fixture:
        print(json.dumps(parse_release(Path(a.fixture).read_text()), ensure_ascii=False, indent=1))
        return 0
    doc = build(a.months)
    if not doc["releases"]:
        print(json.dumps(doc["errors"], indent=1), file=sys.stderr)
        raise SystemExit("no release parsed -- refusing to overwrite the snapshot")
    tmp = Path(a.out + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    tmp.replace(a.out)
    latest = doc["releases"][0]
    print(f"steel output: {len(doc['releases'])} releases, latest {latest['month']}, errors {len(doc['errors'])}")
    for c in latest["countries"]:
        print(f"  {c['name']:<12} {c['mt']:>6} Mt  {c['yoy_pct']:+}%  YTD {c['ytd_mt']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
