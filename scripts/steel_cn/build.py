#!/usr/bin/env python3
"""China steel indicators from the China Iron and Steel Association homepage.

CISA's homepage draws two charts from JSON endpoints (found 2026-12-11 by
tools/ops/feed_probe.py's render mode, which lists a page's XHR calls):

  enterprisePriceEcharts  中国钢材价格指数 (CSPI, composite steel price index)
                          by month, this year and last year
  crudeSteelEcharts       重点统计钢铁企业 crude steel chart, by month, this
                          year and last year

Both answer {"thisYear": [...], "thisY": 2026, "lastYear": [...], "lastY": 2025}.
The values are kept as published. The crude steel chart's unit is not stated
in the payload, so the screen shows its year-on-year change only (a ratio of
two values on the same chart), never the level as tonnes.

    python3 scripts/steel_cn/build.py [--out PATH]

Output: New for anti/public/data/steel_cn_v1.json
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "New for anti" / "public" / "data" / "steel_cn_v1.json"
API = "https://www.chinaisa.org.cn/gxportal/xfpt/portal/"
HOME = "https://www.chinaisa.org.cn/gxportal/xfgl/portal/index.html"
UA = "ChokeMonitor-SteelCN/1.0 (+research; public homepage charts only)"
# The page posts params=<JSON, URL-encoded twice>.
EMPTY = "params=" + urllib.parse.quote(urllib.parse.quote("{}"))


def enc(obj: Dict) -> str:
    return "params=" + urllib.parse.quote(urllib.parse.quote(json.dumps(obj, separators=(",", ":"), ensure_ascii=False)))


def post(endpoint: str, body: str = EMPTY) -> Dict:
    req = urllib.request.Request(API + endpoint, data=body.encode(), method="POST", headers={
        "User-Agent": UA, "Accept": "application/json, text/javascript, */*; q=0.01",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "X-Requested-With": "XMLHttpRequest"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def series(doc: Dict) -> Dict:
    """Chart payload -> month-keyed points, oldest first, with YoY where both years exist."""
    this_y, last_y = int(doc["thisY"]), int(doc["lastY"])
    this, last = [float(v) for v in doc.get("thisYear") or []], [float(v) for v in doc.get("lastYear") or []]
    if not this or this_y != last_y + 1:
        raise ValueError("unexpected chart payload")
    points: List[Dict] = []
    for i, v in enumerate(last):
        points.append({"month": f"{last_y}-{i + 1:02d}", "value": v})
    for i, v in enumerate(this):
        prev = last[i] if i < len(last) else None
        points.append({"month": f"{this_y}-{i + 1:02d}", "value": v,
                       "yoy_pct": round((v / prev - 1) * 100, 2) if prev else None})
    return {"points": points, "latest": points[-1]}


# 钢材价格指数 column: weekly 「国内市场八个品种价格及指数」 and 「主要市场价格」.
# Both are published as one PNG table (no numbers in the HTML), so the screen
# shows CISA's own image with its date and link -- never OCR'd prices.
PRICE_COLUMN = "17b6a9a214c94ccc28e56d4d1a2dbb5acef3e73da431ddc0a849a4dcfc487d04"
PRICE_KINDS = (("eight_items", "八个品种价格及指数", "국내 시장 8개 품목 가격·지수"), ("main_markets", "主要市场价格", "주요 시장 가격"))
LIST_ROW = re.compile(r"href='(content\.html\?articleId=([0-9a-f]{32,})&columnId=[0-9a-f]+)'[^>]*title='([^']+)'[^>]*>.*?<span>(\d{4}-\d{2}-\d{2})</span>", re.S)
IMG = re.compile(r'<img[^>]+src=\\?"(https://www\.chinaisa\.org\.cn/gxportalFile/[^"\\]+\.(?:png|jpe?g|gif))', re.I)


def price_items(list_html: str) -> List[Dict]:
    """The newest article of each kind in the price column's list HTML."""
    out, seen = [], set()
    for href, aid, title, day in LIST_ROW.findall(list_html):
        for kind, marker, label in PRICE_KINDS:
            if marker in title and kind not in seen:
                seen.add(kind)
                out.append({"kind": kind, "label_ko": label, "title": title.strip(), "date": day, "article_id": aid,
                            "article_url": "https://www.chinaisa.org.cn/gxportal/xfgl/portal/" + href})
    return out


def image_of(article_html: str) -> Optional[str]:
    m = IMG.search(article_html)
    return m.group(1) if m else None


def build() -> Dict:
    out: Dict = {"schema_version": 1, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "source": {"name": "China Iron and Steel Association (中国钢铁工业协会) homepage charts", "url": HOME,
                            "note_ko": "중국강철공업협회 홈페이지 차트 값을 그대로 옮겼습니다. 조강 차트는 단위가 응답에 없어 전년 같은 달 대비 증감만 표시합니다."},
                 "errors": []}
    for key, endpoint in (("cspi", "enterprisePriceEcharts"), ("key_crude_steel", "crudeSteelEcharts")):
        try:
            out[key] = series(post(endpoint))
        except Exception as e:  # keep the other chart
            out["errors"].append({"endpoint": endpoint, "error": str(e)[:200]})
    try:
        items = price_items(post("getIndexArticleList", enc({"columnId": PRICE_COLUMN, "pattern": "yyyy-MM-dd"}))["articleListHtml"])
        for it in items:
            art = post("viewArticleById", enc({"articleId": it["article_id"], "columnId": PRICE_COLUMN}))
            it["image_url"] = image_of(art.get("article_content") or "")
        out["weekly_prices"] = [it for it in items if it.get("image_url")]
        if not out["weekly_prices"]:
            out["errors"].append({"endpoint": "weekly_prices", "error": "no price table image found"})
    except Exception as e:
        out["errors"].append({"endpoint": "weekly_prices", "error": str(e)[:200]})
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    doc = build()
    if "cspi" not in doc and "key_crude_steel" not in doc:
        raise SystemExit(f"no chart read -- refusing to overwrite: {doc['errors']}")
    tmp = Path(a.out + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    tmp.replace(a.out)
    for k in ("cspi", "key_crude_steel"):
        if k in doc:
            print(k, doc[k]["latest"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
