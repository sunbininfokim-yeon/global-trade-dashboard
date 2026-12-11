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


def post(endpoint: str) -> Dict:
    req = urllib.request.Request(API + endpoint, data=EMPTY.encode(), method="POST", headers={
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
