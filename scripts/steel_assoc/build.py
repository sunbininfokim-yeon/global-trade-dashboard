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


# ---- JISF ---------------------------------------------------------------
# Sheets 'Iron & Steel' and 'Steel Products': label column(s), then Volume,
# MoM (% of last month), YoY (% of a year ago), last month's volume, YTD...
# Units: thousand metric tons. Ratios are published as 106.5 = +6.5%.
JISF_ROWS = {
    "Crude Steel Production": "crude_steel", "(Electric arc furnace)": "eaf", "Pig Iron Production": "pig_iron",
    "Heavy plate": "heavy_plate", "Hot-rolled wide strip": "hr_wide_strip", "Cold-rolled wide strip": "cr_wide_strip",
    "Galvanized sheets": "galvanized", "Tin plate": "tinplate", "Welded pipes & tubes": "welded_pipe",
    "Seamless pipes & tubes": "seamless_pipe", "Wide flange beams": "h_beams", "Light": "bars_light",
}
JISF_LABEL_KO = {"crude_steel": "조강", "eaf": "전기로 조강", "pig_iron": "선철", "heavy_plate": "후판", "hr_wide_strip": "열연 광폭대강",
                 "cr_wide_strip": "냉연 광폭대강", "galvanized": "아연도금강판", "tinplate": "석도강판", "welded_pipe": "용접강관",
                 "seamless_pipe": "무계목강관", "h_beams": "H형강", "bars_light": "소형봉강(철근 등)"}
MONTHS_EN = {m: i for i, m in enumerate(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], 1)}


def _num(v) -> Optional[float]:
    try:
        return float(v) if str(v).strip() not in ("", "-", "…") else None
    except ValueError:
        return None


def parse_jisf(book: Dict[str, List[List]]) -> Dict:
    month = None
    rows: Dict[str, Dict] = {}
    for sheet in book.values():
        for r in sheet[:3]:
            for c in r:
                m = re.fullmatch(r"([A-Z][a-z]{2})-(\d{4})", str(c).strip())
                if m and not month:
                    month = f"{m.group(2)}-{MONTHS_EN[m.group(1)]:02d}"
        for r in sheet:
            labels = [str(c).strip() for c in r[:2]]
            key = next((JISF_ROWS[l] for l in labels[::-1] if l in JISF_ROWS), None)
            if not key or key in rows:
                continue
            nums = [i for i, c in enumerate(r) if _num(c) is not None]
            if len(nums) < 3:
                continue
            i = nums[0]
            vol, mom, yoy = _num(r[i]), _num(r[i + 1]), _num(r[i + 2])
            ytd = _num(r[i + 4]) if len(r) > i + 4 else None
            ytd_r = _num(r[i + 5]) if len(r) > i + 5 else None
            rows[key] = {"label_ko": JISF_LABEL_KO[key], "kt": vol,
                         "mom_pct": round(mom - 100, 1) if mom is not None else None,
                         "yoy_pct": round(yoy - 100, 1) if yoy is not None else None,
                         "ytd_kt": ytd, "ytd_yoy_pct": round(ytd_r - 100, 1) if ytd_r is not None else None}
    if not month or "crude_steel" not in rows:
        raise ValueError("JISF workbook layout changed")
    return {"month": month, "rows": rows}


# ---- Aço Brasil -----------------------------------------------------------
# One wide sheet: row "Especificação" with years (merged over 12 months), next
# row month names, then labelled rows under section headings, from 2013 to the
# latest month. Units: thousand tonnes (and US$ million on the value rows).
ACO_SECTIONS = {"Produção": "production", "Vendas Internas": "domestic_sales", "Vendas Externas": "foreign_sales",
                "Exportações": "exports", "Importações": "imports", "Consumo Aparente": "apparent_consumption"}
ACO_ROWS = {"Aço Bruto": "crude_steel", "Laminados": "rolled", "Planos": "flat", "Longos": "long",
            "Placas": "slabs", "Total (Mil t": "total_kt", "(US$": "total_usd_m"}
ACO_KEEP = {("production", "crude_steel"), ("production", "flat"), ("production", "long"), ("production", "slabs"),
            ("exports", "total_kt"), ("exports", "total_usd_m"), ("exports", "slabs"), ("imports", "total_kt"),
            ("imports", "flat"), ("imports", "long"), ("domestic_sales", "rolled"), ("apparent_consumption", "rolled")}


def parse_aco(book: Dict[str, List[List]], months: int = 13) -> Dict:
    rows = next(iter(book.values()))
    head = next(i for i, r in enumerate(rows) if str(r[0]).startswith("Especifica"))
    years, cols, year = rows[head], [], None
    for j in range(1, len(years)):
        y = str(years[j]).strip().split(".")[0]
        if re.fullmatch(r"\d{4}", y):
            year, k = int(y), 0
        if year is None:
            continue
        if str(rows[head + 1][j]).strip():
            k += 1
            cols.append((j, f"{year}-{k:02d}"))
    section, series = None, {}
    for r in rows[head + 2:]:
        label = str(r[0]).strip()
        sec = next((v for k, v in ACO_SECTIONS.items() if label.startswith(k)), None)
        if sec:
            section = sec
            if sec in ("domestic_sales", "foreign_sales"):
                pass  # the heading row itself is the total; rows below are its parts
        key = next((v for k, v in ACO_ROWS.items() if label.startswith(k)), None)
        if section and key and (section, key) in ACO_KEEP and f"{section}.{key}" not in series:
            pts = [{"month": m, "value": _num(r[j])} for j, m in cols if j < len(r) and _num(r[j]) is not None]
            if pts:
                series[f"{section}.{key}"] = pts[-months:]
    if "production.crude_steel" not in series:
        raise ValueError("Aço Brasil workbook layout changed")
    latest = series["production.crude_steel"][-1]["month"]
    return {"month": latest, "series": series}


def build(previous: Optional[Dict]) -> Dict:
    out = {"schema_version": 1, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "errors": []}
    try:
        jp = parse_jisf(sheets(fetch(JISF_URL)))
        # The file holds one month; keep the months seen before.
        hist = {h["month"]: h for h in ((previous or {}).get("japan") or {}).get("history", [])}
        hist[jp["month"]] = jp
        out["japan"] = {"source": "The Japan Iron and Steel Federation (JISF) monthly production", "url": JISF_URL,
                        "unit": "천 t", "latest": jp, "history": sorted(hist.values(), key=lambda h: h["month"])[-24:]}
    except Exception as e:
        out["errors"].append({"source": "jisf", "error": str(e)[:200]})
        if (previous or {}).get("japan"):
            out["japan"] = previous["japan"]
    try:
        url = aco_url()
        if not url:
            raise ValueError("no Performance-Mensal workbook on the statistics page")
        out["brazil"] = {"source": "Instituto Aço Brasil, Performance Mensal", "url": url, "page": ACO_PAGE,
                         "unit": "천 t (수출액은 백만 달러)", **parse_aco(sheets(fetch(url)))}
    except Exception as e:
        out["errors"].append({"source": "aco_brasil", "error": str(e)[:200]})
        if (previous or {}).get("brazil"):
            out["brazil"] = previous["brazil"]
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    if a.dump:
        dump()
        return 0
    try:
        previous = json.loads(Path(a.out).read_text())
    except (OSError, ValueError):
        previous = None
    doc = build(previous)
    if "japan" not in doc and "brazil" not in doc:
        raise SystemExit(f"nothing read: {doc['errors']}")
    tmp = Path(a.out + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    tmp.replace(a.out)
    if "japan" in doc:
        print("japan", doc["japan"]["latest"]["month"], doc["japan"]["latest"]["rows"]["crude_steel"])
    if "brazil" in doc:
        print("brazil", doc["brazil"]["month"], {k: v[-1] for k, v in doc["brazil"]["series"].items()})
    print("errors", doc["errors"])
    return 1 if doc["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
