"""자회사별 실적: 연결재무제표 주석의 '종속기업 요약재무정보' 표.

A holding company's segment note often lumps its non-core subsidiaries into
one 기타부문 (한일홀딩스 FY2025: 기타 8,185억 = 한일인터내셔널 + 서울랜드 +
한일산업 + ...). The consolidated notes carry, for every consolidated
subsidiary, its own 자산·부채·자본·매출·당기순손익 -- the subsidiary's
stand-alone figures, BEFORE intra-group eliminations, so they do not add up
to the consolidated statement and the output says so.

The same note's 종속기업 현황 table gives 지분율 and 주요 영업활동; both are
attached when the names match.

Source: the FY 사업보고서 body (OpenDART document.xml, or the DART viewer HTML:
both use <TABLE>/<TR>/<TH>/<TD>).
"""
from __future__ import annotations

import html
import re

from .regulatory_capital import number, unit_scale

COLS = [  # (key, regex on the header / row label with spaces removed)
    ("assets", r"^(자산(총계|계|합계)?|총자산)$"),
    ("liabilities", r"^(부채(총계|계|합계)?|총부채)$"),
    ("equity", r"^(자본(총계|계|합계)?|총자본|순자산)$"),
    ("revenue", r"^(매출(액|수익)?|수익|영업수익)(\(.*\))?$"),
    ("op", r"^영업(손익|이익|손실)"),
    ("net_income", r"^(당기)?순(손익|이익|손실)|^당기순"),
    ("comprehensive_income", r"총포괄"),
]
NAME_HEAD = re.compile(r"(기업|회사|종속기업|법인)\s*명|^구\s*분$|^종속기업$|^회사$")
CAPTION = re.compile(r"종속기업.{0,20}요약\s*(재무|경영|손익)|요약\s*재무.{0,30}종속기업|종속기업.{0,10}재무\s*(정보|현황)")
COUNTRY = re.compile(r"대한민국|한국|미국|중국|일본|베트남|싱가포르|인도네시아|인도|홍콩|대만|태국|말레이시아|필리핀|독일|영국|프랑스|네덜란드|캐나다|멕시코|브라질|호주|폴란드|헝가리|체코|튀르키예|터키|러시아|아랍에미리트|사우디아라비아|룩셈부르크|스페인|이탈리아|스웨덴|칠레|페루|아르헨티나|미얀마|캄보디아|몽골|우즈베키스탄|카자흐스탄|케이만|버뮤다|.{1,8}\(.*\)")
OWNERSHIP_CAPTION = re.compile(r"종속기업\s*(현황|의\s*현황)|연결대상\s*종속기업")


def _text(fragment: str) -> str:
    t = html.unescape(re.sub(r"<[^>]+>", " ", fragment)).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t).strip()


def report_tables(doc: str):
    """Innermost tables only: the DART viewer wraps a whole section in an outer
    table, so a non-greedy <TABLE>..</TABLE> would start at the wrapper."""
    for m in re.finditer(r"<TABLE[^>]*>((?:(?!<TABLE).)*?)</TABLE>", doc, re.S | re.I):
        rows = []
        for tr in re.findall(r"<TR[^>]*>(.*?)</TR>", m.group(1), re.S | re.I):
            cells = [_text(c) for c in re.findall(r"<T[DHEU][^>]*>(.*?)</T[DHEU]>", tr, re.S | re.I)]
            if cells:
                rows.append(cells)
        yield {"start": m.start(), "end": m.end(), "rows": rows,
               "before": _text(doc[max(0, m.start() - 800):m.start()])[-300:]}


def _clean_name(cell: str) -> str:
    s = re.sub(r"\((주|註)\s*\d+(\s*,\s*\d+)*\)|\(\*\d*\)|\*\d*", "", cell or "")
    s = re.sub(r"㈜|\(주\)|주식회사", "", s)
    s = re.sub(r"\(구[,.]?\s*[^)]*\)", "", s)
    s = re.sub(r"^[)\]\s,.]+|[(\[\s,.]+$", "", s)   # filer typos: "㈜)크래머리"
    return re.sub(r"\s+", " ", s).strip()


def _key(name: str) -> str:
    return re.sub(r"[\s.,·()]", "", _clean_name(name)).lower()


def _columns(header_rows: list[list[str]], width: int) -> list[str | None] | None:
    """Column keys for a table whose data rows are `width` cells wide (name + numbers).
    The bottom header row carries the measure names when the top row groups
    them under 당기말 / 당기 (rowspan on the name column)."""
    for row in reversed(header_rows):
        cells = [c.replace(" ", "") for c in row]
        if len(cells) == width:
            cells = cells[1:]
        elif len(cells) != width - 1:
            continue
        keys = []
        for c in cells:
            keys.append(next((k for k, rx in COLS if re.search(rx, c)), None))
        if sum(k is not None for k in keys) >= 2 and ("revenue" in keys or "net_income" in keys):
            return keys
    return None


LABEL = re.compile(r"(?:[<\[(]\s*|\(\d\)\s*|\d\)\s*|^\s*)(당기|전기)(말)?\s*[>\])]?\s*$")


def _label(before: str) -> str | None:
    """An explicit '<당기말>' / '(2) 전기말' label right before the table."""
    m = LABEL.search(before[-25:])
    return None if not m else ("prior" if m.group(1) == "전기" else "current")


def _measure(label: str) -> str | None:
    c = (label or "").replace(" ", "")
    return next((k for k, rx in COLS if re.search(rx, c)), None)


def _wide(rows: list[list[str]], scale: float) -> dict:
    """Companies as rows: 기업명 | 자산 | 부채 | ... """
    data = [r for r in rows if len(r) >= 3 and sum(number(c) is not None for c in r[1:]) >= 2]
    if not data:
        return {}
    width = max(len(r) for r in data)
    keys = _columns([r for r in rows if r not in data], width)
    if not keys:
        return {}
    items = {}
    for r in data:
        name = _clean_name(r[0])
        if len(r) != width or not name or re.fullmatch(r"(합\s*계|소\s*계|계)", name):
            continue
        for k, c in zip(keys, r[1:]):
            if k and number(c) is not None:
                items.setdefault(name, {})[k] = number(c) * scale
    return items


def _tall(rows: list[list[str]], scale: float) -> dict:
    """Companies as columns: 구분 | ㈜SPC GFS | SAMLIP SINGAPORE | ... ; measures as rows (삼립)."""
    if len(rows) < 2:
        return {}
    head = rows[0]
    names = [_clean_name(c) for c in head[1:]]
    if not names or any(not n or number(n) is not None for n in names):
        return {}
    items = {}
    found = 0
    for r in rows[1:]:
        k = _measure(r[0]) if r else None
        if not k or len(r) != len(head):
            continue
        found += 1
        for n, c in zip(names, r[1:]):
            if number(c) is not None and not re.fullmatch(r"(합\s*계|소\s*계|계)", n):
                items.setdefault(n, {})[k] = number(c) * scale
    return items if found else {}


def summary_tables(doc: str) -> list[dict]:
    """The first 요약재무 group (the consolidated notes come before the separate
    ones) as [{period, rows: {name: {measure: won}}}]. A caption covers the
    tables that follow it closely: 당기말 then 전기말, 재무상태 then 경영성과.
    document.xml drops the '<당기말>' labels the viewer shows, so an
    unlabelled table right after a captioned one is the prior period."""
    out = []
    last_end = None
    scale_seen = None
    prev_period = None
    for t in report_tables(doc):
        before = t["before"]
        captioned = bool(CAPTION.search(before[-200:]))
        follows = last_end is not None and t["start"] - last_end < 1500 and (
            "요약" in before[-120:] or not OWNERSHIP_CAPTION.search(before[-120:]))
        if not (captioned or follows):
            if out and last_end is not None and t["start"] - last_end >= 1500:
                break          # first group done; the 별도 notes repeat it with 관계기업
            continue
        rows = t["rows"]
        # some filers put "(단위: 천원)" as the table's own first row (삼립)
        unit_rows = [r for r in rows if len(r) == 1 and "단위" in r[0]]
        rows = [r for r in rows if r not in unit_rows and any(c for c in r)]
        scale = unit_scale(" ".join(r[0] for r in unit_rows)) if unit_rows else None
        scale = scale or unit_scale(before) or scale_seen
        if scale is None:
            continue
        items = _wide(rows, scale) or _tall(rows, scale)
        if not items:
            continue
        label = _label(before)
        if label:
            period = label
        elif re.search(r"다음과\s*같습니다\.?\s*$", before) or prev_period is None:
            period = "current"
        else:
            period = "prior" if prev_period == "current" else "current"
        scale_seen, prev_period = scale, period
        out.append({"period": period, "scale": scale, "rows": items, "start": t["start"]})
        last_end = t["end"]
    return out


def ownership_table(doc: str) -> dict:
    """name key -> {ownership, business} from the 종속기업 현황 table."""
    res = {}
    for t in report_tables(doc):
        rows = t["rows"]
        if not rows or not OWNERSHIP_CAPTION.search(t["before"]):
            continue
        head = " ".join(" ".join(r) for r in rows[:2])
        if "지분" not in head:
            continue
        hdr = [c.replace(" ", "") for c in rows[0]]
        biz_col = next((i for i, c in enumerate(hdr) if re.search(r"영업|업종|사업", c)), None)
        # header cells span several data columns (당기말 = 소유·유효 지분율), so
        # count the 업종 column from the right
        biz_from_end = len(hdr) - 1 - biz_col if biz_col is not None else None
        prev_biz = None
        for r in rows[1:]:
            if len(r) < 3 or not r[0] or number(r[0]) is not None:
                continue
            pct = next((number(c) for c in r[1:] if number(c) is not None and 0 < number(c) <= 100), None)
            if pct is None:
                continue
            key = _key(r[0])
            if key and key not in res:
                biz = r[-1 - biz_from_end] if biz_from_end is not None and biz_from_end < len(r) - 1 else None
                biz = biz if biz and number(biz) is None and not COUNTRY.fullmatch(biz) else None
                if biz is None and biz_col is not None:   # 업종 left of 소재지 (삼립): first non-country text
                    texts = [c for c in r[1:] if c and number(c) is None and not COUNTRY.fullmatch(c)
                             and not re.fullmatch(r"\d{1,2}\s*월|-", c)]
                    biz = texts[0] if texts else None
                if biz is None:   # 업종 is usually the last text cell
                    texts = [c for c in r[1:] if c and number(c) is None and not re.fullmatch(r"\d{1,2}월|[가-힣]{2,4}", c or "")]
                    biz = texts[-1] if texts else None
                if biz and re.fullmatch(r"[〃\"″'']+|상동|동일", biz.strip()):
                    biz = prev_biz          # ditto mark (현대차)
                if biz and (biz.strip() in ("-", "") or re.search(r"㈜|\(주\)|주식회사|Inc\b|Ltd|Co\.|Corp|LLC|GmbH|B\.V|S\.A", biz)):
                    biz = None              # a 지배기업 / 투자회사 column, not the business
                prev_biz = biz or prev_biz
                res[key] = {"ownership": pct / 100, "business": biz}
        if res:
            break
    return res


def _merge(tables: list[dict], period: str) -> dict:
    merged = {}
    for t in tables:
        if t["period"] != period:
            continue
        for name, vals in t["rows"].items():
            key = _key(name)
            slot = merged.setdefault(key, {"name": name, "vals": {}})
            for k, v in vals.items():
                slot["vals"].setdefault(k, v)
    return {slot["name"]: slot["vals"] for slot in merged.values()}


def subsidiaries(doc: str, *, period_end: str, receipt: str | None = None,
                 consolidated_revenue: float | None = None) -> dict | None:
    tables = summary_tables(doc)
    cur = _merge(tables, "current")
    if not cur or not any("revenue" in v or "net_income" in v for v in cur.values()):
        return None
    prior_by = {_key(n): v for n, v in _merge(tables, "prior").items()}
    own = ownership_table(doc)
    rows = []
    for name, r in cur.items():
        k = _key(name)
        p = prior_by.get(k) or {}
        o = own.get(k) or next((v for kk, v in own.items() if kk.startswith(k) or k.startswith(kk)), {})
        row = {"name": name, **r, "revenue_prior": p.get("revenue"), "net_income_prior": p.get("net_income"),
               "ownership": o.get("ownership"), "business": o.get("business")}
        rev, pr = r.get("revenue"), p.get("revenue")
        row["revenue_yoy"] = (rev / pr - 1) if rev is not None and pr else None
        row["net_margin"] = (r["net_income"] / rev) if r.get("net_income") is not None and rev else None
        row["to_consolidated_revenue"] = (rev / consolidated_revenue) if rev is not None and consolidated_revenue else None
        rows.append(row)
    rows.sort(key=lambda x: -(x.get("revenue") or 0))
    return {"period_end": period_end, "receipt": receipt, "rows": rows, "has_prior": bool(prior_by),
            "consolidated_revenue": consolidated_revenue,
            "basis": "연결재무제표 주석 '종속기업 요약재무정보' — 각 자회사의 별도 기준 수치(내부거래 제거 전). "
                     "합계가 연결 매출과 맞지 않는 것이 정상입니다."}


# --------------------------------------------------------------------------- 기업집단 (계열회사 현황)


def group_from_report(doc: str) -> dict | None:
    """IX. 계열회사 등에 관한 사항: the 기업집단 name the filer itself states
    (공정거래법 기업집단, e.g. 'SPC그룹', '한일홀딩스') and the 상세표-2 member
    list (기업명, 상장여부, 법인등록번호). This is what group search keys on --
    not a company-name substring ('SPC' alone matches dozens of 유동화 SPCs)."""
    name = listed = unlisted = None
    members = []
    for t in report_tables(doc):
        rows = t["rows"]
        head = " ".join(" ".join(r) for r in rows[:2]).replace(" ", "")
        if name is None and "기업집단의명칭" in head:
            for r in rows[1:]:
                nums = [number(c) for c in r[1:]]
                if r and r[0] and number(r[0]) is None and len(nums) >= 3 and all(n is not None for n in nums[:3]):
                    name, listed, unlisted = r[0].strip(), int(nums[0]), int(nums[1])
                    break
        elif not members and "법인등록번호" in head and "기업명" in head:
            status = None
            for r in rows[1:]:
                cells = [c for c in r if c and c != "-"]
                if not cells:
                    continue
                if re.fullmatch(r"상장|비상장|코스닥|유가증권|코넥스", cells[0]):
                    status = cells[0]
                    cells = cells[1:]
                    if cells and number(cells[0]) is not None:
                        cells = cells[1:]
                jur = cells[-1].replace(" ", "") if cells else ""
                has_jur = len(cells) >= 2 and re.fullmatch(r"\d{6}-?\d{7}", jur)
                if has_jur or (len(cells) == 1 and number(cells[0]) is None and not re.search(r"^\(?주\d|^※|합\s*계", cells[0])):
                    members.append({"name": _clean_name(cells[0]), "listed": status in ("상장", "코스닥", "유가증권", "코넥스"),
                                    "jurir_no": jur.replace("-", "") if has_jur else None})
        if name and members:
            break
    if not name:
        return None
    return {"name": name, "listed": listed, "unlisted": unlisted, "members": members}
