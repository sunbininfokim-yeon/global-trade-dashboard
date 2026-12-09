"""종속기업·관계기업 요약재무 -- recognised by what a table contains, not by its caption.

The caption-driven reader in subsidiaries.py misses filers that title the
note differently (㈜LG: '종속기업투자의 내역' with 요약재무현황 columns inside
the ownership table; 관계기업 및 공동기업의 재무상태 / 손익항목). This engine
asks two questions of every table in the filing instead:

1. Does one axis list the filer's own investees?  The vocabulary of investee
   names comes from the same filing: every table whose header carries 지분
   (종속기업 현황, 관계기업투자 내역 ...) plus the IX. 계열회사 member list.
   Whether a name is a 종속기업 or a 관계기업 is read from that table's own
   header/caption, never from a hand-made list.
2. Does the other axis carry financial measures (자산·부채·자본·매출·영업손익·
   순손익)?  At least one balance or profit measure is required, which keeps
   특수관계자 거래 tables (매출·매입 only) out.

Orientation (회사가 행 / 열), the 단위 row (inside or before the table), and
the period (explicit '(당기말)' label, else the 당기 → 전기 order) are read
from the table and its immediate surroundings. The first appearance of an
investee wins: 사업보고서 notes come before the attached audit reports, and
the 연결 notes before the 별도 ones.

Every figure is the investee's own stand-alone number (before intra-group
eliminations). For 관계기업 that is 100% of the associate, not the filer's
share -- `look_through` multiplies by the stated 지분율 and says so.
"""
from __future__ import annotations

import re
from collections import Counter

from .regulatory_capital import number, unit_scale
from .subsidiaries import COUNTRY, _clean_name, _measure, _tall, group_from_report, report_tables
from .subsidiaries import _key as _base_key

LEGAL_TAIL = re.compile(r"(co|inc|ltd|llc|corp|corporation|limited|pte|gmbh|sa|bv|plc|jsc|sdnbhd|tbk)+$")


def _key(name: str) -> str:
    """Name key; 'Hanil Development,Inc' and 'Hanil Development' are one company."""
    k = _base_key(name).replace("&", "").replace("'", "")
    return LEGAL_TAIL.sub("", k) or k

KIND = re.compile(r"(관계\s*기업|공동\s*기업|공동\s*지배\s*기업|조인트\s*벤처)|(종속\s*기업|종속\s*회사|연결\s*대상|연결\s*실체에\s*포함)")
BALANCE_OR_PROFIT = {"assets", "liabilities", "equity", "net_income", "op"}
# applied to a name with spaces removed: periods, totals and segment labels are not investees
PERIODISH = re.compile(r"^(제\d+|당기|전기|전전기|\d{4}(년|\.|$)|합계|소계|총계|계$|구분|금액|증감|차이|주석|연결조정|조정|내부거래|기타$|단위)"
                       r"|부문$|사업부$|연간$")
PCT_HEAD = re.compile(r"지분\s*율|지분\s*\(|지분\s*비율|소유\s*지분|유효\s*지분|보유\s*지분율")
CAPTION = re.compile(r"(종속|관계|공동)\s*(기업|회사).{0,40}(요약|재무\s*(정보|현황|상태)|손익\s*(항목|정보)|경영\s*성과)"
                     r"|요약\s*재무.{0,30}(종속|관계|공동)")
SHARE_CLASS = re.compile(r"\s*(\(\s*(우|보통|우선)\s*\)|(보통주|우선주|보통|우선|종류주)(식)?)\s*$")
GROUP_SUFFIX = re.compile(r"\s*(와|과|및)\s*그\s*종속(기업|회사)(들)?\s*$")
LABEL = re.compile(r"(?:[<\[(（]\s*|\(\d\)\s*|\d\)\s*|^\s*|\s)(당기|전기)(말)?\s*[>\])）]?\s*$")
UNIT_TAIL = re.compile(r"[(（]?\s*단위\s*[:：][^)）]*[)）]?\s*$")


def _kind(text: str) -> str | None:
    """The kind named last in `text` (closest to the table)."""
    last = None
    for m in KIND.finditer(text or ""):
        last = "associate" if m.group(1) else "subsidiary"
    return last


def _label(before: str) -> str | None:
    tail = UNIT_TAIL.sub("", before.rstrip()).rstrip()
    m = LABEL.search(tail[-25:])
    return None if not m else ("prior" if m.group(1) == "전기" else "current")


def _name(cell: str) -> str:
    return SHARE_CLASS.sub("", GROUP_SUFFIX.sub("", _clean_name(cell)))


def _m(cell: str) -> str | None:
    """Measure of a header cell; '당기매출액' / '전기손익' / '자산총액' included."""
    c = re.sub(r"^(당기|전기)(말)?", "", cell.replace(" ", ""))
    if re.fullmatch(r"(순)?손익|순이익|순손실", c):
        return "net_income"
    c = re.sub(r"^(자산|부채|자본)총액$", r"\1총계", c)
    return _measure(c)


def _header_period(rows: list[list[str]]) -> str | None:
    """'전기매출액 / 전기손익' headers (하이트진로) name the period themselves."""
    cells = [c.replace(" ", "") for r in rows[:3] for c in r]
    # '당기순이익' is a measure name, not a period: only 당기/전기 + 매출·손익·자산·부채·자본
    pri = sum(bool(re.match(r"전기(말)?(매출|손익$|자산|부채|자본)", c)) for c in cells)
    cur = sum(bool(re.match(r"당기(말)?(매출|손익$|자산|부채|자본)", c)) for c in cells)
    return "prior" if pri > cur else "current" if cur > pri else None


def _wide(rows: list[list[str]], scale: float) -> dict:
    """Investees as rows. Measure headers are aligned from the right: the header
    rows of a combined ownership + 요약재무 table (㈜LG) are shorter than the
    data rows because 소재지·지분율 headers span two rows."""
    data = [r for r in rows if len(r) >= 3 and sum(number(c) is not None for c in r[1:]) >= 2]
    if not data:
        return {}
    width = Counter(len(r) for r in data).most_common(1)[0][0]
    first = rows.index(data[0])
    best, best_n = None, 1
    for hr in rows[:first]:
        cells = [c.replace(" ", "") for c in hr]
        if len(cells) > width:
            continue
        keys = [_m(c) for c in cells]
        if len(cells) == width:
            keys = [None] + keys[1:]
        else:
            keys = [None] * (width - len(cells)) + keys
        n = sum(k is not None for k in keys)
        if n > best_n:
            best, best_n = keys, n
    if not best:
        return {}
    items = {}
    for r in data:
        name = _name(r[0])
        if len(r) != width or not name or number(name) is not None or PERIODISH.search(name.replace(" ", "")):
            continue
        for k, c in zip(best[1:], r[1:]):
            if k and number(c) is not None:
                items.setdefault(name, {}).setdefault(k, number(c) * scale)
    return items


def _ownership_rows(rows: list[list[str]]) -> list[tuple[str, float, str | None]]:
    """(name, 지분율 fraction, business) from a table whose header carries 지분."""
    hdr = [c.replace(" ", "") for c in rows[0]]
    pct_col = next((i for i, c in enumerate(hdr) if PCT_HEAD.search(c) and "비지배" not in c), None)
    biz_col = next((i for i, c in enumerate(hdr) if re.search(r"영업|업종|사업", c)), None)
    biz_from_end = len(hdr) - 1 - biz_col if biz_col is not None else None
    # '투자회사 | 피투자회사 | ...' (아모레퍼시픽홀딩스): the investee is the second column;
    # the 투자회사 cell spans rows, so count it from the right
    name_from_end = None
    if "피투자회사" in hdr:
        name_from_end = len(hdr) - hdr.index("피투자회사")
    out, prev_biz, raw = [], None, []
    for r in rows[1:]:
        if name_from_end is not None:
            if len(r) < name_from_end:
                continue
            r = r[len(r) - name_from_end:]
        if len(r) < 2 or not r[0] or number(r[0]) is not None:
            continue
        name = _name(r[0])
        if not name or PERIODISH.search(name.replace(" ", "")):
            continue
        pct = None
        off = len(hdr) - name_from_end if name_from_end is not None else 0
        if pct_col is not None and len(r) == len(hdr) - off and 0 <= pct_col - off < len(r):
            v = number(r[pct_col - off])
            pct = v if v is not None and 0 < v <= 100 else None
        if pct is None:
            pct = next((number(c) for c in r[1:] if number(c) is not None and 0 < number(c) <= 100
                        and re.fullmatch(r"\(?[\d.]+\)?%?", c.replace(" ", ""))), None)
        if pct is None:
            continue
        raw.append((name, pct, r))
    # some filers state 지분율 as a fraction (효성: 1.0000 / 0.5402)
    fraction = raw and all(p <= 1 for _, p, _ in raw) and any("." in c for _, _, r in raw for c in r[1:] if number(c) is not None and number(c) <= 1)
    for name, pct, r in raw:
        if fraction:
            pct *= 100
        biz = r[-1 - biz_from_end] if biz_from_end is not None and biz_from_end < len(r) - 1 else None
        biz = biz if biz and number(biz) is None and not COUNTRY.fullmatch(biz) else None
        if biz and re.fullmatch(r"[〃\"″'']+|상동|동일", biz.strip()):
            biz = prev_biz
        if biz and (biz.strip() in ("-", "") or re.search(r"㈜|\(주\)|주식회사|Inc\b|Ltd|Co\.|Corp|LLC|GmbH|B\.V|S\.A|\d{1,2}월", biz)):
            biz = None
        prev_biz = biz or prev_biz
        out.append((name, pct / 100, biz))
    return out


def vocabulary(tables: list[dict], members: list[dict] | None = None) -> dict:
    """name key -> {name, kind, ownership, business} for every investee the
    filing names in a 지분율 table; group members are added kind-less.

    Pass 1 reads the notes' own 종속기업 / 관계기업 tables (one kind named in
    the header or the sentence before it). Pass 2 only fills gaps: tables that
    name both kinds (종속기업, 관계기업, 공동기업투자의 내역) and the standard
    XII. 타법인출자 현황 table (출자목적 / 최초취득). Any other table with a
    지분 column (유상증자 전후 지분, 투자회사→피투자회사 출자 관계) is not a list
    of the filer's investees and is ignored."""
    vocab, later = {}, []
    for t in tables:
        rows = [r for r in t["rows"] if any(r)]
        if len(rows) < 2:
            continue
        head = " ".join(" ".join(r) for r in rows[:2])
        flat = head.replace(" ", "")
        # 비지배지분율 tables list subsidiaries with the OUTSIDE share (동원시스템즈 16.65%)
        if not PCT_HEAD.search(flat.replace("비지배지분", "")):
            continue
        near = t["before"][-120:]
        both = lambda x: bool(re.search(r"종속", x)) and bool(re.search(r"관계|공동", x))
        if re.search(r"출자목적|최초취득", flat) or both(head) or both(near):
            later.append(rows)
            continue
        kind = _kind(head) or _kind(t["before"][-250:])
        if kind:
            _add(vocab, rows, kind)
    for rows in later:
        _add(vocab, rows, None)
    for m in members or []:
        k = _key(m.get("name") or "")
        if k and k not in vocab:
            vocab[k] = {"name": m["name"], "kind": None, "ownership": None, "business": None}
    return vocab


def _add(vocab: dict, rows: list, kind: str | None) -> None:
    for name, own, biz in _ownership_rows(rows):
        k = _key(name)
        if not k:
            continue
        slot = vocab.get(k)
        if slot is None:
            vocab[k] = {"name": name, "kind": kind, "ownership": own, "business": biz}
        else:
            slot["kind"] = slot["kind"] or kind
            slot["ownership"] = slot["ownership"] if slot["ownership"] is not None else own
            slot["business"] = slot["business"] or biz


def _lookup(vocab: dict, key: str) -> dict | None:
    if key in vocab:
        return vocab[key]
    if len(key) >= 4:
        return next((v for k, v in vocab.items() if len(k) >= 4 and (k.startswith(key) or key.startswith(k))), None)
    return None


def summary_tables(doc: str, tables: list[dict] | None = None, vocab: dict | None = None) -> list[dict]:
    tables = tables if tables is not None else list(report_tables(doc))
    vocab = vocab if vocab is not None else vocabulary(tables)
    out, last = [], {}
    scale_seen = None
    for t in tables:
        rows = [r for r in t["rows"] if any(c for c in r)]
        unit_rows = [r for r in rows if len(r) == 1 and "단위" in r[0]]
        rows = [r for r in rows if r not in unit_rows]
        scale = (unit_scale(" ".join(r[0] for r in unit_rows)) if unit_rows else None) or unit_scale(t["before"][-200:])
        items = _wide(rows, scale or 1) or _tall(rows, scale or 1)
        if not items:
            continue
        measures = {k for v in items.values() for k in v}
        if len(measures) < 2 or not measures & BALANCE_OR_PROFIT:
            continue
        names = list(items)
        if all(PERIODISH.match(n.replace(" ", "")) for n in names):
            continue
        hits = [h for h in (_lookup(vocab, _key(n)) for n in names) if h]
        ctx = _kind(t["before"][-300:])
        # without a single known investee, only a caption that ties 종속/관계기업 to
        # 요약재무 counts -- a 영업부문 table after a sentence mentioning 종속기업 does not
        cap = t["before"][-200:]
        if not hits and not (ctx and CAPTION.search(cap) and not re.search(r"영업\s*부문|부문\s*별", cap)):
            continue
        kinds = Counter(h["kind"] for h in hits if h.get("kind"))
        head = " ".join(" ".join(r) for r in rows[:3]).replace(" ", "")
        kind = "investee" if re.search(r"출자목적|최초취득", head) else kinds.most_common(1)[0][0] if kinds else ctx
        if not kind and not hits:
            continue
        kind = kind or "investee"
        if scale is None:
            if scale_seen is None:
                continue
            scale = scale_seen
            items = _wide(rows, scale) or _tall(rows, scale)
        label = _header_period(rows) or _label(t["before"])
        prev = last.get(kind)
        if label:
            period = label
        elif re.search(r"다음과\s*같습니다\.?\s*$", UNIT_TAIL.sub("", t["before"].rstrip()).rstrip()) or prev is None \
                or t["start"] - prev["end"] >= 1500:
            period = "current"
        else:
            period = "prior" if prev["period"] == "current" else "current"
        scale_seen = scale
        last[kind] = {"period": period, "end": t["end"]}
        # a row the filing never lists as an investee survives only in a table
        # that is mostly investees (한일 '크래머리'); segment rows (식품, 소주) do not
        if hits and len(hits) < len(names) / 2:
            items = {n: v for n, v in items.items() if _lookup(vocab, _key(n))}
        out.append({"kind": kind, "period": period, "scale": scale, "rows": items, "start": t["start"],
                    "matched": len(hits)})
    return out


def entities(doc: str, *, period_end: str, receipt: str | None = None,
             consolidated_revenue: float | None = None) -> dict | None:
    tables = list(report_tables(doc))
    group = group_from_report(doc)
    vocab = vocabulary(tables, (group or {}).get("members"))
    found = summary_tables(doc, tables, vocab)
    cur, prior = {}, {}
    for t in found:
        bucket = cur if t["period"] == "current" else prior
        for name, vals in t["rows"].items():
            name = _name(name)
            if not name or PERIODISH.search(name.replace(" ", "")):
                continue
            v = _lookup(vocab, _key(name)) or {}
            kind, basis = v.get("kind") or t["kind"], "공시 표"
            if kind == "investee":
                # neither the table nor the filing's 지분 tables say which kind: K-IFRS
                # presumptions (지배력 > 50%, 유의적 영향력 >= 20%) on the stated 지분율
                own = v.get("ownership")
                kind = None if own is None else "subsidiary" if own > 0.5 else "associate" if own >= 0.2 else None
                basis = "지분율로 추정"
                if kind is None:
                    continue
            k = (kind, _key(name))
            slot = bucket.setdefault(k, {"name": name, "vals": {}, "kind_basis": basis})
            for m, v in vals.items():
                slot["vals"].setdefault(m, v)
    rows = []
    for (kind, k), slot in cur.items():
        r = slot["vals"]
        if not ({"revenue", "net_income", "assets"} & set(r)):
            continue
        p = (prior.get((kind, k)) or {}).get("vals", {})
        v = _lookup(vocab, k) or {}
        own = v.get("ownership")
        row = {"name": slot["name"], "kind": kind, "kind_basis": slot["kind_basis"], **r, "revenue_prior": p.get("revenue"),
               "net_income_prior": p.get("net_income"), "ownership": own, "business": v.get("business")}
        rev, pr = r.get("revenue"), p.get("revenue")
        row["revenue_yoy"] = (rev / pr - 1) if rev is not None and pr else None
        row["net_margin"] = (r["net_income"] / rev) if r.get("net_income") is not None and rev else None
        row["to_consolidated_revenue"] = (rev / consolidated_revenue) if rev is not None and consolidated_revenue and kind == "subsidiary" else None
        row["revenue_look_through"] = rev * own if rev is not None and own is not None else None
        rows.append(row)
    if not rows:
        return None
    rows.sort(key=lambda x: (x["kind"] != "subsidiary", -(x.get("revenue") or 0)))
    return {"period_end": period_end, "receipt": receipt, "rows": rows,
            "has_prior": bool(prior), "consolidated_revenue": consolidated_revenue,
            "counts": {"subsidiary": sum(r["kind"] == "subsidiary" for r in rows),
                       "associate": sum(r["kind"] == "associate" for r in rows),
                       "with_ownership": sum(r["ownership"] is not None for r in rows),
                       "vocabulary": len(vocab)},
            "basis": "사업보고서 주석의 종속기업·관계기업 요약재무 표 — 표 제목이 아니라 표 내용(공시된 투자회사 이름 × 재무 항목)으로 찾음. "
                     "각 회사의 별도 기준 100% 수치(내부거래 제거 전)이며, 관계기업은 연결 매출에 포함되지 않습니다. "
                     "지분 반영 매출 = 매출 × 공시 지분율."}
