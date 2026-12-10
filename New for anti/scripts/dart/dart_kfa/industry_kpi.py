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


def _year_cols(rows, fy):
    for i, r in enumerate(rows[:3]):
        cells = [c for c in r if _PERIOD.search(c)]
        if len(cells) >= 2:
            ys = []
            for j, c in enumerate(cells):
                y = re.search(r"(\d{4})", c)
                ys.append(int(y.group(1)) if y else (fy - j if fy else None))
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
        years = []
        for i, c in enumerate(periods):
            y = re.search(r"(\d{4})", c)
            years.append(int(y.group(1)) if y else (fy - i if fy else None))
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
    ("power_utility", "전력 (발전·판매)", ("35",), ("volume", "prices", "utilization", "inventory"),
     {"volume": "전력 판매량", "prices": "전기 판매단가·연료비", "utilization": "발전설비 가동률"}),
    ("refining", "정유", ("192",), ("prices", "utilization", "inventory"), {"prices": "제품·원유 가격"}),
    ("materials", "소재 (화학·철강·시멘트)", ("20", "22", "23", "24"), ("prices", "utilization", "inventory", "inventory_allowance", "rd"), {}),
    ("retail", "유통·도소매", ("45", "46", "47"), ("inventory",), {"inventory": "재고자산 (회전일수)"}),
    ("airline", "항공", ("511", "512"), ("volume", "prices", "inventory"), {"volume": "수송 실적 (여객 인km)", "prices": "운임·유가"}),
    ("shipping", "해운", ("501", "502"), ("fleet", "utilization", "prices", "volume", "lease_commitments", "inventory_allowance"),
     {"utilization": "선복 가동률", "prices": "운임·연료유 가격", "lease_commitments": "용선 약정 (향후 리스료)", "inventory_allowance": "저장품(연료유) 평가손실"}),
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


def industry_kpis(doc: str, induty: str | None = None, revenue: float | None = None) -> dict:
    """사업보고서 원문 하나에서 산업 핵심 지표를 모은다. revenue: 연결 매출(원), 수주잔고 ÷ 매출에 쓴다."""
    out: dict = {"version": VERSION, "fiscal_year": fiscal_year_of(doc)}
    for key, fn in (("backlog", order_backlog), ("utilization", utilization), ("inventory", inventory), ("rd", rd_costs),
                    ("prices", price_trends), ("estimates", contract_estimates), ("loss_provision", loss_provision),
                    ("inventory_allowance", inventory_allowance), ("volume", volume), ("export_share", export_share), ("sales_mix", sales_mix),
                    ("fleet", fleet), ("lease_commitments", lease_commitments)):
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
    if ents and any(not e["is_self"] for e in ents) and any(e["is_self"] for e in ents):
        out["core"].insert(0, "entities")  # 중간지주: 회사별로 먼저 본다
    return out
