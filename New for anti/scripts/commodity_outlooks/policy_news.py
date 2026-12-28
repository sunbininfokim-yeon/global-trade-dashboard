#!/usr/bin/env python3
"""EU and IMO announcements for 정책 › 원자재 보고서 -> public/data/commodity_policy_news_v1.json.

Reads the institutions' own lists (config/policy_news.json), keeps the headlines that match a
topic and files them under a commodity and, where there is one, a policy entry. Headlines
stay for KEEP_DAYS after they leave a feed. Korean titles come from Gemini when the key is set
(the client commodity_reports uses); without it the original is shown.

    python3 policy_news.py

A source that fails keeps what it gave before; if all fail nothing is written and it exits 1.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "commodity_reports"))

from commodity_reports import feeds  # noqa: E402
from commodity_reports.gemini import GeminiAnnotator  # noqa: E402

CONFIG = ROOT / "config" / "policy_news.json"
OUT = ROOT.parent.parent / "public" / "data" / "commodity_policy_news_v1.json"
UA = "GlobalTradeDashboard-CommodityReports/1.0 (+research; official sources only)"
KEEP_DAYS = 180
IMO_CARD = re.compile(r'badge-sm">\s*(\d{1,2} [A-Z][a-z]+ 20\d\d)\s*</span>.*?card-title"><a href="([^"]+)">(.*?)</a>', re.S)


def parse(source: dict, body: str) -> list[dict]:
    """[{title, url, date}] from one list, newest or not."""
    if source["kind"] == "imo":  # no feed: cards with a date badge and a headline link
        rows = [(html.unescape(re.sub(r"<[^>]+>", "", title)), urljoin(source["url"], url),
                 datetime.strptime(date, "%d %B %Y").date().isoformat()) for date, url, title in IMO_CARD.findall(body)]
    else:
        rows = []
        for item in ET.fromstring(body).iter("item"):
            field = {child.tag.split("}")[-1]: (child.text or "").strip() for child in item}
            # The publisher's own calendar day: midnight in Brussels is the day before in UTC.
            sent = field.get("pubDate")
            date = parsedate_to_datetime(sent).date().isoformat() if sent else field.get("updated", "")[:10]
            rows.append((field.get("title", ""), field.get("link", ""), date))
    out = []
    for title, url, date in rows:
        title = re.sub(r"^Press release - ", "", re.sub(r"\s+", " ", title)).strip(" *")
        if title and date and url.startswith("https://"):
            out.append({"title": title, "url": url, "date": date})
    return out


def classify(row: dict, source: dict, config: dict) -> dict | None:
    if re.search(config["exclude_re"], row["title"], re.I):
        return None
    topics = [t for t in config["topics"] if t["institution"] == source["institution"] and re.search(t["title_re"], row["title"], re.I)]
    if not topics:
        return None
    return {**row, "source": source["id"], "agency_ko": source["agency_ko"], "institution": source["institution"],
            "theme": topics[0]["theme"], "topics": [t["id"] for t in topics],
            "policies": [t["policy"] for t in topics if t["policy"]],
            "commodities": list(dict.fromkeys(c for t in topics for c in t["commodities"]))}


def merge(old: list[dict], new: list[dict], sources: dict, config: dict, today: str) -> list[dict]:
    """Kept headlines are filed again, so an edited topic applies to them too. One row per link, and per
    title and day: the Commission repeats a press release on several sites."""
    floor = (datetime.fromisoformat(today) - timedelta(days=KEEP_DAYS)).date().isoformat()
    titles_ko = {o["url"]: o for o in old if o.get("title_ko")}
    rows, urls, heads = [], set(), set()
    for raw in [*new, *old]:
        source = sources.get(raw["source"])
        row = source and classify({k: raw[k] for k in ("title", "url", "date")}, source, config)
        head = (raw["title"].lower(), raw["date"])
        if not row or row["date"] < floor or row["url"] in urls or head in heads:
            continue
        urls.add(row["url"])
        heads.add(head)
        kept = titles_ko.get(row["url"])
        row["title_ko"] = kept["title_ko"] if kept and kept["title"] == row["title"] else None
        rows.append(row)
    return sorted(rows, key=lambda r: (r["date"], r["url"]), reverse=True)


def translate(rows: list[dict], annotator) -> None:
    todo = [r for r in rows if not r["title_ko"]]
    done = annotator.annotate([{"key": r["url"], "title": r["title"], "lang": "en"} for r in todo])
    for r in todo:
        r["title_ko"] = (done.get(r["url"]) or {}).get("ko")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    sources = {s["id"]: s for s in config["sources"]}
    old = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {"items": [], "checked": {}}
    now = datetime.now(timezone.utc)

    def read(source: dict):
        try:
            rows = parse(source, feeds.fetch_text(source["url"], user_agent=UA, timeout=30))
            return rows or RuntimeError("no dated headline in the page")
        except Exception as error:  # noqa: BLE001 -- one institution must not stop the others
            return error

    with ThreadPoolExecutor(len(sources)) as pool:
        results = dict(zip(sources, pool.map(read, sources.values())))
    new, checked = [], dict(old.get("checked", {}))
    for sid, rows in results.items():
        if isinstance(rows, Exception):
            print(f"::warning::{sid}: {type(rows).__name__}: {rows}")
            continue
        # A day, not a time: the file must not change on every run.
        checked[sid] = now.date().isoformat()
        new += [{**r, "source": sid} for r in rows]
    if not new:
        return 1
    items = merge(old["items"], new, sources, config, now.date().isoformat())
    annotator = GeminiAnnotator()
    translate(items, annotator)
    if annotator.error:
        print(f"::warning::headlines left in English: {annotator.error}")
    doc = {"schema_version": "commodity_policy_news_v1", "checked": checked, "items": items}
    if doc == old:
        print("no change")
        return 0
    args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(items)} headlines, {len({i['url'] for i in items} - {i['url'] for i in old['items']})} new")
    return 0


if __name__ == "__main__":
    sys.exit(main())
