#!/usr/bin/env python3
"""Refresh public/data/deposit_credit_v1.json from KOFIA statistics.

Source order: 공공데이터포털 오픈API (DATA_GO_KR_SERVICE_KEY), then FreeSIS directly.

The file had been assembled by hand, which is why it carried history_n=65 but
no history array: the UI could show today's deposit/credit levels but had
nothing to draw the credit overlay line against. fetch_freesis_funding_credit
already returns the daily series, so publishing is just writing what it gives
back, with schema/ui_ko carried over from the existing file.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from fetch_freesis_credit import fetch_datagokr_funding_credit, fetch_freesis_funding_credit

OUTPUT = Path(__file__).resolve().parents[2] / "public" / "data" / "deposit_credit_v1.json"


def main() -> int:
    # data.go.kr first (FreeSIS refuses GitHub runners since 2026-11-27), then
    # FreeSIS directly; a failure of both keeps the previous file.
    payload = {"quality": "missing", "note_ko": "no source tried"}
    key = os.environ.get("DATA_GO_KR_SERVICE_KEY", "").strip()
    if key:
        try:
            payload = fetch_datagokr_funding_credit(key)
        except Exception as exc:  # noqa: BLE001
            print(f"data.go.kr failed: {type(exc).__name__}: {str(exc)[:200]}")
    if payload.get("quality") != "observed":
        try:
            payload = fetch_freesis_funding_credit()
        except Exception as exc:  # noqa: BLE001
            print(f"FreeSIS failed: {type(exc).__name__}: {str(exc)[:200]}")
    if payload.get("quality") != "observed":
        print(f"refusing to publish: {payload.get('note_ko')}")
        return 1

    existing = {}
    if OUTPUT.exists():
        existing = json.loads(OUTPUT.read_text(encoding="utf-8"))

    doc = {
        "schema": existing.get("schema", "deposit_credit_v1"),
        "as_of": payload["as_of"],
        "deposit_credit": payload,
        "ui_ko": existing.get("ui_ko", ""),
    }
    OUTPUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT} (as_of {payload['as_of']}, {payload['history_n']} days)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
