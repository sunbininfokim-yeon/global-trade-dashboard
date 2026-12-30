"""Engine 2 -- 연방관보 규제. Rules and proposed rules, and the notices that carry out an order.

A document is tied to an executive order only when its title or abstract cites
that order's number. Full-text citations are not used: every rule cites the
regulatory-review orders in its boilerplate.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Dict, Iterator, List, Tuple

from . import text, web

API = "https://www.federalregister.gov/api/v1"
FIELDS = ["document_number", "type", "title", "abstract", "publication_date", "effective_on", "comments_close_on",
          "html_url", "agencies", "significant", "action"]
_CITE = re.compile(r"(?:Executive\s+Orders?|E\.?\s?O\.?)\s*(?:\(E\.?O\.?\)\s*)?(?:No\.\s*)?(1\d{4})(?:(?:,|\s+and|,\s+and)\s+(1\d{4})\b)?", re.I)


def cited_orders(value: str, known: set) -> List[int]:
    found = {int(n) for m in _CITE.finditer(value or "") for n in m.groups() if n}
    return sorted(found & known)


def windows(since: str, days: int = 30) -> Iterator[Tuple[str, str]]:
    start, today = date.fromisoformat(since), date.today() + timedelta(days=1)
    while start <= today:
        end = min(start + timedelta(days=days - 1), today)
        yield start.isoformat(), end.isoformat()
        start = end + timedelta(days=1)


def agency_departments() -> Dict[str, str]:
    """Federal Register agency slug -> department id, following parent_id."""
    agencies = {a["id"]: a for a in web.get_json(f"{API}/agencies") if a.get("id")}
    own = {slug: d["id"] for d in text.DEPARTMENTS for slug in d["fr_slugs"]}
    out = {}
    for agency in agencies.values():
        node, hops = agency, 0
        while node and hops < 5:
            if node.get("slug") in own:
                out[agency["slug"]] = own[node["slug"]]
                break
            node, hops = agencies.get(node.get("parent_id")), hops + 1
    return out


def _fetch(kind: str, start: str, end: str, term: str = "") -> Iterator[dict]:
    page = 1
    while True:
        params = [("per_page", 1000), ("page", page), ("order", "newest"), ("conditions[type][]", kind),
                  ("conditions[publication_date][gte]", start), ("conditions[publication_date][lte]", end)]
        if term:
            params.append(("conditions[term]", term))
        data = web.get_json(web.query(f"{API}/documents.json", params + [("fields[]", f) for f in FIELDS]), timeout=90)
        yield from data.get("results") or []
        if page >= (data.get("total_pages") or 1):
            return
        page += 1


def normalise(doc: dict, dept_by_slug: Dict[str, str], orders: set) -> dict:
    depts = sorted({dept_by_slug[a["slug"]] for a in doc.get("agencies") or [] if a.get("slug") in dept_by_slug})
    return {
        "id": doc["document_number"],
        "kind": {"Rule": "rule", "Proposed Rule": "proposed", "Notice": "notice"}.get(doc.get("type"), "other"),
        "title": doc["title"], "abstract": text.clip(doc.get("abstract"), 700), "action": text.clip(doc.get("action"), 90),
        "published": doc.get("publication_date"), "effective": doc.get("effective_on"),
        "comments_close": doc.get("comments_close_on"), "url": doc["html_url"], "significant": bool(doc.get("significant")),
        "agencies": [a.get("name") or a.get("raw_name") for a in (doc.get("agencies") or [])][-2:],
        "depts": depts, "orders": cited_orders(f"{doc['title']} {doc.get('abstract') or ''}", orders),
    }


def collect(since: str, orders: set) -> Dict[str, object]:
    """Keep what cites an order, plus significant rules; the rest is counted, not listed."""
    dept_by_slug = agency_departments()
    kept, scanned = {}, 0
    for start, end in windows(since):
        for kind, term in (("RULE", ""), ("PRORULE", ""), ("NOTICE", '"Executive Order"')):
            for doc in _fetch(kind, start, end, term):
                scanned += 1
                row = normalise(doc, dept_by_slug, orders)
                if row["depts"] and (row["orders"] or (row["significant"] and row["kind"] != "notice")):
                    kept[row["id"]] = row
    return {"rows": sorted(kept.values(), key=lambda r: (r["published"], r["id"]), reverse=True), "scanned": scanned}
