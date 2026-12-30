"""Copyright rules, enforced. The rules themselves are in rights.json.

A news article gives us its headline, link, outlet and date. Nothing else of
the article is stored, and no number is lifted out of it: a price quoted from
Argus in a newspaper is still Argus's price. Numbers come only from the
sources listed under open_data.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlsplit

RULES = json.loads((Path(__file__).parent / "rights.json").read_text(encoding="utf-8"))


def _on(host: str, domain: str) -> bool:
    return host == domain or host.endswith("." + domain)


def refusal(url: str) -> str | None:
    """Why an article may not be used, or None."""
    parts = urlsplit(url or "")
    host = (parts.hostname or "").lower()
    if parts.scheme not in ("http", "https") or not host:
        return "no_link"
    if _on(host, "news.google.com"):
        return "no_direct_link"
    if any(_on(host, r["domain"]) for r in RULES["no_automated_use"]):
        return "no_automated_use"
    if any(_on(host, r["domain"]) for r in RULES["reposters"]):
        return "reposter"
    return None


def check(doc: dict) -> None:
    """Raise ValueError if the output holds anything the rules do not allow."""
    allowed = set(RULES["headline_fields"])
    for row in doc["articles"]:
        extra = set(row) - allowed
        if extra:
            raise ValueError(f"article field not allowed: {sorted(extra)}")
        if refusal(row["url"]):
            raise ValueError(f"article from a refused address: {row['url']}")
        if len(row["title"]) > RULES["max_title_chars"] or "\n" in row["title"]:
            raise ValueError(f"longer than a headline: {row['url']}")
        if not row["outlet"]:
            raise ValueError(f"no credit: {row['url']}")
        if any(isinstance(v, (int, float)) and not isinstance(v, bool) for v in row.values()):
            raise ValueError(f"a number taken from an article: {row['url']}")
    for series in doc["open_rates"]:
        if series["id"] not in RULES["open_data"]:
            raise ValueError(f"numbers from a source not cleared as open: {series['id']}")
