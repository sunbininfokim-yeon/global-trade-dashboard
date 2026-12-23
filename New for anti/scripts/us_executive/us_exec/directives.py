"""Engine 1 -- 백악관 의사결정 → 부처. Executive orders, memoranda, determinations, proclamations.

Reads the Federal Register's own list and each document's official text, and
records which department the text directs, consults or names, with the sentence.
A document already analysed is carried over; its text does not change.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List

from . import text, web

API = "https://www.federalregister.gov/api/v1/documents.json"
FIELDS = ["document_number", "title", "subtype", "executive_order_number", "signing_date", "publication_date",
          "abstract", "html_url", "pdf_url", "raw_text_url", "disposition_notes"]
KINDS = {"Executive Order": "eo", "Memorandum": "memo", "Determination": "determination",
         "Proclamation": "proclamation", "Notice": "notice", "Presidential Order": "order"}
PARSER = 1  # bump to re-read every document after changing text.py


def listing(since: str) -> List[dict]:
    rows, page = [], 1
    while True:
        data = web.get_json(web.query(API, [("per_page", 1000), ("page", page), ("order", "newest"),
                                            ("conditions[type][]", "PRESDOCU"),
                                            ("conditions[publication_date][gte]", since)]
                                      + [("fields[]", f) for f in FIELDS]))
        rows += data.get("results") or []
        if page >= (data.get("total_pages") or 1):
            return rows
        page += 1


def analyse(doc: dict, body: str) -> dict:
    kind = KINDS.get(doc.get("subtype") or "", "other")
    return {
        "id": doc["document_number"], "kind": kind, "eo_number": int(doc["executive_order_number"]) if doc.get("executive_order_number") else None,
        "title": doc["title"], "signed": doc.get("signing_date") or doc.get("publication_date"),
        "published": doc.get("publication_date"), "url": doc["html_url"], "pdf_url": doc.get("pdf_url"),
        "notes": text.clip(doc.get("disposition_notes"), 300),
        "depts": text.affected_departments(body), "budget": text.budget_clauses(body), "parser": PARSER,
    }


def collect(since: str, previous: List[dict]) -> Dict[str, object]:
    done = {r["id"]: r for r in previous if r.get("parser") == PARSER}
    docs = [d for d in listing(since) if d.get("raw_text_url")]
    failures: List[str] = []

    def one(doc: dict):
        if doc["document_number"] in done:
            row = dict(done[doc["document_number"]])
            row["notes"] = text.clip(doc.get("disposition_notes"), 300)  # later amendments show up here
            return row
        try:
            return analyse(doc, text.fr_text(web.get(doc["raw_text_url"]).decode("utf-8", "replace")))
        except Exception as exc:  # noqa: BLE001 -- one unreadable text must not drop the rest
            failures.append(f"{doc['document_number']}: {type(exc).__name__}")
            return None

    with ThreadPoolExecutor(4) as pool:
        rows = [r for r in pool.map(one, docs) if r]
    return {"rows": rows, "failures": failures, "listed": len(docs)}
