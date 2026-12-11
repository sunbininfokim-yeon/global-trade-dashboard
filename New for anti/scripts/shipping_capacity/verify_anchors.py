"""Fetch each candidate source for the cascade anchors and check the quoted figure.

CI only (the dev session cannot reach these hosts). Prints a report and writes
generated/anchor_verification.json; it never edits container_cascade.json --
changing an anchor changes the model and is a reviewed decision.

    python verify_anchors.py
"""

from __future__ import annotations

import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = ROOT / "config" / "container_anchor_sources.json"
OUTPUT = ROOT / "generated" / "anchor_verification.json"
CONTEXT = 160


def page_text(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace")
    text = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text))


def check(text: str, patterns: list[str]) -> list[str]:
    hits = []
    lower = text.lower()
    for pattern in patterns:
        start = 0
        while (index := lower.find(pattern.lower(), start)) != -1 and len(hits) < 3:
            hits.append(text[max(0, index - CONTEXT): index + len(pattern) + CONTEXT].strip())
            start = index + len(pattern)
    return hits


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (compatible; anchor-verification/1.0)",
        "Accept": "text/html,application/xhtml+xml,application/pdf",
    })
    with urllib.request.urlopen(request, timeout=45) as response:
        return response.read()


def main() -> int:
    config = json.loads(SOURCES.read_text(encoding="utf-8"))
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "anchors": []}
    for anchor in config["anchors"]:
        rows = []
        for candidate in anchor["candidates"]:
            row = {k: candidate.get(k) for k in ("publisher", "url", "figure", "figure_note")}
            try:
                hits = check(page_text(fetch(candidate["url"])), candidate["patterns"])
                row.update(status="found" if hits else "not_found", excerpts=hits)
            except Exception as exc:  # report and carry on; one dead page is not a failure
                row.update(status="fetch_failed", error=str(exc)[:200])
            rows.append(row)
        report["anchors"].append({"id": anchor["id"], "name_ko": anchor["name_ko"], "current": anchor["current"], "candidates": rows})
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for anchor in report["anchors"]:
        print(f"== {anchor['id']} ({anchor['name_ko']}) current={anchor['current']:,}")
        for row in anchor["candidates"]:
            figure = f"{row['figure']:,}" if isinstance(row.get("figure"), (int, float)) else "-"
            print(f"  [{row['status']}] {row['publisher']} figure={figure}")
            for excerpt in row.get("excerpts", [])[:2]:
                print(f"      … {excerpt} …")
            if row.get("error"):
                print(f"      error: {row['error']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
