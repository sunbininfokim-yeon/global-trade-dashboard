#!/usr/bin/env python3
"""Stainless steel melt shop production by region, from worldstainless.

The world stainless association (worldsteel's stainless programme) publishes a
press release each quarter, "Stainless steel melt shop production ... in the
first <n> months of <YYYY>", with one table: Asia, China, European Union,
United States, Others and Total in thousand tonnes for the quarter and the
year to date, each against the year before, and the % changes. This finds the
newest such release in the association's RSS feed, reads the table as
published, and keeps earlier quarters from the previous output so the screen
can show a short history.

    python3 scripts/steel_stainless/build.py [--out PATH]
    python3 scripts/steel_stainless/build.py --fixture scripts/steel_stainless/fixtures/worldstainless_2026_q3.txt

Output: New for anti/public/data/steel_stainless_v1.json
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "New for anti" / "public" / "data" / "steel_stainless_v1.json"
FEED = "https://worldstainless.org/feed/"
UA = "ChokeMonitor-SteelStainless/1.0 (+research; public press releases only)"
KEEP = 8  # quarters of history

REGIONS = {"Asia": "Asia", "China": "China", "European Union": "EU", "United States": "USA",
           "Others": "Others", "Total": "Total"}
NUM = r"-?\d[\d,]*(?:\.\d+)?"
PERIOD = re.compile(r"\b((?:Q\d(?:\s*-\s*Q\d)?|H\d|FY)\s+\d{4})\b")


def num(s: str) -> float:
    return float(s.replace(",", ""))


def visible_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def parse_release(text: str) -> Dict:
    """Visible text of one release -> periods, rows (kt and % change), footnote."""
    head = re.search(r"Region thousand tonnes % change ", text)
    if not head:
        raise ValueError("production table header not found")
    body = text[head.end():]
    first = re.search(r"\bAsia " + NUM, body)
    if not first:
        raise ValueError("Asia row not found")
    header = body[: first.start()]
    # The header lists the kt columns, then the % columns ("Q3 '26/ Q3 '25" ...).
    periods = []
    for p in PERIOD.findall(header.split("'")[0] if "'" in header else header):
        p = re.sub(r"\s*-\s*", "-", p)
        if p not in periods:
            periods.append(p)
    if len(periods) < 2 or len(periods) % 2:
        raise ValueError(f"unexpected period columns {periods}")
    ncol, npct = len(periods), len(periods) // 2
    rows = []
    rest = body[first.start():]
    for name, key in REGIONS.items():
        m = re.search(rf"\b{re.escape(name)}(?: \(\d\))?((?: {NUM}){{{ncol}}})((?: {NUM}%){{{npct}}})", rest)
        if not m:
            if key in ("Asia", "Total"):
                raise ValueError(f"{name} row not found")
            continue
        kt = [num(x) for x in m.group(1).split()]
        pct = [num(x.rstrip("%")) for x in m.group(2).split()]
        rows.append({"region": key, "kt": dict(zip(periods, kt)),
                     "yoy_pct": dict(zip(periods[1::2], pct))})
    note = re.search(r"\(1\) - ([A-Z][^.]*?)(?= For | Related|$)", rest)
    # Current periods are the second of each pair: Q3 2026 (quarter) and Q1-Q3 2026 (year to date).
    cur = periods[1::2]
    date_m = re.search(r"\b(\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|"
                       r"November|December) \d{4})\b", text)
    published = datetime.strptime(date_m.group(1), "%d %B %Y").date().isoformat() if date_m else None
    return {"quarter": cur[0], "ytd": cur[-1] if len(cur) > 1 else cur[0], "periods": periods,
            "published": published, "rows": rows, "others_note": note.group(1).strip() if note else None}


def fetch(url: str, accept: str = "text/html") -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept + ", */*;q=0.8"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def find_release(feed_xml: str) -> Optional[Dict]:
    root = ET.fromstring(feed_xml.encode("utf-8"))
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        if re.search(r"melt\s*shop production", title, re.I):
            return {"title": title, "url": (it.findtext("link") or "").strip()}
    return None


def merge(previous: Optional[Dict], latest: Dict) -> List[Dict]:
    hist = {r["quarter"]: r for r in (previous or {}).get("releases") or []}
    hist[latest["quarter"]] = latest

    def order(q: str):
        m = re.match(r"Q(\d) (\d{4})", q)
        return (int(m.group(2)), int(m.group(1))) if m else (0, 0)
    return sorted(hist.values(), key=lambda r: order(r["quarter"]), reverse=True)[:KEEP]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--fixture")
    a = ap.parse_args()
    if a.fixture:
        print(json.dumps(parse_release(Path(a.fixture).read_text()), ensure_ascii=False, indent=1))
        return 0
    out = Path(a.out)
    try:
        previous = json.loads(out.read_text())
    except (OSError, ValueError):
        previous = None
    errors = []
    releases = (previous or {}).get("releases") or []
    try:
        rel = find_release(fetch(FEED, "application/rss+xml"))
        if not rel:
            raise ValueError("no melt shop production item in the feed")
        latest = parse_release(visible_text(fetch(rel["url"])))
        latest.update(title=rel["title"], url=rel["url"])
        releases = merge(previous, latest)
        print(f"{latest['quarter']}: {len(latest['rows'])} rows, published {latest['published']}")
    except Exception as e:  # noqa: BLE001 -- keep the last snapshot, report the error
        errors.append({"source": "worldstainless", "error": f"{type(e).__name__}: {e}"[:200]})
        print(json.dumps(errors, indent=1), file=sys.stderr)
    if not releases:
        return 1
    doc = {"schema_version": 1, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "source": {"name": "world stainless association", "feed": FEED,
                      "unit": "thousand tonnes", "measure": "stainless steel melt shop production"},
           "releases": releases, "errors": errors}
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
