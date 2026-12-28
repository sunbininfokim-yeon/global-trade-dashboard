"""산업별 핵심 지표 — 사업보고서 '사업의 내용'·'기타 재무에 관한 사항'의 정해진 표에서 읽는다.

재무제표(XBRL)에는 없는 숫자들이다:
  수주잔고  II-4 '매출 및 수주상황'의 수주상황 표 (합계 줄; 종속회사별 표는 합산)
  가동률    II-3 '원재료 및 생산설비'의 가동률 표 (조선은 작업시간 M/H, 자동차는 대수, 해운은 운항일)
  재고자산  III-8 '기타 재무에 관한 사항'의 재고자산 현황 표 (3개년 합계, 총자산 대비, 회전율, 계정 구성)
  연구개발비 II-6 '연구개발활동'의 연구개발비용 표 (supply_chain.rd_costs)

어떤 지표가 그 회사의 '핵심'인지는 업종코드(KSIC, company.json)로 정하고, 업종코드가 지주회사·기타처럼
사업을 말해 주지 않으면 공시에 실제로 있는 표로 정한다 (수주잔고가 매출 1년치를 넘으면 수주산업 등).
회사 이름으로 정하지 않는다.
"""
from __future__ import annotations

import re

from .supply_chain import _text, fiscal_year_of, rd_costs

VERSION = 7  # 7: 감사보고서 주석(선대·용선 약정·저가법). 6: 회사별(중간지주) 수주, 자동차 가격 매출 가중. 5: 주력 품목 매출·생산능력, 가격 대표값은 첫 사업부문. 4: 물량·수출 비중, 업종 프로필 확장. 3: 2: 가격 추이·신규수주, 3: 주석(추정총계약원가 변경·공사손실충당부채·재고 평가충당금)

# 한 업종의 읽는 법만 바뀌면 그 업종만 다시 읽는다 (VERSION 을 올리면 전체 2,600곳). KSIC 앞자리 → 버전.
SECTOR_VERSION = {"50": 8, "51": 8, "35": 8}  # 8: 선대·기단 구성, 발전(설비용량·발전량·판매단가)


def kpi_version(induty: str | None) -> int:
    code = str(induty or "")
    return max([VERSION] + [v for p, v in SECTOR_VERSION.items() if code.startswith(p)])


_UNITS = {"원": 1, "천원": 1e3, "백만원": 1e6, "십억원": 1e9, "억원": 1e8}
_FX_UNITS = {"천달러": ("USD", 1e3), "백만달러": ("USD", 1e6), "천US$": ("USD", 1e3), "백만US$": ("USD", 1e6),
             "USD천": ("USD", 1e3), "USD백만": ("USD", 1e6), "백만불": ("USD", 1e6), "천불": ("USD", 1e3)}
_UNIT_RE = re.compile(r"단위\s*[:：]?\s*(" + "|".join(sorted(map(re.escape, list(_UNITS) + list(_FX_UNITS)), key=len, reverse=True)) + r")")
_TOTAL = re.compile(r"^(?:.*합\s*계|총\s*계|계|소\s*계|합산|전\s*체)$")


# --------------------------------------------------------------------------- 표 읽기
def _num(cell: str):
    s = re.sub(r"\(\*\d+\)|\*\d+|[,\s]", "", cell or "")
    s = s.replace("△", "-").replace("▲", "-")
    neg = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    m = re.fullmatch(r"(-?\d+(?:\.\d+)?)(%|회|일|배)?", s)
    if not m:
        return None
    v = float(m.group(1))
    return -v if neg else v


def _rows(table_html: str) -> list[list[str]]:
    rows = [[_text(c) for c in re.findall(r"<T[DHEU][^>]*>(.*?)</T[DHEU]>", tr, re.S | re.I)]
            for tr in re.findall(r"<TR[^>]*>(.*?)</TR>", table_html, re.S | re.I)]
    return [r for r in rows if any(c.strip() for c in r)]


def sections(doc: str) -> list[tuple[int, int, str]]:
    """<TITLE> 목차 단위로 자른 (시작, 끝, 제목)."""
    ts = [(m.start(), re.sub(r"<[^>]+>", "", m.group(1)).strip()) for m in re.finditer(r"<TITLE[^>]*>(.*?)</TITLE>", doc or "", re.S | re.I)]
    return [(p, ts[i + 1][0] if i + 1 < len(ts) else len(doc), t) for i, (p, t) in enumerate(ts)]


def _section(doc: str, pattern: str, notes: bool = False) -> str:
    """제목이 pattern 인 첫 목차의 본문. 주석('(연결)', '주석')은 notes=False 면 건너뛴다."""
    for a, b, t in sections(doc):
        if re.search(pattern, t) and (notes or not re.search(r"주석|\(연결\)|\(별도\)", t)):
            return doc[a:b]
    return ""


def _tables(body: str):
    """-> [(rows, 표 앞 글, 단위)]. 단위는 표 앞 300자 → 표 첫 줄에서 찾는다."""
    out = []
    unit = None
    last = 0
    for m in re.finditer(r"<TABLE[^>]*>(.*?)</TABLE>", body, re.S | re.I):
        before = _text(body[last:m.start()])
        rows = _rows(m.group(1))
        u = _UNIT_RE.search(before[-300:]) or _UNIT_RE.search(" ".join(" ".join(r) for r in rows[:2]))
        if u:
            unit = u.group(1)
        if rows and len(rows) == 1 and u and not any(_num(c) is not None for c in rows[0]):
            continue  # 단위만 적힌 한 줄 표: 앞 문장은 다음 표에 이어 붙인다
        out.append((rows, before[-300:], unit))
        last = m.end()
    return out


def _scale(unit: str | None):
    if unit in _FX_UNITS:
        cur, k = _FX_UNITS[unit]
        return cur, k
    return "KRW", _UNITS.get(unit or "원", 1)


_DASH = {"-", "—", "–", "－", ""}
_QTY = re.compile(r"\d[\d,.]*\s*(?:천|백만|만)?\s*(?:M/H|MH|대|개|톤|㎥|BHP|장|시간|일|CGT|GT|척|kWh|GWh|MWh|%)")


def _cols(row: list[str], n: int) -> list:
    """숫자 칸 n 개를 자리 그대로: '-' 는 None. 이름 칸 다음 첫 숫자(또는 '-')부터 센다."""
    start = next((i for i, c in enumerate(row) if _num(c) is not None or (c.strip() in _DASH and i > 0)), None)
    if start is None:
        return [None] * n
    out = [(_num(c) if c.strip() not in _DASH else None) for c in row[start:start + n]]
    return out + [None] * (n - len(out))


def _label(row: list[str]) -> str:
    texts = [c for c in row if c.strip() and _num(c) is None and c.strip() not in ("-", "—")]
    return re.sub(r"\s+", " ", texts[0]).strip() if texts else ""


def _nums(row: list[str]) -> list[float]:
    return [v for v in (_num(c) for c in row) if v is not None]


# --------------------------------------------------------------------------- 수주잔고
def order_backlog(doc: str) -> dict | None:
    """수주상황 표들의 수주잔고(계약잔액) 합계.

    표마다 맨 아래 합계 줄을 쓰고(국내/해외 합계처럼 여러 개면 마지막), 합계 줄이 없는 표(프로젝트 목록이
    여러 표로 나뉜 경우)는 줄을 더한다. 종속회사별로 표가 나뉘면 표 합계를 더한다 — 회사 간 거래는 빼지 못한다.
    """
    body = _section(doc, r"매출\s*및\s*수주|수주\s*상황")
    if not body:
        return None
    # 매출 표 다음의 수주상황 부분만
    m = re.search(r"수\s*주\s*(?:상황|현황)", body)
    body = body[m.start():] if m else body
    total = 0.0
    found = 0
    segments: list[dict] = []
    currency = None
    scope = []
    seen = set()
    new_orders, new_found = 0.0, 0
    for rows, before, unit in _tables(body):
        head = " ".join(" ".join(r) for r in rows[:3])
        if not re.search(r"수주\s*잔|계약\s*잔액|잔여\s*수주|기말\s*잔고", head) and not (
                re.search(r"수주\s*잔고|기말\s*잔고", before) and re.search(r"기\s*말", head)):
            continue  # KAI: 표 앞 문장에 '수주잔고', 머리줄은 '기초 | 기말' 뿐
        sig = repr(rows)
        if sig in seen:  # 연결·별도에 같은 표를 두 번 싣는 회사
            continue
        seen.add(sig)
        cur, k = _scale(unit)
        if currency and cur != currency:
            continue
        currency = cur
        # 금액 칸 이름 순서 (기초계약잔액 · 신규계약액 · 기납품액 · 수주잔고): 합계 줄의 마지막 숫자들과 짝을 맞춘다
        names = [c for c in rows[0] if re.search(r"기초|전기말|신규|수주액|기납품|매출액|순증감|수주\s*총액|잔고|잔액|수주잔|도급액|완성공사", c)]
        data = [r for r in rows[1:] if _nums(r) and not re.search(r"수주\s*잔|계약\s*잔액|기말\s*잔고", " ".join(c for c in r if _num(c) is None))]
        totals = [r for r in data if _TOTAL.match(_label(r).replace(" ", "")) or re.search(r"합\s*계", _label(r))]
        if totals:
            v = _nums(totals[-1])[-1]
            parts = [r for r in data if r not in totals]
            amounts = _nums(totals[-1])[-len(names):] if names else []
            ni = next((i for i, c in enumerate(names) if re.search(r"신규|당기\s*수주|수주액", c)), None)
            if ni is not None and len(amounts) == len(names):
                new_orders += amounts[ni] * k
                new_found += 1
        else:
            parts = data
            v = sum(_nums(r)[-1] for r in parts)
            ni = next((i for i, c in enumerate(names) if re.search(r"신규|당기\s*수주|수주액", c)), None)
            if ni is not None and parts and all(len(_nums(r)) >= len(names) for r in parts):
                new_orders += sum(_nums(r)[-len(names):][ni] for r in parts) * k
                new_found += 1
        total += v * k
        found += 1
        sub = re.search(r"\d\)\s*([^\s(]{2,20})\s*\(?단위", before) or re.search(r"\d\)\s*([^\s(]{2,20})\s*$", before.strip())
        scope.append(sub.group(1) if sub else None)
        if found == 1 and totals and len(parts) <= 8:
            for r in parts:
                lab = _label(r)
                if lab and not re.search(r"\d{4}[-.]|까지", lab):
                    segments.append({"name": lab, "value": _nums(r)[-1] * k})
    if not found or total <= 0:
        return None
    note = None
    if re.search(r"비공개|공시하지\s*않|기재를?\s*생략|기재하지\s*(?:않|아니)|보안\s*관계", _text(body)[:20000]):
        note = "일부 계약(방산·비밀유지 등)은 공시에서 빠져 있어 실제 수주잔고보다 작을 수 있음"
    return {"value": total, "currency": currency, "tables": found, "note": note,
            "new_orders": new_orders if new_found == found else None,
            "basis": "수주상황 표 합계" + (f" ({found}개 표 합산, 회사 간 거래 미제거)" if found > 1 else ""),
            "segments": segments[:8]}


# --------------------------------------------------------------------------- 가동률
def utilization(doc: str) -> dict | None:
    body = _section(doc, r"원재료\s*및\s*생산|생산\s*설비|생산\s*및\s*설비")
    if not body:
        return None
    fy = fiscal_year_of(doc)
    for rows, before, unit in _tables(body):
        head = " ".join(" ".join(r) for r in rows[:2])
        # 가로형: '생산능력 / 생산실적 / 가동률' 이 줄이고 칸이 연도 (삼성바이오로직스)
        trans = next((r for r in rows if r and re.fullmatch(r"가\s*동\s*[률율]", r[0].strip()) and sum("%" in c for c in r) >= 1), None)
        hi, ys = _year_cols(rows, fy) if trans else (None, None)
        if trans and hi is not None:
            vals = _cols([c.replace("%", "") for c in trans], len(ys))
            out = [{"name": f"{y}년", "rate": v / 100, "capacity": None, "actual": None} for y, v in zip(ys, vals) if v is not None]
            if out:
                return {"rows": out, "headline": out[0]["rate"], "headline_row": f"전체 ({out[0]['name']})", "basis": before.strip()[-80:]}
        if not re.search(r"가\s*동\s*[률율]", head):
            continue
        pct_unit = bool(re.search(r"%", (unit or "") + " " + before[-120:] + head))
        out = []
        for r in rows:
            if re.search(r"가\s*동\s*[률율]|생산\s*능력", " ".join(r)) and not _nums(r):
                continue
            rates = [i for i, c in enumerate(r) if re.search(r"\d\s*%", c)]
            if not rates and pct_unit and re.search(r"가\s*동\s*[률율]", rows[0][-1] if rows[0] else ""):
                nn = [i for i, c in enumerate(r) if _num(c) is not None]
                rates = nn[-1:] if nn else []
            if not rates:
                continue
            ri = rates[0]
            rate = _num(r[ri].replace("%", "")) or _num(r[ri])
            if rate is None:
                continue
            first_q = next((i for i, c in enumerate(r[:ri]) if _num(c) is not None or _QTY.match(c.strip())), ri)
            prev = [c for c in r[first_q:ri] if c.strip()]
            lab = " ".join(c for c in r[:first_q] if c.strip()).strip()
            lab = re.sub(r"\s*주\d\)|\(\*\d+\)", "", lab)
            lab = re.sub(r"\s*(?:천|백만|만)?\s*(?:배럴|톤|㎥|M/H|MH|BHP|장|개|대)\s*$", "", lab).strip()
            out.append({"name": re.sub(r"\s+", " ", lab)[:40] or "(이름 없음)", "rate": rate / 100,
                        "capacity": prev[-2] if len(prev) >= 2 else None, "actual": prev[-1] if prev else None})
        if out:
            tot = next((x for x in out if _TOTAL.match(x["name"].replace(" ", "")) or "합계" in x["name"].replace(" ", "")), None)
            return {"rows": out[:12], "headline": (tot or out[0])["rate"], "headline_row": (tot or out[0])["name"],
                    "basis": before.strip()[-80:]}
    return None


# --------------------------------------------------------------------------- 재고자산 현황
def inventory(doc: str) -> dict | None:
    fy = fiscal_year_of(doc)
    body = _section(doc, r"기타\s*재무에\s*관한") or doc
    for rows, before, unit in _tables(body):
        flat = " ".join(" ".join(r) for r in rows)
        if not re.search(r"재고자산\s*회전율", flat):
            continue
        cur, k = _scale(unit)
        head = next((r for r in rows[:3] if sum(bool(re.search(r"제\s*\d+\s*(?:\(\S+\)\s*)?기|\d{4}\s*년", c)) for c in r) >= 2), None)
        if not head or not fy:
            continue
        periods = [c for c in head if re.search(r"제\s*\d+\s*(?:\(\S+\)\s*)?기|\d{4}\s*년", c)]
        years = []
        for i, c in enumerate(periods):
            y = re.search(r"(\d{4})\s*년", c)
            years.append(int(y.group(1)) if y else fy - i)
        n = len(years)
        share_i = next((i for i, r in enumerate(rows) if re.search(r"총자산\s*대비|구성\s*비율", " ".join(r))), None)
        turn_i = next((i for i, r in enumerate(rows) if re.search(r"재고자산\s*회전율", " ".join(r))), None)
        if share_i is None or turn_i is None:
            continue
        body_rows = [r for r in rows[:share_i] if r is not head and (_nums(r) or any(c.strip() in ("-", "—") for c in r))]
        tot = [r for r in body_rows if re.search(r"합\s*계|소\s*계|총\s*계", " ".join(c for c in r if _num(c) is None))]
        total_row = tot[-1] if tot else None
        if not total_row:
            continue

        def series(row, conv):
            return {str(y): conv(v) for y, v in zip(years, _cols(row, n)) if v is not None}

        totals = series(total_row, lambda v: v * k)
        share = series(rows[share_i], lambda v: v / 100)
        turnover = series(rows[turn_i], lambda v: v)
        # 계정 구성 (올해). 표 모양이 둘: '사업부문 | 계정과목' 과 '계정과목 | 사업부문'. 부문별 칸이 비면(rowspan)
        # 앞 줄의 이름을 이어 쓴다. 부문 합계 블록('합 계 | 제품 ...')이 있으면 그 블록만 쓴다 (부문 줄과 이중 계산 방지).
        hdr = [re.sub(r"\s+", "", c) for c in rows[0]]
        acct_first = bool(hdr) and "계정" in hdr[0]
        seg_mix: dict[str, float] = {}
        tot_mix: dict[str, float] = {}
        in_total = False
        acct = None
        for r in body_rows:
            texts = [re.sub(r"\s+", "", c) for c in r if c.strip() and _num(c) is None and c.strip() not in _DASH]
            if not texts:
                continue
            if len(texts) >= 2:
                if re.search(r"합계|총계", texts[0]):
                    in_total = True
                acct = texts[0] if acct_first else texts[-1]
            elif acct_first and r in tot:
                continue
            elif not acct_first:
                acct = texts[0]
            if r in tot and len(texts) < 2 or not acct or re.search(r"합계|소계|총계", acct):
                continue
            v = _cols(r, n)[0]
            if v:
                bucket = tot_mix if in_total else seg_mix
                bucket[acct] = bucket.get(acct, 0) + v * k
        mix = tot_mix or seg_mix
        mix = dict(sorted(((a, v) for a, v in mix.items() if v > 0), key=lambda x: -x[1])[:6])
        days = {y: round(365 / t, 1) for y, t in turnover.items() if t}
        return {"total": totals, "share_of_assets": share, "turnover": turnover, "days": days,
                "mix": mix, "currency": cur}
    return None


# --------------------------------------------------------------------------- 물량 (판매량·생산실적)
# 업종의 '몇 개 팔았나': 자동차 대수, 전력 kWh, 항공 인km·톤km, 해운 TEU. 1) 사업의 내용에 '…판매량' 줄이 있으면
# 그것(한국전력 전력판매량), 2) 없으면 II-3 '생산실적' 표 (자리마다 수량·금액이 짝이면 수량 칸만).
_QTY_UNIT = r"대|GWh|MWh|kWh|억kWh|인km|톤km|석km|TEU|톤|MT|CBM|㎥|배럴|개|장|병|EA|kg"


def _period_years(cells: list[str], fy) -> list:
    """머리글 기간 칸 → 연도. 연도가 없으면 '제N기'의 N 으로 센다: 칸 순서로 세면 과거부터 적은 표(한국동서발전)가 거꾸로 읽힌다."""
    terms = [re.search(r"제\s*(\d+)", c) for c in cells]
    top = max((int(t.group(1)) for t in terms if t), default=None)
    out = []
    for j, (c, t) in enumerate(zip(cells, terms)):
        y = re.search(r"(\d{4})", c)
        out.append(int(y.group(1)) if y else None if not fy else fy - (top - int(t.group(1)) if t else j))
    return out


def _year_cols(rows, fy):
    for i, r in enumerate(rows[:3]):
        cells = [c for c in r if _PERIOD.search(c)]
        if len(cells) >= 2:
            ys = _period_years(cells, fy)
            if None not in ys:
                return i, ys
    return None, None


def volume(doc: str) -> dict | None:
    fy = fiscal_year_of(doc)
    biz = ""
    secs = sections(doc)
    a = next((p for p, _, t in secs if re.search(r"사업의\s*내용", t)), None)
    if a is not None:
        b = next((p for p, _, t in secs if p > a and re.search(r"재무에\s*관한", t)), len(doc))
        biz = doc[a:b]
    # 1) '판매량' 줄
    for rows, ctx, k in _doc_tables(biz, lambda f: re.search(r"판매\s*량|판매\s*대수", f), limit=6):
        hi, ys = _year_cols(rows, fy)
        if hi is None:
            continue
        r = next((x for x in rows[hi + 1:] if re.search(r"판매\s*량|판매\s*대수", _label(x) or "") and _nums(x)), None)
        if not r:
            continue
        u = re.search(r"단위\s*[:：]?\s*([^,)]+)", ctx[-80:])
        vals = _cols(r, len(ys))
        series = {str(y): v for y, v in zip(ys, vals) if v is not None}
        if len(series) >= 2:
            return {"basis": "판매량", "name": re.sub(r"\(\*\)|\s+", "", _label(r)), "unit": u.group(1).strip() if u else "",
                    "series": series, "items": []}
    # 2) 생산실적 표
    body = _section(doc, r"원재료\s*및\s*생산|생산\s*설비|생산\s*및\s*설비")
    for rows, ctx, k in _doc_tables(body, lambda f: re.search(r"생산\s*실적", f) and re.search(r"생산\s*능력|가\s*동", f), limit=3):
        r = next((x for x in rows if x and re.fullmatch(r"생산\s*실적", x[0].strip()) and _nums(x)), None)
        hi, ys = _year_cols(rows, fy)
        if r is None or hi is None:
            continue
        u = re.search(r"단위\s*[:：]?\s*([^)]+)\)", ctx[-160:])
        cap = next((x for x in rows if x and re.fullmatch(r"생산\s*능력", x[0].strip())), None)
        series = {str(y): v for y, v in zip(ys, _cols(r, len(ys))) if v is not None}
        if len(series) >= 2:
            items = [{"name": "생산능력", "series": {str(y): v for y, v in zip(ys, _cols(cap, len(ys))) if v is not None}}] if cap else []
            return {"basis": "생산실적", "name": "생산실적", "unit": u.group(1).strip() if u else "", "series": series, "items": items}
    for rows, ctx, k in _doc_tables(body, lambda f: True, lambda c: re.search(r"생산\s*실적", c[-120:]) is not None, limit=4):
        hi, ys = _year_cols(rows, fy)
        if hi is None:
            continue
        n = len(ys)
        pair = len(rows) > hi + 1 and sum(bool(re.search(r"금액", c)) for c in rows[hi + 1]) >= 2
        u = re.search(r"단위\s*[:：]?\s*([^)]+)\)", ctx[-160:])
        unit = u.group(1).strip() if u else ""
        if not pair and not re.search(_QTY_UNIT, unit or "") and re.search(r"원|RMB|USD|달러|%", unit or ""):
            continue  # 금액만 있는 표 (아모레퍼시픽 생산실적은 백만원)
        items = []
        for r in rows[hi + (2 if pair else 1):]:
            idx = [i for i, c in enumerate(r) if _num(c) is not None or c.strip() in ("-", "—", "")]
            if pair:
                cells = r[len(r) - 2 * n:] if len(r) >= 2 * n else []
                vals = [_num(cells[2 * j]) if cells else None for j in range(n)]
            else:
                vals = _cols(r, n)
            lab = re.sub(r"\s+", " ", " ".join(c for c in r if c.strip() and _num(c) is None and c.strip() not in ("-",))).strip()
            if not any(v is not None for v in vals) or not lab:
                continue
            items.append({"name": lab[:30], "series": {str(y): v for y, v in zip(ys, vals) if v is not None}})
        if not items:
            continue
        tot = next((x for x in items if re.search(r"합\s*계|총\s*계", x["name"]) and len(x["series"]) >= 2), None)
        head = tot or next((x for x in items if len(x["series"]) >= 2), None)
        if not head:
            continue
        return {"basis": "생산실적", "name": head["name"], "unit": unit, "series": head["series"],
                "items": [x for x in items if x is not head and not re.search(r"합\s*계", x["name"])][:5]}
    return capacity(doc)


_CHANNEL = r"수출|내수|국내|해외|수출\(해외\)|내수\(국내\)|로컬|직수출"
_TYPE = r"제품|상품|용역|기타|제품및상품|상품및제품|제품및용역|제품및용역등|제품및상품등|서비스|공사|임대|-"


def sales_mix(doc: str) -> dict | None:
    """매출실적 표의 품목별 매출: 무엇으로 벌고, 무엇이 자라는가 (셀트리온 CT-P13, 현대모비스 모듈 vs A/S부품).
    수출·내수로 쪼갠 줄은 품목으로 다시 묶는다."""
    fy = fiscal_year_of(doc)
    body = _section(doc, r"매출\s*및\s*수주|매출에\s*관한")
    for rows, ctx, k in _doc_tables(body, lambda f: len(re.findall(r"\d[\d,.]*", f)) >= 6,
                                    lambda c: re.search(r"매출\s*실적|매출\s*현황", c[-300:]) is not None, limit=3):
        # 금액·비중이 번갈아 나오는 표(KAI·삼성바이오로직스)는 비중(%) 칸을 걷어 낸다
        rows = [[c for c in r if not re.fullmatch(r"\s*\(?-?[\d.,]+\s*%\)?\s*", c)] for r in rows]
        hi, ys = _year_cols(rows, fy)
        if hi is None:
            continue
        if any(re.search(r"영업\s*이익|순\s*이익|내부\s*매출", " ".join(r)) for r in rows):
            continue  # 부문 손익 표 (현대차)
        partial = bool(re.search(r"분기|반기|~\s*0?[369]\s*월|[.\-]\s*0?[369]\s*[.\-]\s*3[01]|(?<!1)[369]\s*월\s*말",
                                 next((c for c in rows[hi] if _PERIOD.search(c)), "")))
        n = len(ys)
        if re.search(r"비율|%", " ".join(rows[hi])) and not re.search(r"\d{4}", " ".join(rows[hi])):
            continue
        acc: dict[str, dict] = {}
        order = []
        prev = None
        group = None
        total = None
        for r in rows[hi + 1:]:
            labs = [re.sub(r"\s+", " ", c).strip() for c in r if c.strip() and _num(c) is None and not re.fullmatch(r"[-—]|\d+(\.\d+)?%", c.strip())]
            vals = _cols(r, n)
            if not any(v is not None for v in vals):
                continue
            flat = [re.sub(r"\s+", "", x) for x in labs]
            if any(re.fullmatch(r"합계|총계|합\s*계|계|총합계|매출합계|연결매출액|연결매출|총매출액|순매출액|매출액", x) for x in flat) or any(re.search(r"합계|총계|소계|내부거래|연결조정|조정", x) for x in flat):
                if any(re.search(r"합계|총계", x) for x in flat) and not any(re.search(r"소계", x) for x in flat):
                    total = vals
                prev = None  # 합계 뒤에 이어지는 '수출' 줄은 어느 품목에도 붙이지 않는다 (기아·현대차)
                continue
            chan = None
            if flat and re.fullmatch(_CHANNEL, flat[-1]):
                chan = "exp" if re.match(r"수출|해외|직수출", flat[-1]) else "dom"
                labs, flat = labs[:-1], flat[:-1]
            names = [l for l, f in zip(labs, flat) if not re.fullmatch(_TYPE, f)]
            if len(names) >= 2:
                group = names[0]
            name = names[-1] if names else (" ".join(labs) if labs else prev)  # '서비스 | 기타' 처럼 유형어뿐인 줄
            if not name:
                continue
            prev = name
            key = name
            if key not in acc:
                acc[key] = {"name": name[:30], "group": group if group != name else None, "series": {}}
                order.append(key)
            for y, v in zip(ys, vals):
                if v is not None:
                    acc[key]["series"][str(y)] = acc[key]["series"].get(str(y), 0.0) + v * k
                    if chan:
                        bc = acc[key].setdefault("by_channel", {}).setdefault(chan, {})
                        bc[str(y)] = bc.get(str(y), 0.0) + v * k
        items = [acc[x] for x in order if acc[x]["series"]]
        if len(items) < 2:
            continue
        y0 = max(y for x in items for y in x["series"])
        tot = sum(x["series"].get(y0, 0.0) for x in items)
        if tot <= 0:
            continue
        ys_sorted = sorted({y for x in items for y in x["series"]})
        yp = ys_sorted[-2] if len(ys_sorted) >= 2 else None
        for x in items:
            v = x["series"].get(y0, 0.0)
            x["share"] = round(v / tot, 4)
            pv = x["series"].get(yp) if yp else None
            x["yoy"] = round(v / pv - 1, 4) if pv and pv > 0 and v >= 0 and not partial else None
        if any(x["yoy"] is not None and x["yoy"] > 20 for x in items):
            continue  # 칸이 어긋난 표
        items.sort(key=lambda x: -x["share"])
        return {"year": y0, "total": tot, "items": items[:8], "partial_year": partial}
    return None


def capacity(doc: str) -> dict | None:
    """생산능력 표의 합계 (배치·리터·대·톤). 생산실적이 없거나 금액뿐인 회사(바이오 CMO 등)의 물량 대용."""
    fy = fiscal_year_of(doc)
    body = _section(doc, r"원재료\s*및\s*생산|생산\s*설비|생산\s*및\s*설비")
    for rows, ctx, k in _doc_tables(body, lambda f: len(re.findall(r"\d", f)) >= 4,
                                    lambda c: re.search(r"생산\s*능력", c[-200:]) is not None, limit=3):
        hi, ys = _year_cols(rows, fy)
        if hi is None:
            continue
        u = re.search(r"단위\s*[:：]?\s*([^)]+)\)", ctx[-160:])
        unit = u.group(1).strip() if u else ""
        if re.search(r"원|%", unit) and not re.search(_QTY_UNIT + r"|배치|리터|L\b", unit):
            continue
        n = len(ys)
        tot = next((r for r in rows[hi + 1:] if re.search(r"합\s*계|총\s*계", " ".join(r))), None)
        rows_v = [r for r in rows[hi + 1:] if any(v is not None for v in _cols(r, n))]
        if not rows_v:
            continue
        if tot is not None:
            vals = _cols(tot, n)
        elif len(rows_v) == 1:
            vals = _cols(rows_v[0], n)
        else:
            continue
        series = {str(y): v for y, v in zip(ys, vals) if v is not None}
        if series:
            return {"basis": "생산능력", "name": "생산능력 합계", "unit": unit, "series": series, "items": []}
    return None


def export_share(doc: str) -> dict | None:
    """매출실적 표의 수출·내수(국내) 줄을 모아 수출 비중 (3개년)."""
    fy = fiscal_year_of(doc)
    body = _section(doc, r"매출\s*및\s*수주|매출에\s*관한")
    for rows, ctx, k in _doc_tables(body, lambda f: re.search(r"수\s*출", f) and re.search(r"내\s*수|국\s*내", f), limit=4):
        hi, ys = _year_cols(rows, fy)
        if hi is None:
            continue
        n = len(ys)
        exp = {str(y): 0.0 for y in ys}
        dom = {str(y): 0.0 for y in ys}
        hit = 0
        for r in rows[hi + 1:]:
            labs = [re.sub(r"\s+", "", c) for c in r if c.strip() and _num(c) is None]
            last = labs[-1] if labs else ""
            target = exp if re.fullmatch(r"수출|해외|수출\(해외\)", last) else dom if re.fullmatch(r"내수|국내|내수\(국내\)", last) else None
            if target is None:
                continue
            for y, v in zip(ys, _cols(r, n)):
                if v is not None:
                    target[str(y)] += v
            hit += 1
        share = {y: round(exp[y] / (exp[y] + dom[y]), 4) for y in exp if exp[y] + dom[y] > 0}
        if hit >= 2 and share:
            return {"share": share, "export": {y: v * k for y, v in exp.items()}, "domestic": {y: v * k for y, v in dom.items()}}
    return None


# --------------------------------------------------------------------------- 제품·원재료 가격 추이
# II-2 '주요 제품 등의 가격변동추이'와 II-3 '주요 원재료 등의 가격변동추이'. 단위가 품목마다 달라(원/배럴, $/배럴,
# 천원/톤) 가격끼리 빼지 않고, 품목별 전년 대비 변화율의 중앙값을 제품·원재료 각각 낸다.
_PERIOD = re.compile(r"제\s*\d+\s*(?:\(\S+\)\s*)?기|\d{4}\s*년|당기|전기|전전기")
_PRICE_NUM = re.compile(r"[-−]?\d[\d,]*(?:\.\d+)?")


def _price(cell: str):
    c = (cell or "").strip()
    if c in _DASH or not re.search(r"\d", c):
        return None
    m = _PRICE_NUM.search(c.replace("\\", ""))
    return float(m.group(0).replace(",", "").replace("−", "-")) if m else None


def _median(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def _price_tables(body: str, fy: int | None, limit: int = 12) -> list[dict]:
    """'가격' 소제목 바로 뒤의 표만 (사이에 단위 표만 있으면 이어 본다). 매출·생산능력 표는 소제목이 달라 빠진다."""
    items: list[dict] = []
    seen = set()
    active = False
    t_unit = ""
    last = 0
    for m in re.finditer(r"<TABLE[^>]*>(.*?)</TABLE>", body, re.S | re.I):
        between = _text(body[last:m.start()]).strip()
        last = m.end()
        rows = _rows(m.group(1))
        units = re.findall(r"단위\s*[:：]?\s*([^)\]]{1,20})", between + " " + " ".join(" ".join(r) for r in rows[:1]))
        rest = re.sub(r"\(?\s*단위\s*[:：]?[^)\]]*[)\]]?", "", between).strip()
        if len(rest) > 2:  # 단위 말고 다른 글(새 소제목·문단)이 있으면 가격 표인지 다시 정한다
            tail = between[-160:]
            after = tail[tail.rfind("가격") + 2:] if "가격" in tail else ""
            active = "가격" in tail and not re.search(r"변동\s*원인|매출|생산\s*능력|생산\s*실적|가동|설비", after)
            t_unit = units[-1].strip() if units else ""
        elif units:
            t_unit = units[-1].strip()
        if not active:
            continue
        head_i = next((i for i, r in enumerate(rows[:3]) if sum(bool(_PERIOD.search(c)) for c in r) >= 2), None)
        if head_i is None:
            continue
        if re.search(r"생산\s*능력|가동|매출액|비율", " ".join(rows[head_i])):
            continue
        periods = [c for c in rows[head_i] if _PERIOD.search(c)]
        years = _period_years(periods, fy)
        if None in years or len(years) < 2:
            continue
        n = len(years)
        group = None
        channel = None
        last_group = None
        for r in rows[head_i + 1:]:
            # 값 칸 = 오른쪽부터 n 개의 숫자(또는 '-') 칸. 그 뒤의 글자 칸(주요 매입처)은 버리고, 앞의 규격 칸(320,000 DWT)은 이름에 붙인다
            idx = [i for i, c in enumerate(r) if _price(c) is not None or c.strip() in ("-", "—")]
            if len([i for i in idx if _price(r[i]) is not None]) < 2 or len(idx) < n:
                continue
            vcols = idx[-n:]
            if vcols != list(range(vcols[0], vcols[0] + n)):
                continue
            vals = [_price(r[i]) for i in vcols]
            labs = [c.strip() for c in r[:vcols[0]] if c.strip()]
            unit = next((c for c in labs if re.fullmatch(r"\(?\s*(?:천|백만|십억)?\s*(?:원|USD|US\$|U\$|\$|RMB|엔|달러)?\s*(?:/\s*[^\s()]{1,8})?\s*\)?", c)
                         and re.search(r"/|원|USD|\$|달러", c)), None)
            labs = [c for c in labs if c != unit]
            if len(labs) > 1 and re.search(r"(부문|사업|구분|매출)$", re.sub(r"\s+", "", labs[0])):
                group = labs[0]
                labs = labs[1:]
            name = re.sub(r"\s+", " ", " ".join(labs)).strip()
            cell_unit = re.sub(r"[\d,.\s\\−-]", "", r[vcols[0]])
            inline = re.search(r"\((?:단위\s*[:：]\s*)?([^)]*/[^)]*)\)", name)
            if not unit and inline:
                unit = inline.group(1)
            if not unit and cell_unit:
                unit = cell_unit if re.search(r"원|\$|USD", cell_unit) else re.sub(r"^(천|백만)?", lambda mm: (mm.group(1) or "") + (t_unit if t_unit in ("원", "USD", "$") else ""), cell_unit, count=1)
            unit = unit or t_unit
            name = re.sub(r"\((?:단위\s*[:：]\s*)?[^)]*/[^)]*\)", "", name).strip()
            if not name or re.search(r"합\s*계|평균|^\*|^※", name):
                continue
            # '국내 승용 / RV / 해외 승용 / RV' 처럼 시장 구분이 앞 줄에만 적힌 표: 아래 줄이 물려받는다
            ch = re.match(r"(국\s*내|내\s*수|해\s*외|수\s*출)\s*(?:완\s*성\s*차)?\s*", name)
            if ch and len(name) > ch.end():
                channel = "dom" if re.match(r"국|내", ch.group(1)) else "exp"
                name = name[ch.end():].strip()
            elif group != last_group:
                channel = None
            last_group = group
            series = {str(y): v for y, v in zip(years, vals) if v is not None}
            if len(series) < 2:
                continue
            key = (name, tuple(sorted(series.items())))
            if key in seen:
                continue
            seen.add(key)
            ys = sorted(series)
            yoy = (series[ys[-1]] / series[ys[-2]] - 1) if len(ys) >= 2 and series[ys[-2]] else None
            if yoy is not None and not (-0.9 < yoy < 3):  # 칸이 어긋난 줄
                continue
            items.append({"name": name[:30], "group": group, "channel": channel, "unit": unit, "values": series,
                          "yoy": round(yoy, 4) if yoy is not None else None})
            if len(items) >= limit:
                return items
    return items


def price_trends(doc: str) -> dict | None:
    fy = fiscal_year_of(doc)
    prod = _price_tables(_section(doc, r"주요\s*제품"), fy)
    raw = _price_tables(_section(doc, r"원재료"), fy)
    if not prod and not raw:
        return None
    def head(items):
        # 표에 사업부문(그룹)이 여럿이면 맨 앞 그룹(지배회사·본업)으로 대표값을 낸다. 한국전력: 소매 판매단가(전기판매매출)와
        # 자회사 간 도매가(원자력·화력발전 매출)를 한 중앙값에 섞으면 서로 상쇄돼 0 근처가 된다.
        groups = []
        for x in items:
            if x.get("group") and x["group"] not in groups:
                groups.append(x["group"])
        by = [{"group": g, "yoy": _median([x["yoy"] for x in items if x.get("group") == g]),
               "n": sum(1 for x in items if x.get("group") == g)} for g in groups]
        if len(groups) >= 2:
            # 첫 줄들에 그룹 표시가 없으면(이어지는 줄) 첫 그룹에 붙인다
            first = [x for x in items if x.get("group") in (None, groups[0])]
            return _median([x["yoy"] for x in first]), groups[0], by
        return _median([x["yoy"] for x in items]), None, by
    p, pg, pby = head(prod)
    r, rg, rby = head(raw)
    return {"products": prod, "materials": raw, "products_yoy": p, "materials_yoy": r,
            "products_basis": pg, "materials_basis": rg, "by_group": {"products": pby, "materials": rby},
            "gap_pp": round((p - r) * 100, 1) if p is not None and r is not None else None}


# --------------------------------------------------------------------------- 주석 표 (연결재무제표 주석)
# 주석 표는 회사마다 방향이 다르다: 지표가 행(HD한국조선해양)이거나 열(삼성중공업·한화오션). 앞쪽 이름 칸 수도
# 줄마다 달라(rowspan) 값 칸은 오른쪽 끝을 기준으로 맞춘다.
def _doc_tables(doc: str, pred, ctx_pred=None, limit: int = 1):
    """-> [(rows, 표 앞 글, 배수 k)]  pred(표 전체 글), ctx_pred(표 앞 글)."""
    out = []
    for m in re.finditer(r"<TABLE[^>]*>(.*?)</TABLE>", doc or "", re.S | re.I):
        rows = _rows(m.group(1))
        flat = " ".join(" ".join(r) for r in rows)
        if not rows or not pred(flat):
            continue
        ctx = _text(doc[max(0, m.start() - 1500):m.start()])[-300:]
        if ctx_pred and not ctx_pred(ctx):
            continue
        u = _UNIT_RE.search(ctx[-120:]) or _UNIT_RE.search(flat[:200])
        out.append((rows, ctx, _scale(u.group(1) if u else None)[1]))
        if len(out) >= limit:
            break
    return out


def _header(rows: list[list[str]], pat: str):
    """pat 에 맞는 칸이 있는 앞쪽 줄 (첫 4줄 중)."""
    return next((r for r in rows[:4] if not _nums(r) and any(re.search(pat, re.sub(r"\s+", "", c)) for c in r)), None)


def _right(row: list[str], head: list[str], pat: str):
    """머리줄에서 pat 칸의 위치를 오른쪽 끝 기준으로 옮겨 row 의 값을 읽는다."""
    hi = [i for i, c in enumerate(head) if re.search(pat, re.sub(r"\s+", "", c))]
    if not hi:
        return None
    j = len(row) - (len(head) - hi[0])
    return _num(row[j]) if 0 <= j < len(row) else None


def _row(rows, pat: str, last: bool = False):
    hits = [r for r in rows if r and re.search(pat, re.sub(r"\s+", "", _label(r) or r[0]))]
    return (hits[-1] if last else hits[0]) if hits else None


_EST = {"revenue_change": r"총?계약수익.*변동|계약수익변동", "cost_change": r"총?계약원가.*변동|계약원가변동",
        "current_effect": r"당기손익|보고기간손익|공사손익변동", "future_effect": r"미래손익에미(?:치는|칠)영향$|미래손익에미(?:치는|칠)영향(?!에대한)"}


def contract_estimates(doc: str) -> dict | None:
    """'총계약수익과 총계약원가의 추정치 변경' 주석 (수주산업 공시). 원가 추정이 바뀌어 올해·앞으로 이익이 얼마나 달라지는지."""
    for rows, ctx, k in _doc_tables(doc, lambda f: re.search(r"계약원가.{0,6}변동", f.replace(" ", "")) and "손익" in f,
                                    lambda c: "당기" in c[-150:] or "추정" in c[-200:], limit=4):
        out = _estimates_of(rows, k)
        if out:
            return out
    return None


def _estimates_of(rows, k) -> dict | None:
    out = {}
    head = _header(rows, _EST["cost_change"])
    if head is not None:  # 지표가 열: 합계 줄에서 읽는다
        tot = _row(rows, r"합계|총계", last=True) or rows[-1]
        for key, pat in _EST.items():
            v = _right(tot, head, pat)
            if v is not None:
                out[key] = v * k
    else:  # 지표가 행: 합계 열(없으면 마지막 숫자)
        for key, pat in _EST.items():
            r = _row(rows, pat)
            if r:
                nums = _nums(r)
                if nums:
                    out[key] = nums[-1] * k
    if "current_effect" not in out and "future_effect" not in out:
        return None
    return out


def loss_provision(doc: str) -> dict | None:
    """공사손실(손실부담계약)충당부채의 기초·기말 (충당부채 주석의 변동표)."""
    hits = _doc_tables(doc, lambda f: re.search(r"공사손실충당부채|손실부담계약충당부채|손실부담계약", f) and re.search(r"기초", f) and re.search(r"기말", f),
                       lambda c: "충당부채" in c[-200:] and "이연법인세" not in c[-200:] and "일시적차이" not in c[-200:], limit=3)
    for rows, ctx, k in hits:
        head = _header(rows, r"공사손실|손실부담")
        if head is None:
            th = _header(rows, r"^기말")
            r = next((x for x in rows if x is not th and _nums(x) and any(re.search(r"공사손실|손실부담", c) for c in x)), None)
            if th is not None and r is not None:
                end, begin = _right(r, th, r"^기말"), _right(r, th, r"^기초")
                if end is not None:
                    return {"end": end * k, "begin": begin * k if begin is not None else None}
            continue
        b, e = _row(rows, r"^기초"), _row(rows, r"^기말")
        if not e:
            continue
        end, begin = _right(e, head, r"공사손실|손실부담"), (_right(b, head, r"공사손실|손실부담") if b else None)
        if end is None:
            continue
        return {"end": end * k, "begin": begin * k if begin is not None else None}
    return None


def inventory_allowance(doc: str) -> dict | None:
    """재고자산 평가충당금: 평가 전 금액 중 저가법으로 떼어 둔 몫. 업황이 꺾이면 먼저 커진다 (반도체·조선)."""
    hits = _doc_tables(doc, lambda f: "평가충당금" in f and re.search(r"평가전|취득원가|총장부금액|보유금액", f.replace(" ", "")),
                       lambda c: "이연법인세" not in c[-200:] and "일시적차이" not in c[-200:], limit=3)
    for rows, ctx, k in hits:
        head = _header(rows, r"평가충당금")
        if head is None:
            continue
        g_pat, a_pat = r"평가전|취득원가|총장부금액|보유금액", r"평가충당금"
        body = [r for r in rows if r is not head and _nums(r)]
        tot = _row(body, r"^(합계|소계|총계|재고자산|총유동재고자산|재고자산합계|유동재고자산합계|총재고자산)$")
        lines = [tot] if tot else [r for r in body if not re.search(r"합계|소계|총유동|비용으로", " ".join(r))]
        gross = sum((_right(r, head, g_pat) or 0) for r in lines)
        allow = sum(abs(_right(r, head, a_pat) or 0) for r in lines)
        if gross <= 0 or allow < 0 or allow > gross:
            continue
        by = []
        for r in body:
            lab = re.sub(r"\s+", "", _label(r))
            if r is tot or re.search(r"합계|소계|총계|총유동|비용으로|^재고자산$", lab):
                continue
            g, a = _right(r, head, g_pat), _right(r, head, a_pat)
            if g and a:
                by.append({"name": lab, "gross": g * k, "allowance": abs(a) * k, "ratio": round(abs(a) / g, 4)})
        return {"gross": gross * k, "allowance": allow * k, "ratio": round(allow / gross, 4),
                "by_account": sorted(by, key=lambda x: -x["allowance"])[:6]}
    return None


# --------------------------------------------------------------------------- 업종 → 핵심 지표
# (id, 이름, KSIC 앞자리들, 핵심 지표 순서, 지표 이름 바꾸기)
PROFILES = [
    ("shipbuilding", "조선", ("3111", "3112"), ("backlog", "backlog_years", "book_to_bill", "estimates", "contract_assets", "loss_provision", "utilization", "prices", "inventory", "inventory_allowance"),
     {"utilization": "야드 가동률 (작업시간 기준)", "backlog_years": "수주잔고 ÷ 매출 (일감 몇 년치)", "prices": "신조선가·후판 가격"}),
    ("construction", "건설", ("41", "42"), ("backlog", "backlog_years", "book_to_bill", "estimates", "contract_assets", "loss_provision", "inventory"),
     {"inventory": "재고자산 (용지·미완성주택 등)"}),
    ("defense_aero", "방산·항공우주", ("252", "3131", "3132", "3139"), ("backlog", "backlog_years", "book_to_bill", "export_share", "overseas", "sales_mix", "estimates", "contract_assets", "loss_provision", "utilization", "rd"),
     {"export_share": "수출 비중 (방산 수출)"}),
    ("order_machinery", "기계·철도", ("25", "29", "313", "319"), ("backlog", "backlog_years", "book_to_bill", "estimates", "contract_assets", "loss_provision", "utilization", "export_share", "sales_mix", "inventory", "rd"), {}),
    ("power_equipment", "전력기기 (변압기·차단기)", ("281",), ("backlog", "backlog_years", "book_to_bill", "export_share", "overseas", "sales_mix", "utilization", "estimates", "prices", "inventory"),
     {"backlog": "수주잔고 (전력기기)"}),
    ("battery", "배터리·전지", ("282",), ("utilization", "prices", "sales_mix", "inventory", "inventory_allowance", "overseas", "rd"), {}),
    ("electric", "전기장비", ("28",), ("utilization", "backlog", "prices", "inventory", "inventory_allowance", "rd"), {}),
    ("semiconductor", "반도체·전자", ("26",), ("inventory", "inventory_allowance", "utilization", "prices", "sales_mix", "rd", "overseas"), {}),
    ("cosmetics", "화장품", ("2042",), ("overseas", "export_share", "sales_mix", "prices", "utilization", "inventory", "inventory_allowance", "rd"),
     {"overseas": "해외 매출 비중 (지역별)", "prices": "주요 제품 가격"}),
    ("bio_cdmo", "바이오·제약", ("21",), ("sales_mix", "backlog", "backlog_years", "volume", "utilization", "overseas", "rd", "inventory", "inventory_allowance"), {"volume": "생산 물량"}),
    ("auto", "자동차·부품", ("30",), ("volume", "utilization", "export_share", "overseas", "sales_mix", "prices", "inventory", "rd"),
     {"volume": "생산·판매 대수", "prices": "차종별 평균 판매가격"}),
    ("power_utility", "전력 (발전·판매)", ("35",), ("generation", "volume", "prices", "utilization", "inventory"),
     {"generation": "발전 실적", "volume": "전력 판매량", "prices": "판매단가·연료 가격 변화율", "utilization": "발전설비 가동률"}),
    ("refining", "정유", ("192",), ("prices", "utilization", "inventory"), {"prices": "제품·원유 가격"}),
    ("materials", "소재 (화학·철강·시멘트)", ("20", "22", "23", "24"), ("prices", "utilization", "inventory", "inventory_allowance", "rd"), {}),
    ("retail", "유통·도소매", ("45", "46", "47"), ("inventory",), {"inventory": "재고자산 (회전일수)"}),
    ("airline", "항공", ("511", "512"), ("fleet", "volume", "prices", "inventory"), {"fleet": "보유 항공기 (기단)", "volume": "수송 실적 (여객 인km)", "prices": "운임·유가"}),
    ("shipping", "해운", ("501", "502"), ("fleet", "utilization", "prices", "volume", "lease_commitments", "inventory_allowance"),
     {"fleet": "선대 (운항 선박)", "utilization": "선복 가동률", "prices": "운임·연료유 가격", "lease_commitments": "용선 약정 (향후 리스료)", "inventory_allowance": "저장품(연료유) 평가손실"}),
    ("transport", "운송", ("49", "52"), ("utilization", "volume", "backlog"), {}),
    ("software", "소프트웨어·인터넷", ("58", "62", "63"), ("rd", "backlog", "overseas"), {}),
]
_DERIVED = {
    "order_based": ("수주산업 (공시 표로 판단)", ("backlog", "backlog_years", "book_to_bill", "estimates", "contract_assets", "loss_provision", "utilization", "prices", "export_share", "inventory", "inventory_allowance", "rd")),
    "manufacturing": ("제조업 (공시 표로 판단)", ("utilization", "volume", "prices", "export_share", "sales_mix", "inventory", "inventory_allowance", "rd", "backlog")),
    "general": ("일반", ("sales_mix", "fleet", "lease_commitments", "inventory_allowance", "inventory", "prices", "volume", "rd", "backlog", "utilization")),
}
LABELS = {"backlog": "수주잔고", "backlog_years": "수주잔고 ÷ 매출 (년)", "utilization": "가동률",
          "volume": "물량 (판매·생산)", "sales_mix": "주력 품목 매출", "fleet": "선대 규모", "lease_commitments": "운용리스 약정 (향후 리스료)", "export_share": "수출 비중", "overseas": "해외 매출 비중",
          "estimates": "원가 추정 변경 효과", "loss_provision": "공사손실충당부채", "inventory_allowance": "재고 평가충당금",
          "book_to_bill": "신규수주 ÷ 매출", "contract_assets": "미청구공사(계약자산) ÷ 매출", "prices": "제품·원재료 가격",
          "inventory": "재고자산", "rd": "연구개발비"}


def profile(induty: str | None, found: dict) -> dict:
    code = str(induty or "")
    for pid, name, prefixes, order, labels in PROFILES:
        if any(code.startswith(p) for p in prefixes):
            return {"id": pid, "name": name, "order": list(order), "labels": labels, "from": "업종코드 " + code}
    years = found.get("backlog_years")
    if years is not None and years >= 1:
        pid = "order_based"
    elif found.get("utilization"):
        pid = "manufacturing"
    else:
        pid = "general"
    name, order = _DERIVED[pid]
    return {"id": pid, "name": name, "order": list(order), "labels": {},
            "from": ("업종코드 " + code + " (지주·기타)" if code else "업종코드 없음") + " → 공시 표"}


# --------------------------------------------------------------------------- 감사보고서 주석 (비상장 외감사도 읽힌다)
def fleet(doc: str) -> dict | None:
    """선대 규모 문장: '…보유한 선박의 운항능력은 각각 152,790 TEU 및 156,031 TEU' (당기, 전기)."""
    t = _text(doc or "")
    for m in re.finditer(r"(운항\s*능력|선복\s*량|선대\s*규모|선복\s*규모)[^.。]{0,60}?([\d,]+(?:\.\d+)?)\s*(TEU|DWT|척|GT)"
                         r"(?:\s*(?:및|,|과|와)\s*([\d,]+(?:\.\d+)?)\s*(?:TEU|DWT|척|GT))?", t):
        cur, prv = _num(m.group(2)), _num(m.group(4)) if m.group(4) else None
        if cur:
            return {"what": re.sub(r"\s+", "", m.group(1)), "unit": m.group(3), "current": cur, "prior": prv,
                    "change": round(cur / prv - 1, 4) if prv else None, "quote": t[max(0, m.start() - 40):m.end()][-160:].strip()}
    return None


# --------------------------------------------------------------------------- 선대·기단 구성 (해운 501/502, 항공 511/512)
_FLEET_SECTIONS = r"회사의\s*개요|사업의\s*개요|원재료\s*및\s*생산설비"
_AIRCRAFT = re.compile(r"((?:BOEING|AIRBUS|보잉|에어버스)?\s*[AB]?\s*\d{3}(?:\s*-?\s*(?:neo|max))?(?:-\d{1,4})?[A-Z]{0,3}(?:\s*(?:neo|max))?)"
                       r"\s*(?:\([^)]{1,12}\))?\s*(?:항공기\s*)?(\d{1,3})\s*대", re.I)


def _aircraft_name(raw: str) -> str:
    """'BOEING 737-800' → 'B737-800', 'Airbus A321neo' → 'A321neo' (공시 표기만 맞춘다)."""
    s = re.sub(r"\s+", "", raw)
    s = re.sub(r"(?i)^(boeing|보잉)B?", "B", s)
    s = re.sub(r"(?i)^(airbus|에어버스)A?", "A", s)
    return re.sub(r"(?i)-?neo$", "neo", s[:1].upper() + s[1:])


def _count(s: str) -> int:
    return int(s.replace(",", ""))


def _sentence(t: str, at: int, end: int) -> tuple[str, str]:
    """at 을 포함한 문장(소수점은 문장 끝이 아니다)과 그 앞 문장."""
    cuts = [m.end() for m in re.finditer(r"다\.|(?<!\d)\.\s", t[:at])]
    a = cuts[-1] if cuts else 0
    m = re.search(r"다\.", t[end:])
    return t[a:end + (m.end() if m else 60)].strip(), t[(cuts[-2] if len(cuts) > 1 else 0):a]


def aircraft_fleet(doc: str) -> dict | None:
    """기단: '…리스계약을 통하여 B737-800 19대, … 총 31대를 보유' 문장과 기종별 공급좌석 표.

    기종별 대수는 더해서 '총 N대'와 맞을 때만 쓴다. 기종별 대수를 적지 않는 회사는 총 대수와
    여객기·화물기 구분까지만 남긴다. 자회사 문장이 섞인 '기타 참고사항'은 읽지 않는다.
    """
    best = None
    parts: dict[str, int] = {}
    seats: list[dict] = []
    asof = None
    for a, b, title in sections(doc):
        if not re.search(_FLEET_SECTIONS, title):
            continue
        t = _text(doc[a:b])
        for m in re.finditer(r"총\s*(\d{1,3})\s*대(?:의)?\s*(?:항공기|를|규모)?|(?<!\d)(\d{1,3})\s*대의\s*항공기|여객기\s*(?:총\s*)?(\d{1,3})\s*대", t):
            sent, _ = _sentence(t, m.start(), m.end())
            if not re.search(r"항공기|여객기|기단", sent) or not re.search(r"보유|운[용영항]", t[m.end():m.end() + 60]) \
                    or re.search(r"도입할|도입\s*예정|계획", t[m.end():m.end() + 30]):
                continue
            total = _count(next(g for g in m.groups() if g))
            before = t[max(0, m.start() - 420):m.start()]
            before = before[max(before.rfind("다."), before.rfind("기준")) + 2:]
            items: dict[str, int] = {}
            for x in _AIRCRAFT.finditer(before):
                items[_aircraft_name(x.group(1))] = _count(x.group(2))
            whole = sum(items.values()) == total
            only = re.search(r"총\s*\d+\s*대의\s*여객기", t[m.start():m.end() + 8]) is not None
            if only:
                parts.setdefault("여객기", total)
                continue
            leased = bool(re.search(r"리스\s*계약", before)) and whole
            rank = (whole, total, leased)
            if best is None or rank > best[0]:
                y = re.search(r"(20\d{2})\s*년\s*(?:도\s*)?(\d{1,2}월)?\s*말", t[max(0, m.start() - 300):m.start()])
                asof = (y.group(1) + "년 " + (y.group(2) or "") + "말").replace("년 말", "년말") if y else None
                best = (rank, total, items if whole else {}, sent, leased)
        for m in re.finditer(r"총\s*(\d{1,3})\s*대의\s*여객기|화물기\s*(\d{1,3})\s*대", t):
            parts.setdefault("여객기" if m.group(1) else "화물기", _count(m.group(1) or m.group(2)))
        if not seats:
            for rows, _, _ in _tables(doc[a:b]):
                if rows and re.search(r"기종", " ".join(rows[0])) and re.search(r"좌석", " ".join(rows[0])):
                    for r in rows[1:]:
                        n = next((c for c in r if re.match(r"[AB]\d{3}", c.strip())), None)
                        st = next((c for c in r if re.search(r"\d+\s*석", c)), None)
                        if n:
                            seats.append({"name": _aircraft_name(n), "seats": st})
                    break
    if not best:
        return None
    _, total, items, quote, leased = best
    out = {"kind": "aircraft", "what": "보유 항공기", "unit": "대", "current": total, "prior": None, "change": None,
           "asof": asof, "quote": quote[-300:]}
    if items:
        by = {re.sub(r"\W", "", s["name"]).lower(): s["seats"] for s in seats}
        out["items"] = [{"name": n, "count": c, **({"seats": by[k]} if by.get(k := re.sub(r"\W", "", n).lower()) else {})}
                        for n, c in sorted(items.items(), key=lambda x: -x[1])]
    else:
        if parts and sum(parts.values()) == total:
            out["items"] = [{"name": n, "count": c} for n, c in parts.items()]
        if seats:
            out["models"] = seats
    if leased:
        out["tenure"] = [{"name": "리스", "count": total}]
    orders = _aircraft_orders(doc)
    if orders:
        out["orders"] = orders
    return out


def _aircraft_orders(doc: str) -> dict | None:
    """도입 예정: '항공기 27대의 구매계약' 또는 '총 16대의 항공기를 신규 도입할 계획'."""
    t = _text(doc)
    m = re.search(r"항공기\s*(?:총\s*)?(\d{1,3})\s*대의?\s*구매\s*계약|총\s*(\d{1,3})\s*대의\s*항공기를\s*(?:신규\s*)?도입할", t)
    if not m:
        return None
    sent, _ = _sentence(t, m.start(), m.end())
    return {"count": _count(m.group(1) or m.group(2)), "quote": sent[-220:]}


_SHIP_DAYS = re.compile(r"(?:운항|가동)\s*가능\s*일수")


def _ships_by_days(body: str) -> dict | None:
    """운항가능일수 ÷ 365 = 그해 평균 운항 척수 (사선 + 용선). 각주가 '(사선척수 x 365일) + 용선 운항일수'로 정의한다."""
    best = None
    for rows, _, _ in _tables(body):
        head = rows[0]
        cols = [i for i, c in enumerate(head) if _SHIP_DAYS.search(re.sub(r"\s+", "", c))]
        if not cols:
            continue
        items, tot = [], None
        for r in rows[1:]:
            vals = _nums(r)[:len(cols)]
            if not vals or vals[0] < 366:  # 365 하나뿐이면 척수가 아니라 1척당 일수다 (대한해운)
                continue
            name = re.sub(r"\s+", "", [c for c in r if c.strip() and _num(c) is None][-1]) if any(_num(c) is None for c in r) else ""
            row = {"name": name, "count": round(vals[0] / 365, 1)}
            if len(cols) > 1 and len(vals) > 1:
                row["prior"] = round(vals[1] / 365, 1)
            if re.search(r"합계|총계", name):
                tot = row
            else:
                items.append(row)
        if items and (best is None or len(cols) > best[0]):
            best = (len(cols), items, tot)
    if not best:
        return None
    _, items, tot = best
    cur = tot["count"] if tot else round(sum(x["count"] for x in items), 1)
    prv = tot.get("prior") if tot else (round(sum(x["prior"] for x in items), 1) if all("prior" in x for x in items) else None)
    return {"what": "평균 운항 척수", "current": cur, "prior": prv, "items": items,
            "basis": "운항가능일수 ÷ 365일" + (" (사선 + 용선)" if re.search(r"사선\s*척수?.{0,40}용선", _text(body)) else "")}


def _ships_table(body: str) -> dict | None:
    """'선대현황' 표: 둘째 줄이 선종 이름, 데이터 줄 끝이 선종별 척수와 계 (HMM)."""
    for rows, before, _ in _tables(body):
        head = " ".join(rows[0])
        if not re.search(r"선대\s*현황|보유\s*선박|선박\s*보유", head) or len(rows) < 3:
            continue
        kinds = [re.sub(r"\s+", "", c) for c in rows[1]]
        if not kinds or not all(re.search(r"선$|선\(", c) for c in kinds):
            continue
        agg = [0] * len(kinds)
        ok = False
        for r in rows[2:]:
            v = _nums(r)
            if len(v) < len(kinds) + 1 or re.search(r"합\s*계", r[0]) or sum(v[-len(kinds) - 1:-1]) != v[-1]:
                continue
            agg = [x + int(y) for x, y in zip(agg, v[-len(kinds) - 1:-1])]
            ok = True
        if ok:
            return {"what": "보유 선박", "current": sum(agg), "prior": None,
                    "items": [{"name": n, "count": c} for n, c in zip(kinds, agg)],
                    "basis": "선대현황 표" + (" (용선 제외)" if re.search(r"용선\s*(?:선박)?\s*제외", before[-120:]) else "")}
    return None


def _charters(doc: str) -> list[dict] | None:
    """'선박명 | 계약상대방 | 계약내용' 표: 용선 형태별 척수 (KSS해운: 국적취득조건부 나용선·나용선·정기용선)."""
    for a, b, t in sections(doc):
        for rows, _, _ in _tables(doc[a:b]):
            h = [re.sub(r"\s+", "", c) for c in rows[0]] if rows else []
            if len(h) < 3 or not re.search(r"선박명|선명", h[0]) or not re.search(r"계약(?:내용|형태|종류|구분)", h[-1]):
                continue
            cnt: dict[str, int] = {}
            for r in rows[1:]:
                k = re.sub(r"\s*계약$", "", re.sub(r"\s+", " ", r[-1]).strip())
                if "용선" in k:
                    cnt[k] = cnt.get(k, 0) + 1
            if cnt:
                return [{"name": k, "count": v} for k, v in sorted(cnt.items(), key=lambda x: -x[1])]
    return None


def _ship_orders(doc: str) -> dict | None:
    """신조 발주: '계약체결일 | 선종 | 척수' 표, 없으면 '벌크선 6척 등 총 14척의 선박건조계약' 문장."""
    for a, b, title in sections(doc):
        if re.search(r"주석", title):
            continue
        for rows, _, _ in _tables(doc[a:b]):
            h = [re.sub(r"\s+", "", c) for c in rows[0]] if rows else []
            if "선종" not in h or "척수" not in h or not any(re.search(r"선가|조선소", c) for c in h):
                continue
            i, j = h.index("선종"), h.index("척수")
            agg: dict[str, int] = {}
            for r in rows[1:]:
                n = _num(r[j]) if len(r) == len(h) else None
                if n and "계" != r[i].strip()[-1:]:
                    agg[re.sub(r"\s+", "", r[i])] = agg.get(re.sub(r"\s+", "", r[i]), 0) + int(n)
            if agg:
                return {"count": sum(agg.values()), "items": [{"name": k, "count": v} for k, v in sorted(agg.items(), key=lambda x: -x[1])]}
    t = _text(doc)
    m = re.search(r"((?:[가-힣A-Z]+선\s*\d+\s*척[,\s]*)+)등?\s*총\s*(\d+)\s*척의\s*선박\s*건조\s*계약", t)
    if not m:
        return None
    items = [{"name": n, "count": _count(c)} for n, c in re.findall(r"([가-힣A-Z]+선)\s*(\d+)\s*척", m.group(1))]
    out = {"count": _count(m.group(2)), "quote": _sentence(t, m.start(), m.end())[0][-220:]}
    return {**out, "items": items} if sum(x["count"] for x in items) == out["count"] else out


def ship_fleet(doc: str) -> dict | None:
    """선대: 보유 선박 표 → 운항가능일수에서 계산한 평균 척수 → '관리중인 선박 총 55척' 문장 순."""
    body = _section(doc, r"원재료\s*및\s*생산설비")
    out = _ships_table(body) or _ships_by_days(body)
    if not out:
        t = _text(doc)
        m = re.search(r"(관리|운항|운영|보유)\s*(?:중인|하고\s*있는)\s*(?:사선\s*)?선박(?:은|는|이)?\s*총\s*(\d{1,3})\s*척", t)
        if m:
            out = {"what": m.group(1) + " 선박", "current": _count(m.group(2)), "prior": None,
                   "basis": "사업보고서 문장", "quote": _sentence(t, m.start(), m.end())[0][-300:]}
    tenure, orders = _charters(doc), _ship_orders(doc)
    if not out and not (tenure or orders):
        return None
    out = out or {"what": "용선 계약 선박" if tenure else "발주 선박", "current": sum(x["count"] for x in tenure) if tenure else orders["count"], "prior": None}
    out = {"kind": "vessel", "unit": "척", **out}
    out["change"] = round(out["current"] / out["prior"] - 1, 4) if out.get("prior") else None
    if tenure:
        out["tenure"] = tenure
    if orders:
        out["orders"] = orders
    return out


def fleet_for(doc: str, induty: str | None) -> dict | None:
    """업종코드가 해운·항공이면 구성까지, 그 밖에는 운항능력 문장만 읽는다 (다른 업종의 '총 N대'를 기단으로 읽지 않게)."""
    code = str(induty or "")
    if code.startswith("51"):
        return aircraft_fleet(doc)
    old = fleet(doc)
    if code.startswith("50"):
        new = ship_fleet(doc)
        if new and old:
            return {**new, "capacity": {k: old[k] for k in ("what", "unit", "current", "prior", "change", "quote")}}
        return new or old
    return old


def lease_commitments(doc: str) -> dict | None:
    """운용리스(용선) 향후 최소리스료 합계, 자산별 (선박·컨테이너…). 셀에 'USD 668,123,…' 처럼 통화가 붙어 있으면 그 통화."""
    for rows, ctx, k in _doc_tables(doc, lambda f: re.search(r"합\s*계", f) is not None,
                                    lambda c: re.search(r"최소\s*리스료", c[-250:]) is not None, limit=3):
        head = next((r for r in rows[:3] if len(r) >= 2 and all(_num(c) is None for c in r[1:])), None)
        tot = next((r for r in rows if r and re.search(r"합\s*계", r[0])), None)
        if not head or not tot or len(head) < 2:
            continue
        cols = []
        for name, cell in zip(head[1:], tot[1:]):
            v = _num(re.sub(r"[A-Za-z$\s]", "", cell))
            if v is None:
                continue
            cur = "USD" if re.search(r"USD|\$", cell) else "KRW"
            cols.append({"asset": re.sub(r"\s+", "", name), "value": v * (1 if cur == "USD" else k), "currency": cur})
        near = next((r for r in rows[1:] if r and re.search(r"1\s*년\s*이내|\d{4}\s*년$", r[0].strip())), None)
        if cols:
            if near:
                for c, cell in zip(cols, near[1:]):
                    v = _num(re.sub(r"[A-Za-z$\s]", "", cell))
                    c["within_1y"] = v * (1 if c["currency"] == "USD" else k) if v is not None else None
            return {"items": cols}
    return None


def inventory_lcm(doc: str) -> dict | None:
    """일반기업회계기준 감사보고서의 '저가법 평가' 표: 취득원가 vs 저가법 평가액 (해운의 저장품 = 연료유)."""
    for rows, ctx, k in _doc_tables(doc, lambda f: re.search(r"취득\s*원가", f) and re.search(r"저가법|평가\s*액", f), limit=2):
        data = [r for r in rows if len(_nums(r)) >= 4]
        if not data:
            continue
        gross = sum(_nums(r)[0] for r in data) * k
        net = sum(_nums(r)[2] for r in data) * k
        if gross > 0 and net <= gross:
            return {"gross": gross, "net": net, "allowance": gross - net, "ratio": round((gross - net) / gross, 4),
                    "items": [re.sub(r"\(\*\d*\)|\s+", "", _label(r) or "") for r in data][:5]}
    return None


# --------------------------------------------------------------------------- 회사별(중간지주) 보기
def _norm_co(s: str) -> str:
    s = re.sub(r"\(주\)|㈜|주식회사|\(\*\d*\)", "", s or "")
    s = re.split(r"\s*및\s*|\s*외\s*\d*\s*개", s)[0]
    return re.sub(r"\s+", "", s).lower()


def filer_name(doc: str) -> str | None:
    m = re.search(r"<COMPANY-NAME[^>]*>([^<]+)", doc or "")
    return m.group(1).strip() if m else None


def backlog_entities(doc: str) -> list[dict] | None:
    """수주상황 표에 '해당회사' 칸이 있으면 회사별 수주잔고 (한화에어로스페이스: 본체·한화시스템·한화오션·쎄트렉아이).
    연결 숫자 하나로는 중간지주가 무엇을 직접 하는지 안 보인다."""
    body = _section(doc, r"매출\s*및\s*수주|수주\s*상황")
    m = re.search(r"수\s*주\s*(?:상황|현황)", body or "")
    body = body[m.start():] if m else (body or "")
    me = _norm_co(filer_name(doc) or "")
    for rows, before, unit in _tables(body):
        if not rows or not re.search(r"해당\s*회사|회사\s*명|법인\s*명|지배\s*회사|종속\s*회사", " ".join(rows[0][:2])):
            continue
        if not re.search(r"잔고|잔액|수주\s*잔", " ".join(" ".join(r) for r in rows[:2])):
            continue
        _, k = _scale(unit)
        data = [r for r in rows[1:] if _nums(r) and not re.search(r"합\s*계|총\s*계", " ".join(r[:2]))]
        if not data:
            continue
        full = max(len(r) for r in data)
        ents: list[dict] = []
        for r in data:
            if len(r) == full:
                ents.append({"name": re.sub(r"\s+", " ", r[0]).strip(), "value": 0.0, "businesses": []})
                biz = r[1] if len(r) > 1 else ""
            elif ents:
                biz = r[0]
            else:
                continue
            ents[-1]["value"] += (_nums(r)[-1] or 0) * k
            b = re.sub(r"\s+", "", biz)
            if b and _num(biz) is None and b not in ents[-1]["businesses"]:
                ents[-1]["businesses"].append(b)
        if len(ents) < 2:
            continue
        for e in ents:
            e["is_self"] = bool(me) and _norm_co(e["name"]) == me
        return ents
    return None


def _weighted_price(p: dict, mix: dict) -> dict | None:
    """가격 줄을 같은 품목·시장의 매출로 가중 (자동차: 승용·RV·상용 × 내수·수출). 절반 넘게 짝이 맞을 때만."""
    if not p or not mix or not p.get("products"):
        return None
    basis = p.get("products_basis")
    rows = [x for x in p["products"] if x.get("yoy") is not None and (basis is None or x.get("group") in (None, basis))]
    y = mix.get("year")
    pairs = []
    for x in rows:
        nm = re.sub(r"\s+", "", x["name"]).lower()
        it = next((m for m in mix["items"] if (mn := re.sub(r"\s+", "", m["name"]).lower()) and (mn == nm or mn in nm or nm in mn)), None)
        if not it:
            continue
        ch = x.get("channel")
        w = (it.get("by_channel") or {}).get(ch, {}).get(y) if ch and it.get("by_channel") else it["series"].get(y)
        if w and w > 0:
            pairs.append((x, w))
    if len(pairs) < 2 or len(pairs) * 2 < len(rows):
        return None
    tw = sum(w for _, w in pairs)
    return {"yoy": round(sum(x["yoy"] * w for x, w in pairs) / tw, 4), "n": len(pairs), "of": len(rows),
            "weights": [{"name": (("내수 " if x.get("channel") == "dom" else "수출 " if x.get("channel") == "exp" else "") + x["name"]),
                         "share": round(w / tw, 4), "yoy": x["yoy"]} for x, w in pairs]}


# --------------------------------------------------------------------------- 발전 (비상장 발전사 포함)
_POWER_UNIT = re.compile(r"(MWh|GWh|kWh|MW)", re.I)
_PERIOD_COL = re.compile(r"제\s*\d+\s*(?:\([^)]*\))?\s*기|20\d{2}\s*년")
_FUEL = re.compile(r"유연탄|무연탄|석탄|LNG|천연가스|도시가스|목재|우드|펠릿|바이오|중유|경유|등유|연료유|BC유|원전연료|우라늄|SRF|수소|부생가스|PKS|wood\s*chip|LPG", re.I)
_ELEC = re.compile(r"^(?:전기|전력|거래단가|판매단가|정산단가)(?:\(.*)?$")


def _span(row: list[str]) -> str:
    return "|".join(re.sub(r"\s+", "", c) for c in row)


def _oldest_first(rows: list[list[str]]) -> bool:
    """머리글 기간이 과거 → 최근 순서인가 (한국동서발전 가격 표: 제21기 … 제25기)."""
    ns = [int(re.search(r"\d+", m).group()) for row in rows[:2] for c in row for m in _PERIOD_COL.findall(c)[:1]]
    return len(ns) > 1 and ns[0] < ns[-1]


def _power_table(body: str, title: str) -> dict | None:
    """'(1) 생산능력' / '생산실적' 표: 단위(MW·MWh·GWh)는 표 앞이나 한 줄 표에, 숫자는 최근 기간부터 세 칸.
    열(Gcal) 줄은 뺀다. '소계'는 건너뛰고, 전기 '합계'가 없으면 줄을 더한다."""
    on, unit = False, None
    for rows, before, _ in _tables(body):
        b = re.sub(r"\s+", "", before)
        if b:
            tail = b[-60:]
            at = max(tail.rfind(x) for x in ("생산능력", "생산실적", "가동률", "이용률", "설비의현황", "설비현황"))
            if at >= 0 or len(b) > 60:
                on, unit = at >= 0 and tail.startswith(title, at), None
        if not on:
            continue
        head = _span(rows[0])
        u = [x for m in re.findall(r"단위([^)]*)", b[-60:] + "|" + (head if len(rows) == 1 else "")) for x in _POWER_UNIT.findall(m)]
        # 'MW, MWh' 를 같이 적으면 MW 는 설비용량 칸, 기간 칸은 MWh (GS파워)
        unit = next((x for x in u if x.lower() != "mw"), u[0]) if u else unit
        n = sum(1 for c in rows[0] if _PERIOD_COL.search(c))
        if len(rows) < 2 or not n or not unit:
            continue
        k = {"mw": 1, "mwh": 1e-3, "gwh": 1, "kwh": 1e-6}[unit.lower()]
        mw_col = title == "생산능력" and "설비용량" in head
        items, total, heat, mw, mw_total = [], None, False, 0.0, None
        for r in rows[1:]:
            labels = [re.sub(r"\s+", " ", c).strip() for c in r if _num(c) is None and c.strip() not in _DASH]
            if len(r) < n or not labels:
                continue
            vals = [None if c.strip() in _DASH else _num(c) for c in r[-n:]]
            if _oldest_first(rows):
                vals.reverse()
            key = [re.sub(r"\s+|\(\*?\d+\)", "", x) for x in labels]
            if any(re.fullmatch(r"(?:열|난방|열부문|지역난방|스팀|증기)(?:\(.*\)|\*+)?", x) for x in key):
                heat = True
            elif any(re.fullmatch(r"(?:발전|전기|전력|전력부문|발전부문)(?:\(.*\)|\*+)?", x) for x in key):
                heat = False
            if heat or any("소계" in x for x in key) or all(v is None for v in vals):
                continue
            vals = [None if v is None else round(v * k, 3) for v in vals]
            own = _num(r[-n - 1]) if mw_col and len(r) > n else None
            if any(_TOTAL.match(x) for x in key):
                total, mw_total = total or vals, mw_total or own
                continue
            mw += own or 0
            name = next((x for x in reversed(labels) if not re.fullmatch(r"발전|전기|전력|전력부문|발전부문", re.sub(r"\s+", "", x))), labels[-1])
            items.append({"name": re.sub(r"\s*\((?:호기|발전소|개소)별\)", "", name)[:30], "values": vals})
        if not items and not total:
            continue
        summed = [round(sum(i["values"][j] or 0 for i in items), 3) for j in range(n)]
        return {"unit": "MW" if unit.lower() == "mw" else "GWh", "values": total or summed, "items": items[:14],
                **({"mw": mw_total or round(mw, 1)} if mw_total or mw else {})}
    return None


def _power_single(body: str) -> tuple[dict, dict] | None:
    """'구분 | 생산능력 | 생산실적 | 이용률' 한 표에 올해 값만 적는 회사 (삼척블루파워): '1,050MW X 2기 = 2,100MW/h'."""
    for rows, _, _ in _tables(body):
        h = [re.sub(r"\s+", "", c) for c in rows[0]]
        if not {"생산능력", "생산실적", "이용률"} <= set(h):
            continue
        cap, gen = [], []
        for r in rows[1:]:
            if len(r) != len(h):
                continue
            mw = re.findall(r"([\d,.]+)\s*MW", r[h.index("생산능력")])
            mwh = re.search(r"([\d,.]+)\s*MW", r[h.index("생산실적")])
            if mw and mwh:
                name = re.sub(r"\s+", " ", r[0]).strip()[:30]
                cap.append({"name": name, "values": [float(mw[-1].replace(",", ""))]})
                gen.append({"name": name, "values": [round(float(mwh.group(1).replace(",", "")) / 1e3, 3)]})
        if cap:
            tot = lambda xs: [round(sum(x["values"][0] for x in xs), 3)]  # noqa: E731
            return {"unit": "MW", "values": tot(cap), "items": cap}, {"unit": "GWh", "values": tot(gen), "items": gen}
    return None


def _power_price(doc: str) -> list[dict] | None:
    """전기 판매단가(원/kWh), 최근 기간부터: 발전소별로 적으면 발전소마다 한 줄."""
    for a, b, t in sections(doc):
        if not re.search(r"주요\s*제품|원재료\s*및\s*생산설비|매출\s*및\s*수주", t) or re.search("주석", t):
            continue
        ctx = ""
        for rows, before, _ in _tables(doc[a:b]):
            ctx = before[-160:] if before.strip() else ctx
            if len(rows) < 2 or not re.search(r"원\s*/\s*kwh", ctx + " ".join(map(_span, rows[:3])), re.I):
                continue
            on, out = False, []
            for r in rows[1:]:
                key = [re.sub(r"\s+|\*+|\(\*?\d*\)|\(원/kWh\)", "", c) for c in r if _num(c) is None]
                v = _nums(r)
                v = (v[::-1] if _oldest_first(rows) else v)[:3]
                if any(_ELEC.match(k) for k in key):
                    on = True
                elif on and re.search(r"열|난방|LNG|스팀|기타", "".join(key)):
                    break
                if on and v:
                    if not all(20 <= x <= 600 for x in v):
                        break
                    out.append({"name": key[-1] if key else "", "values": v})
            if out:
                return out
    return None


def _fuel_cost(doc: str) -> dict | None:
    """연료 매입액(원): 원재료 현황 표의 품목별 최근 기간 매입액. 매입처만 바뀐 줄(칸이 하나 적다)은 앞 품목에 더한다."""
    body = _section(doc, r"원재료\s*및\s*생산설비")
    for rows, before, unit in _tables(body):
        if not unit or _oldest_first(rows) or not re.search(r"매입(?:/투입)?(?:금)?액", " ".join(map(_span, rows[:2]))):
            continue
        amount = lambda c: _num(re.sub(r"\(\s*[\d.]+\s*%\s*\)", "", c)) if "%" not in c or "(" in c else None  # noqa: E731
        first = next((r for r in rows[1:] if any(_FUEL.search(c) for c in r) and any(amount(c) for c in r)), None)
        if not first:
            continue
        at = len(first) - next(i for i, c in enumerate(first) if amount(c))
        k, agg, name = _scale(unit)[1], {}, None
        for r in rows[1:]:
            got = next((c for c in r if _FUEL.search(c)), None)
            if got:
                name = re.sub(r"\s+", " ", got).strip()[:20]
            elif len(r) != len(first) - 1 or any(re.search(r"합\s*계|기\s*타|^\s*계\s*$", c) for c in r):
                continue
            v = amount(r[-at]) if len(r) >= at else None
            if name and v:
                agg[name] = agg.get(name, 0) + v * k
        if agg:
            return {"value": sum(agg.values()), "items": [{"name": n, "value": v} for n, v in sorted(agg.items(), key=lambda x: -x[1])]}
    return None


def generation(doc: str) -> dict | None:
    """발전사 핵심: 설비용량(MW)·발전량(GWh)·이용률·전기 판매단가·발전량 1kWh 당 연료 매입액."""
    fy = fiscal_year_of(doc)
    body = _section(doc, r"원재료\s*및\s*생산설비")
    cap, gen = _power_table(body, "생산능력"), _power_table(body, "생산실적")
    if not cap and not gen:
        cap, gen = _power_single(body) or (None, None)
    if gen and gen["unit"] != "GWh":
        gen = None
    price, fuel = _power_price(doc), _fuel_cost(doc)
    if not (gen or (cap and price)):
        return None
    ser = lambda vals: {str(int(fy) - i): v for i, v in enumerate(vals) if v} if fy else {}  # noqa: E731
    out: dict = {}
    if cap:
        hours = lambda i: 8784 if fy and (int(fy) - i) % 4 == 0 else 8760  # noqa: E731
        most = [v and (v * hours(i) / 1e3 if cap["unit"] == "MW" else v) for i, v in enumerate(cap["values"])]
        out["capacity"] = {**({"mw": cap["values"][0]} if cap["unit"] == "MW" else {"max_gwh": cap["values"][0], **({"mw": cap["mw"]} if cap.get("mw") else {})}),
                           "series": ser(cap["values"]), "unit": cap["unit"],
                           "items": [{"name": i["name"], "value": i["values"][0]} for i in cap["items"] if i["values"][0]]}
        if gen:
            rate = [g / m if g and m else None for g, m in zip(gen["values"], most)]
            rate = [x if x and x <= 1.02 else None for x in rate]  # 시운전 발전량이 섞인 준공 연도는 100%를 넘는다 (울산GPS)
            if rate and rate[0]:
                out["load_factor"] = {"series": ser([x and round(x, 4) for x in rate]),
                                      "basis": "발전량 ÷ (설비용량 × 연간 시간)" if cap["unit"] == "MW" else "생산실적 ÷ 생산능력 (공시 표)"}
    if gen:
        v = gen["values"]
        out["output"] = {"gwh": v[0], "series": ser(v), "yoy": round(v[0] / v[1] - 1, 4) if len(v) > 1 and v[0] and v[1] else None,
                         "items": [{"name": i["name"], "value": i["values"][0]} for i in gen["items"] if i["values"][0]]}
    if price and len(price) == 1:
        out["price"] = {"value": price[0]["values"][0], "series": ser(price[0]["values"]), "unit": "원/kWh"}
    elif price:
        # 발전소별 단가: 발전량을 아는 해만 발전량으로 가중한다 (이름이 맞지 않으면 대표값을 만들지 않는다)
        w = {re.sub(r"\s+", "", i["name"]): i["values"] for i in (gen or {}).get("items", [])}
        plants = [(p["values"], w.get(re.sub(r"\s+", "", p["name"]))) for p in price]
        avg = []
        for i in range(max(len(p["values"]) for p in price)):
            pairs = [(v[i], g[i]) for v, g in plants if g and i < len(v) and i < len(g) and g[i]]
            avg.append(round(sum(v * g for v, g in pairs) / sum(g for _, g in pairs), 1) if len(pairs) == len(plants) else None)
        out["price"] = {"value": avg[0], "series": ser(avg), "unit": "원/kWh", "basis": "발전량 가중 평균",
                        "items": [{"name": p["name"], "value": p["values"][0]} for p in price]}
    if fuel:
        out["fuel"] = fuel
        if gen and gen["values"][0]:
            per = fuel["value"] / (gen["values"][0] * 1e6)
            if 0 < per < 500:
                out["fuel"]["per_kwh"] = round(per, 1)
    return out


def industry_kpis(doc: str, induty: str | None = None, revenue: float | None = None) -> dict:
    """사업보고서 원문 하나에서 산업 핵심 지표를 모은다. revenue: 연결 매출(원), 수주잔고 ÷ 매출에 쓴다."""
    out: dict = {"version": kpi_version(induty), "fiscal_year": fiscal_year_of(doc)}
    for key, fn in (("backlog", order_backlog), ("utilization", utilization), ("inventory", inventory), ("rd", rd_costs),
                    ("prices", price_trends), ("estimates", contract_estimates), ("loss_provision", loss_provision),
                    ("inventory_allowance", inventory_allowance), ("volume", volume), ("export_share", export_share), ("sales_mix", sales_mix),
                    ("fleet", lambda d: fleet_for(d, induty)), ("lease_commitments", lease_commitments),
                    *((("generation", generation),) if str(induty or "").startswith("35") else ())):
        try:
            v = fn(doc)
        except Exception:  # noqa: BLE001 -- 표 하나가 이상해도 나머지 지표는 남긴다
            v = None
        if v:
            out[key] = v
    if "inventory_allowance" not in out:
        try:
            lcm = inventory_lcm(doc)
        except Exception:  # noqa: BLE001
            lcm = None
        if lcm:
            out["inventory_allowance"] = {"gross": lcm["gross"], "allowance": lcm["allowance"], "ratio": lcm["ratio"],
                                          "by_account": [], "basis": "저가법 평가 (" + ", ".join(lcm["items"]) + ")"}
    try:
        ents = backlog_entities(doc)
    except Exception:  # noqa: BLE001
        ents = None
    if ents:
        out["entities"] = ents
        # 매출 품목의 사업부문이 자회사에만 있으면 그 자회사 표시 (한화에어로스페이스 '해양' = 한화오션)
        for it in (out.get("sales_mix") or {}).get("items", []):
            g = re.sub(r"\s+", "", it.get("group") or "")
            own = [e for e in ents if g and g in e["businesses"]]
            if own and not any(e["is_self"] for e in own):
                it["entity"] = max(own, key=lambda e: e["value"])["name"]
    try:
        w = _weighted_price(out.get("prices"), out.get("sales_mix"))
    except Exception:  # noqa: BLE001
        w = None
    if w:
        pr = out["prices"]
        pr["products_yoy_median"] = pr["products_yoy"]
        pr["products_yoy"] = w["yoy"]
        pr["weighting"] = w
        if pr.get("materials_yoy") is not None:
            pr["gap_pp"] = round((w["yoy"] - pr["materials_yoy"]) * 100, 1)
    b = out.get("backlog")
    if b and b.get("currency") == "KRW" and revenue and revenue > 0:
        out["backlog_years"] = round(b["value"] / revenue, 2)
        if b.get("new_orders"):
            out["book_to_bill"] = round(b["new_orders"] / revenue, 2)
    p = profile(induty, out)
    out["profile"] = {k: p[k] for k in ("id", "name", "labels", "from")}
    # contract_assets 는 엔진 스냅샷(계약자산 ÷ 매출) 값이라 화면이 채운다: 자리만 둔다
    # contract_assets·overseas 는 엔진 스냅샷(계약자산, 지역별 매출) 값이라 화면이 채운다: 자리만 둔다
    out["core"] = [k for k in p["order"] if k in out or k in ("contract_assets", "overseas", "sales_mix")]
    if (out.get("generation") or {}).get("output") and "volume" in out["core"]:
        out["core"].remove("volume")  # 발전사의 생산실적 표는 발전량 카드가 이미 보여 준다
    if ents and any(not e["is_self"] for e in ents) and any(e["is_self"] for e in ents):
        out["core"].insert(0, "entities")  # 중간지주: 회사별로 먼저 본다
    return out
