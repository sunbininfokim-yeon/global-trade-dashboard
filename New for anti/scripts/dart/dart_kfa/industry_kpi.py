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

VERSION = 1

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
            last = m.end()  # 단위만 적힌 한 줄 표
            continue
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
    for rows, before, unit in _tables(body):
        head = " ".join(" ".join(r) for r in rows[:3])
        if not re.search(r"수주\s*잔고|계약\s*잔액|잔여\s*수주|수주\s*잔액", head):
            continue
        sig = repr(rows)
        if sig in seen:  # 연결·별도에 같은 표를 두 번 싣는 회사
            continue
        seen.add(sig)
        cur, k = _scale(unit)
        if currency and cur != currency:
            continue
        currency = cur
        data = [r for r in rows[1:] if _nums(r) and not re.search(r"수주\s*잔고|계약\s*잔액", " ".join(r))]
        totals = [r for r in data if _TOTAL.match(_label(r).replace(" ", "")) or re.search(r"합\s*계", _label(r))]
        if totals:
            v = _nums(totals[-1])[-1]
            parts = [r for r in data if r not in totals]
        else:
            parts = data
            v = sum(_nums(r)[-1] for r in parts)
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
    if re.search(r"비공개|공시하지\s*않|기재를?\s*생략|기재하지\s*않", _text(body)[:20000]):
        note = "일부 계약(방산·비밀유지 등)은 공시에서 빠져 있어 실제 수주잔고보다 작을 수 있음"
    return {"value": total, "currency": currency, "tables": found, "note": note,
            "basis": "수주상황 표 합계" + (f" ({found}개 표 합산, 회사 간 거래 미제거)" if found > 1 else ""),
            "segments": segments[:8]}


# --------------------------------------------------------------------------- 가동률
def utilization(doc: str) -> dict | None:
    body = _section(doc, r"원재료\s*및\s*생산|생산\s*설비|생산\s*및\s*설비")
    if not body:
        return None
    for rows, before, unit in _tables(body):
        head = " ".join(" ".join(r) for r in rows[:2])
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


# --------------------------------------------------------------------------- 업종 → 핵심 지표
# (id, 이름, KSIC 앞자리들, 핵심 지표 순서, 지표 이름 바꾸기)
PROFILES = [
    ("shipbuilding", "조선", ("3111", "3112"), ("backlog", "backlog_years", "utilization", "inventory"),
     {"utilization": "야드 가동률 (작업시간 기준)", "backlog_years": "수주잔고 ÷ 매출 (일감 몇 년치)"}),
    ("construction", "건설", ("41", "42"), ("backlog", "backlog_years", "inventory"),
     {"inventory": "재고자산 (용지·미완성주택 등)"}),
    ("order_machinery", "방산·기계·철도", ("25", "29", "313", "319"), ("backlog", "backlog_years", "utilization", "inventory", "rd"), {}),
    ("semiconductor", "반도체·전자", ("26",), ("inventory", "utilization", "rd"), {}),
    ("pharma", "제약·바이오", ("21",), ("rd", "inventory"), {}),
    ("auto", "자동차·부품", ("30",), ("utilization", "inventory", "rd"), {}),
    ("electric", "전기장비·배터리", ("28",), ("utilization", "inventory", "rd", "backlog"), {}),
    ("materials", "소재 (화학·철강·시멘트)", ("20", "22", "23", "24"), ("utilization", "inventory", "rd"), {}),
    ("retail", "유통·도소매", ("45", "46", "47"), ("inventory",), {"inventory": "재고자산 (회전일수)"}),
    ("transport", "해운·운송", ("49", "50", "51", "52"), ("utilization", "backlog"), {"utilization": "선박·설비 가동률"}),
    ("software", "소프트웨어·인터넷", ("58", "62", "63"), ("rd", "backlog"), {}),
]
_DERIVED = {
    "order_based": ("수주산업 (공시 표로 판단)", ("backlog", "backlog_years", "utilization", "inventory", "rd")),
    "manufacturing": ("제조업 (공시 표로 판단)", ("utilization", "inventory", "rd", "backlog")),
    "general": ("일반", ("inventory", "rd", "backlog", "utilization")),
}
LABELS = {"backlog": "수주잔고", "backlog_years": "수주잔고 ÷ 매출 (년)", "utilization": "가동률",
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


def industry_kpis(doc: str, induty: str | None = None, revenue: float | None = None) -> dict:
    """사업보고서 원문 하나에서 산업 핵심 지표를 모은다. revenue: 연결 매출(원), 수주잔고 ÷ 매출에 쓴다."""
    out: dict = {"version": VERSION, "fiscal_year": fiscal_year_of(doc)}
    for key, fn in (("backlog", order_backlog), ("utilization", utilization), ("inventory", inventory), ("rd", rd_costs)):
        try:
            v = fn(doc)
        except Exception:  # noqa: BLE001 -- 표 하나가 이상해도 나머지 지표는 남긴다
            v = None
        if v:
            out[key] = v
    b = out.get("backlog")
    if b and b.get("currency") == "KRW" and revenue and revenue > 0:
        out["backlog_years"] = round(b["value"] / revenue, 2)
    p = profile(induty, out)
    out["profile"] = {k: p[k] for k in ("id", "name", "labels", "from")}
    out["core"] = [k for k in p["order"] if k in out]
    return out
