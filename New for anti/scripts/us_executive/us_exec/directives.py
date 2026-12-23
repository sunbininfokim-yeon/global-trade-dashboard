"""Engine 1 -- 백악관 의사결정 → 부처. Executive orders, memoranda, determinations, proclamations.

Reads the Federal Register's own list and each document's official text, and
records which department the text directs, consults or names, with the sentence.
A document already analysed is carried over; its text does not change.

The text comes from GovInfo's copy of the same issue: federalregister.gov
throttles bulk text requests. What does not fit in one run waits for the next.
"""
from __future__ import annotations

import re
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List

from . import text, web

API = "https://www.federalregister.gov/api/v1/documents.json"
FIELDS = ["document_number", "title", "subtype", "executive_order_number", "signing_date", "publication_date",
          "abstract", "html_url", "pdf_url", "raw_text_url", "disposition_notes"]
KINDS = {"Executive Order": "eo", "Memorandum": "memo", "Determination": "determination",
         "Proclamation": "proclamation", "Notice": "notice", "Presidential Order": "order"}
SECONDS = 300
PARSER = 4  # bump to re-read every document after changing text.py


def text_url(doc: dict) -> str:
    return f"https://www.govinfo.gov/content/pkg/FR-{doc['publication_date']}/html/{doc['document_number']}.htm"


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
    older = {r["id"]: r for r in previous}  # shown until the text can be re-read
    docs = [d for d in listing(since) if d.get("publication_date")]
    failures: List[str] = []
    waiting: List[str] = []
    deadline = time.monotonic() + SECONDS

    def one(doc: dict):
        if doc["document_number"] in done:
            row = dict(done[doc["document_number"]])
            row["notes"] = text.clip(doc.get("disposition_notes"), 300)  # later amendments show up here
            return row
        if time.monotonic() > deadline:
            waiting.append(doc["document_number"])
            return older.get(doc["document_number"])
        try:
            body = text.fr_text(web.get(text_url(doc), timeout=20, retries=1).decode("utf-8", "replace"))
            if len(body) < 400 or not re.search(r"presiden|proclaim", body, re.I):
                raise ValueError("not a presidential document text")
            return analyse(doc, body)
        except Exception as exc:  # noqa: BLE001 -- one unreadable text must not drop the rest
            failures.append(f"{doc['document_number']}: {type(exc).__name__} {str(exc)[:60]}")
            return older.get(doc["document_number"])

    with ThreadPoolExecutor(4) as pool:
        rows = [r for r in pool.map(one, docs) if r]
    return {"rows": rows, "failures": failures[:20], "failed": len(failures), "waiting": len(waiting), "listed": len(docs)}
