"""The issues traders watch in each producing country (config/issues.json)."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

CONFIG = Path(__file__).resolve().parents[1] / "config" / "issues.json"


def load_issues(path: Path = CONFIG) -> List[Dict[str, Any]]:
    topics = json.loads(path.read_text(encoding="utf-8"))["topics"]
    return [{**t, "pattern": re.compile(t["match"], re.I)} for t in topics]


def goods_for(topic: Optional[Dict[str, Any]], title: str) -> List[str]:
    """Commodities for a headline that names none: all of the issue's, or those its words point to."""
    if not topic:
        return []
    if "goods_by" not in topic:
        return list(topic["commodities"])
    return [g for words, goods in topic["goods_by"].items() if re.search(words, title or "", re.I) for g in goods]


def issue_for(title: str, countries: Sequence[str], commodities: Sequence[str], topics: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The first watched issue a headline is about: its words, its country, and a shared commodity if it names any."""
    for t in topics:
        if commodities and not set(commodities) & set(t["commodities"]):
            continue
        if (t.get("anywhere") or set(countries) & set(t["iso3"])) and t["pattern"].search(title or ""):
            return t
    return None
