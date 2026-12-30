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
    s = re.sub(r"^([ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩⅪⅫ]+|[IVXl]+\.|\(?\d+\)|\d+\.|[가-하]\.|[①-⑳])\.?", "", s)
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


# ---------------------------------------------------------------- 주주·특수관계자 (감사보고서 주석)
# 외감 비상장사는 대량보유 보고·사업보고서가 없어, 지분 구조는 감사보고서 주석에만 있다:
#   일반사항 '주요 주주현황' 표 (주주명 · 보유주식수 · 지분율, 당기/전기)
#   특수관계자 주석 '지배·종속 관계' (지배회사, 종속회사와 지분율) 과 거래표의 '관계회사' 행.

def _plain(doc: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", doc or ""))


def _name(raw: str) -> str:
    toks = raw.strip().split(" ")
    # '호 동 철' 처럼 한 글자씩 띄운 한글 이름은 붙인다
    if len(toks) > 1 and all(len(t) == 1 for t in toks):
        return "".join(toks)
    return raw.strip()


_HOLDER_ROW = re.compile(r"([가-힣A-Za-z㈜()][가-힣A-Za-z㈜().,&' -]*?)\s+([\d,]{3,})\s+(\d{1,3}(?:\.\d+)?)(?:\s+[\d,]{3,}\s+\d{1,3}(?:\.\d+)?)?(?=\s|$)")


def _holder_table(doc: str) -> list[tuple[str, float | None, float]]:
    """'주주명(주주) | 주식수 | 지분율' 표. 형식이 회사마다 달라 지분율 합이 100% 안팎일 때만 받는다."""
    from .industry_kpi import _num, _tables
    for rows, _, _ in _tables(doc):
        head = "|".join(re.sub(r"\s+", "", c) for r in rows[:2] for c in r)
        if not re.search(r"(?:^|\|)(?:주요)?주주(?:명|의?성명)?(?:\||$)", head) or "지분율" not in head and "지분비율" not in head:
            continue
        out = []
        for row in rows[1:]:
            cells = [re.sub(r"\s+", " ", c).strip() for c in row]
            name = next((c for c in cells if c and _num(re.sub(r"[주좌]$", "", c)) is None and not re.fullmatch(r"보통주|우선주|지분율.*|[-–—]|.*주식수.*", c)), "")
            key = re.sub(r"\s+", "", name)
            if not name or re.fullmatch(r"(?:합|총|소)?계", key):
                continue
            nums = [(v, c) for c in cells for v in [_num(re.sub(r"(?<=\d)\s*[주좌]$", "", c))] if v is not None]
            i = next((i for i, (v, c) in enumerate(nums) if 0 < v <= 100 and (i or "%" in c)), None)
            if i is not None:
                out.append((re.sub(r"\s*\(\*\d*\)", "", name), nums[0][0] if i else None, nums[i][0] / 100))
        if out and 0.97 <= sum(x[2] for x in out) <= 1.01:
            return out
    return []


def audit_shareholders(doc: str, entity: str = "") -> list[dict]:
    """'주주명 … 합 계' 표의 당기 열. entity(회사 자신) 이름 행은 자기주식으로 표시한다."""
    t = _plain(doc)
    self_key = re.sub(r"㈜|\(주\)|주식회사|\s", "", entity)

    def kind_of(name):
        key = re.sub(r"㈜|\(주\)|주식회사|\s", "", name)
        return "treasury" if key == "자기주식" or self_key and key == self_key else "rest" if re.fullmatch(r"기타|기타주주|소액주주", key) else "holder"

    table = _holder_table(doc)
    if table:
        return [{"name": n, "shares": s, "ratio": round(p, 6), "kind": kind_of(n)} for n, s, p in table]
    m = re.search(r"주주명\s.*?지분율\s*\(%\)(?:\s*보유주식수\s*\(주\)\s*지분율\s*\(%\))?", t)
    if not m:
        return []
    end = re.search(r"합\s*계", t[m.end(): m.end() + 3000])
    body = t[m.end(): m.end() + (end.start() if end else 1500)]
    out = []
    for nm, sh, pct in _HOLDER_ROW.findall(body):
        name = _name(nm)
        ratio = float(pct) / 100
        if not (0 < ratio <= 1):
            continue
        out.append({"name": name, "shares": number(sh), "ratio": round(ratio, 6), "kind": kind_of(name)})
    return out


def audit_related(doc: str) -> dict:
    """특수관계자 주석: 지배회사, 종속회사(지분율), 관계회사 이름."""
    t = _plain(doc)
    parent = None
    pm = re.search(r"지배(?:회사|기업)는\s*([^,.\s][^,.]{0,40}?)(?:이며|입니다|이고)", t)
    if pm and not re.search(r"없", pm.group(1)):
        parent = pm.group(1).strip()
    subs = []
    sm = re.search(r"종속(?:회사|기업)는\s*다음과\s*같습니다\.?\s*회사명\s*지분율\s*\(%\)\s*(?:당\s*기\s*전\s*기)?", t)
    if sm:
        body = t[sm.end(): sm.end() + 2000]
        body = re.split(r"\(\*\d\)\s*당사|\(2\)\s*특수", body)[0]
        for nm, r1 in re.findall(r"([가-힣A-Za-z㈜(][가-힣A-Za-z㈜().,& -]*?)(?:\(\*\d\))?\s+(\d{1,3}\.\d+)(?:\s+\d{1,3}\.\d+)?", body):
            subs.append({"name": nm.strip(), "ratio": round(float(r1) / 100, 6)})
    assoc = []
    for nm in re.findall(r"관계(?:회사|기업)\s+((?:㈜|\(주\))?[가-힣A-Za-z][가-힣A-Za-z㈜() ]{1,30}?)\s+[\d,(-]", t):
        nm = nm.strip()
        if nm not in assoc and not re.search(r"합\s*계|구분|회사명", nm):
            assoc.append(nm)
    return {"parent": parent, "subsidiaries": subs, "associates": assoc[:20]}
