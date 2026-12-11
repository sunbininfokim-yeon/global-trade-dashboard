#!/usr/bin/env python3
"""Monthly steel statistics from national associations: Japan (JISF) and Brazil (Aço Brasil).

Both publish an Excel 97 (.xls) workbook each month:
  JISF        https://www.jisf.or.jp/en/statistics/production/documents/production_monthly.xls
              (fixed URL, overwritten with the newest month)
  Aço Brasil  https://www.acobrasil.org.br/site/estatistica-mensal/  -> Performance-Mensal_YYYY.MM.xls

    python3 scripts/steel_assoc/build.py --dump        # print each sheet's first rows (structure)
    python3 scripts/steel_assoc/build.py               # write steel_assoc_v1.json

Needs xlrd (pip install xlrd) for .xls.
"""
from __future__ import annotations

import argparse
import io
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "New for anti" / "public" / "data" / "steel_assoc_v1.json"
UA = "ChokeMonitor-SteelAssoc/1.0 (+research; public statistics only)"
JISF_URL = "https://www.jisf.or.jp/en/statistics/production/documents/production_monthly.xls"
ACO_PAGE = "https://www.acobrasil.org.br/site/estatistica-mensal/"
ACO_XLS = re.compile(r"https://(?:www\.)?acobrasil\.org\.br/site/wp-content/uploads/\d{4}/\d{2}/Performance-Mensal_(\d{4})\.(\d{2})\.xls")


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def sheets(raw: bytes) -> Dict[str, List[List]]:
    import xlrd  # type: ignore
    book = xlrd.open_workbook(file_contents=raw)
    return {s.name: [s.row_values(i) for i in range(s.nrows)] for s in book.sheets()}


def aco_url() -> Optional[str]:
    page = fetch(ACO_PAGE).decode("utf-8", "replace")
    found = sorted(set(m.group(0) for m in ACO_XLS.finditer(page)))
    return found[-1] if found else None


def dump() -> None:
    for name, url in (("JISF", JISF_URL), ("AcoBrasil", aco_url())):
        print(f"===== {name} {url}")
        if not url:
            continue
        for sheet, rows in sheets(fetch(url)).items():
            print(f"--- sheet {sheet!r} rows={len(rows)}")
            for i, row in enumerate(rows[:45]):
                cells = [str(c).strip() for c in row]
                if any(cells):
                    print(f"{i:>3} | " + " | ".join(c[:28] for c in cells[:16]))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    if a.dump:
        dump()
        return 0
    raise SystemExit("parser not written yet")


if __name__ == "__main__":
    raise SystemExit(main())
