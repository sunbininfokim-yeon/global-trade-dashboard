"""감사보고서 본문 재무제표 → 핵심 계정 (비상장 계열사용).

An unlisted affiliate (비알코리아, 에스피씨㈜ ...) files no 사업보고서 and no
XBRL; its only public numbers are the statements inside its 감사보고서. Those
are HTML tables in OpenDART document.xml, written under 일반기업회계기준
(K-GAAP: '당좌자산', 'Ⅰ. 매출액', '(1) 제품매출액') or K-IFRS.

The statements are recognised by their account vocabulary, not by position
or title: a table holding 자산총계 / 부채총계 is the 재무상태표, one holding
매출액·영업이익·당기순이익 the 손익계산서, 영업활동 현금흐름 the 현금흐름표.
The first such table wins (the statements precede the notes).

Value columns: after the label (and a 주석 column if the header has one), the
remaining cells split into 당기 | 전기 halves. K-GAAP puts sub-items in the
left column of a half and totals in the right, so each half takes whichever
cell is filled.
"""
from __future__ import annotations

import re

from .regulatory_capital import number, unit_scale
from .subsidiaries import report_tables

ACCOUNTS = [  # (key, statement, regex on the label with spaces, numbering and notes removed)
    ("revenue", "IS", r"^(매출액|매출|영업수익|수익\(매출액\)|매출및지분법손익|수익)$"),
    ("cogs", "IS", r"^(매출원가|영업비용)$"),
    ("gross_profit", "IS", r"^매출총(이익|손실|손익)"),
    ("sga", "IS", r"^판매비(와|및)관리비"),
    ("op", "IS", r"^영업(이익|손실|손익)"),
    ("pretax", "IS", r"^법인세(비용)?차감전"),
    ("net_income", "IS", r"^당기순(이익|손실|손익)"),
    ("assets", "BS", r"^자산총계$"),
    ("current_assets", "BS", r"^유동자산$"),
    ("cash", "BS", r"^현금(및|과)현금성자산$"),
    ("liabilities", "BS", r"^부채총계$"),
    ("current_liabilities", "BS", r"^유동부채$"),
    ("short_borrowings", "BS", r"^단기차입금$"),
    ("current_ltd", "BS", r"^유동성장기(부채|차입금)$"),
    ("long_borrowings", "BS", r"^장기차입금$"),
    ("bonds", "BS", r"^사채$"),
    ("equity", "BS", r"^자본총계$"),
    ("cfo", "CF", r"^영업활동(으로인한|으로부터의)?(순)?현금흐름"),
    ("capex_ppe", "CF", r"^유형자산의?취득$"),
]
EXPENSES = ("cogs", "sga", "capex_ppe")  # magnitudes; gross_profit = revenue - cogs
NEEDED = {"BS": {"assets", "liabilities"}, "IS": {"net_income"}, "CF": {"cfo"}}


def _label(cell: str) -> str:
    s = (cell or "").replace(" ", "").replace("\xa0", "")
    s = re.sub(r"^([ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩⅪⅫ]+|[IVX]+\.|\(?\d+\)|\d+\.|[가-하]\.|[①-⑳])\.?", "", s)
    s = re.sub(r"\((주석?|註)[\d,~\s.주]*\)|\(\*\d*\)|\*\d*$", "", s)
    return s.strip(".:")


def _account(label: str):
    for key, sj, rx in ACCOUNTS:
        if re.search(rx, label):
            return key, sj
    return None, None


def _values(row: list[str], note_at: int | None) -> tuple[float | None, float | None]:
    """(당기, 전기) of a statement row. The 주석 column ('21,27,32') is dropped by
    its header position -- read as a number it would pass for an amount."""
    cells = list(row)
    if note_at is not None and len(cells) > note_at:
        note = cells[note_at].replace(" ", "")
        if not note or re.fullmatch(r"\d{1,2}(\.\d{1,2})?([,~\-]\d{1,2}(\.\d{1,2})?)*", note):
            cells.pop(note_at)
    cells = cells[1:]
    if len(cells) < 2:
        return (number(cells[0]) if cells else None), None
    half = len(cells) // 2 if len(cells) % 2 == 0 else 1
    cur = next((number(c) for c in cells[:half] if number(c) is not None), None)
    pri = next((number(c) for c in cells[half:half * 2] if number(c) is not None), None)
    return cur, pri


def statements(doc: str) -> dict | None:
    found: dict[str, dict] = {}
    for t in report_tables(doc):
        rows = [r for r in t["rows"] if any(c for c in r)]
        if len(rows) < 4:
            continue
        unit_rows = [r for r in rows[:3] if len(r) == 1 and "단위" in r[0]]
        scale = (unit_scale(" ".join(r[0] for r in unit_rows)) if unit_rows else None) or unit_scale(t["before"][-200:])
        note_at = None
        for r in rows[:3]:
            flat = [c.replace(" ", "") for c in r]
            if "주석" in flat:
                note_at = flat.index("주석")
                break
        got: dict[str, dict] = {}
        for r in rows:
            if len(r) < 2:
                continue
            key, sj = _account(_label(r[0]))
            if not key:
                continue
            cur, pri = _values(r, note_at)
            if cur is None and pri is None:
                continue
            lab = _label(r[0])
            # K-GAAP writes a loss as a positive number under a '손실' label
            # ('당기순손실 11,253,370'); '영업이익(손실)' keeps the sign in the number
            if "손실" in lab and not re.search(r"이익|손익", lab):
                cur, pri = (-abs(cur) if cur is not None else None), (-abs(pri) if pri is not None else None)
            slot = got.setdefault(sj, {"current": {}, "prior": {}})
            slot["current"].setdefault(key, cur)
            slot["prior"].setdefault(key, pri)
        for sj, slot in got.items():
            for per in ("current", "prior"):           # K-IFRS filers print costs in parentheses
                for k in EXPENSES:
                    if slot[per].get(k) is not None:
                        slot[per][k] = abs(slot[per][k])
            if sj in found or not NEEDED[sj] <= set(k for k, v in slot["current"].items() if v is not None):
                continue
            if scale is None:
                continue
            for per in ("current", "prior"):
                slot[per] = {k: v * scale for k, v in slot[per].items() if v is not None}
            slot["scale"] = scale
            found[sj] = slot
        if len(found) == 3:
            break
    if "BS" not in found and "IS" not in found:
        return None
    out = {"current": {}, "prior": {}, "statements": sorted(found)}
    for sj in ("BS", "IS", "CF"):
        for per in ("current", "prior"):
            out[per].update((found.get(sj) or {}).get(per, {}))
    text = re.sub(r"<[^>]+>", " ", doc[:200000])
    ifrs, kgaap = len(re.findall(r"한국채택국제회계기준", text)), len(re.findall(r"일반기업회계기준", text))
    out["gaap"] = None if not (ifrs or kgaap) else "K-GAAP" if kgaap >= ifrs else "K-IFRS"
    # the latest '... 현재 / 로 종료' date on the cover is the 당기 end (the 전기 one is earlier)
    dates = [f"{y}-{int(mo):02d}-{int(d):02d}" for y, mo, d in
             re.findall(r"(20\d{2})\s*[년.]\s*(\d{1,2})\s*[월.]\s*(\d{1,2})\s*일?\s*(?:현재|로\s*종료|까지)", text[:60000])]
    # the 당기 end is the date the cover repeats most (BS '현재', IS/CF '로 종료'); max() alone
    # picked a note's '2026년 12월 31일로 종료되는 회계연도의 비교정보' (IFRS 18 안내, 신송산업 FY2025)
    out["period_end"] = max(set(dates), key=lambda x: (dates.count(x), x)) if dates else None
    c = out["current"]
    if c.get("revenue") and c.get("op") is not None:
        c["op_margin"] = c["op"] / c["revenue"]
    if c.get("liabilities") is not None and c.get("equity"):
        c["debt_to_equity"] = c["liabilities"] / c["equity"]
    debt = [c.get(k) for k in ("short_borrowings", "current_ltd", "long_borrowings", "bonds") if c.get(k) is not None]
    if debt:
        c["borrowings"] = sum(debt)
    return out
