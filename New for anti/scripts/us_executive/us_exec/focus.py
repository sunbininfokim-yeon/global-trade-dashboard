"""중심 분야(광산·재무·농무·USTR)의 세부 주제 분류. Rules live in config/focus.json; the first topic that fits wins."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import List, Optional

AREAS: List[dict] = json.loads((Path(__file__).resolve().parents[1] / "config" / "focus.json").read_text("utf-8"))["areas"]


def _fits(topic: dict, title: str, source: str, series: str) -> bool:
    if topic.get("also") and not re.search(topic["also"], title, re.I):
        return False
    return any(rule and re.search(rule, value, re.I) for rule, value in
               ((topic.get("source"), source), (topic.get("series"), series), (topic.get("match"), title)))


def topic_of(area: dict, row: dict) -> Optional[str]:
    """None when the row is outside the area. An area with a `dept` holds all of that department's reports."""
    title = row["title"]
    if area.get("dept"):
        if row.get("dept") != area["dept"]:
            return None
    elif area.get("exclude") and re.search(area["exclude"], title, re.I):
        return None
    return next((t["id"] for t in area["topics"] if _fits(t, title, row.get("source_id") or "", row.get("series") or "")), None)


def sources_of(area: dict, rows: List[dict], status: List[dict]) -> List[dict]:
    """The sources that feed an area, with what each returned in the last run."""
    feeding = {r["source_id"] for r in rows}
    return [s for s in status if s["id"] != "pinned" and (s["id"] in feeding or (area.get("dept") and s.get("dept") == area["dept"])
            or (area.get("sources") and re.search(area["sources"], s["id"])))]  # pinned: typed in by hand
