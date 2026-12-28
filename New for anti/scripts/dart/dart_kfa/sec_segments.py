"""미국 10-K 원본 XBRL(인라인 태그에서 뽑은 *_htm.xml)에서 부문·제품·지역별 실적과 주요 고객 비중을 읽는다.

한국판 segments.py 의 미국 짝이고 출력 모양이 같아 화면 표를 같이 쓴다. companyfacts 에는 축(dimension)이 붙은 값이 없어
제출 서류의 인스턴스를 직접 읽는다. 회사 이름·티커 규칙은 없다. 회사마다 다른 태그 방식은 다음으로 다룬다.

* 부문 행은 ConsolidationItemsAxis=OperatingSegments 를 함께 달기도(부문간 거래 포함) 안 달기도(외부 매출) 한다: 따로 모은다.
* 한 축에 소계와 하위 항목이 섞인다(CAT 북미·미국, MSFT 제품/서비스와 제품군): 합이 총매출(또는 부문 합계 행)과
  반올림 오차 안에서 맞는 묶음을 고른다. 시험한 조합 수로 볼 때 우연히 맞을 가능성이 있으면 고르지 않는다.
* 맞는 묶음이 없으면 reconciles: false 로 남긴다. 값을 늘리거나 맞추지 않는다.
"""
from __future__ import annotations

import re
from datetime import date
from itertools import combinations
from math import comb

from .xbrl_notes import parse_instance

KINDS = {"StatementBusinessSegmentsAxis": "segment", "ProductOrServiceAxis": "product", "StatementGeographicalAxis": "geography"}
KIND_LABEL = {"segment": "사업부문", "product": "제품·서비스", "geography": "지역"}
CONSOL = "ConsolidationItemsAxis"
OPERATING = re.compile(r"^(OperatingSegments|ReportableSegments?)Member$")
EXTERNAL = re.compile(r"^OperatingSegments?Excluding\w*Member$")
NEUTRAL = {("StatementOperatingActivitiesSegmentAxis", "SegmentContinuingOperationsMember")}
REVENUE = ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "RevenueFromContractWithCustomerIncludingAssessedTax",
           "SalesRevenueNet", "RevenuesNetOfInterestExpense"]
PRETAX = "IncomeLossFromContinuingOperationsBeforeIncomeTaxes"
# 부문 손익: 앞선 태그부터. 회사 자체 태그는 이름에 Segment 와 이익 단어가 함께 있을 때만.
PROFIT = [("OperatingIncomeLoss", "영업이익"), (PRETAX, "세전이익"), ("NetIncomeLoss", "순이익")]
CUSTOM_PROFIT = re.compile(r"Segment\w*(OperatingIncome|OperatingProfit|Profit|Ebitda|EBITDA|Ebit|EBIT)|(OperatingIncome|Profit|Ebitda|EBITDA)\w*Segment", re.I)
STANDARD_LABEL = {
    "NonUsMember": "미국 외", "AllOtherSegmentsMember": "기타 부문", "CorporateAndOtherMember": "본사·기타", "NorthAmericaMember": "북미", "LatinAmericaMember": "중남미",
    "EuropeMember": "유럽", "EMEAMember": "유럽·중동·아프리카", "AsiaPacificMember": "아시아·태평양", "AsiaMember": "아시아", "AmericasMember": "미주",
    "SouthAmericaMember": "남미", "MiddleEastMember": "중동", "AfricaMember": "아프리카", "ProductMember": "제품", "ServiceMember": "서비스",
    "ServiceOtherMember": "서비스·기타", "ProductAndServiceOtherMember": "기타", "OtherProductsOrServicesMember": "기타"}


def labels_from_linkbase(text: str) -> dict:
    """{멤버 이름: 표준 라벨}. 라벨 파일(_lab.xml)이나, 라벨을 안에 넣은 스키마(.xsd)를 읽는다."""
    out = {}
    for m in re.finditer(r"<(?:link:)?label\b([^>]*)>([^<]*)</(?:link:)?label>", text):
        role = re.search(r'role="[^"]*/(\w+)"', m.group(1))
        name = re.search(r'xlink:label="(?:lab|label|loc)?_?(?:[A-Za-z0-9.-]+_)?([A-Za-z0-9.]+?)(?:_[0-9a-f-]{36})?(?:_(?:label|lbl))?(?:_en-US)?"', m.group(1))
        if name and (not role or role.group(1) == "label") and name.group(1).endswith("Member"):
            body = re.sub(r"\s*\[(Member|Domain)\]\s*$", "", _unescape(m.group(2)).strip())
            if body:
                out.setdefault(name.group(1), body)
    return out


def _unescape(s):
    import html
    return html.unescape(html.unescape(s))


def _label(member: str, labels: dict) -> str:
    local = member.split(":")[-1]
    if member.startswith("country:"):
        return local            # 화면이 ISO 코드를 한국어 나라 이름으로 바꾼다
    if local in STANDARD_LABEL and not (member.split(":")[0] not in ("us-gaap", "srt") and local in labels):
        return STANDARD_LABEL[local]
    text = labels.get(local)
    if text:
        text = re.sub(r"\s+Segments?$", "", text)
        if re.fullmatch(r"\w+Member", text):      # 라벨 자리에 멤버 이름을 그대로 둔 경우 (AVGO)
            text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text[:-6])
        return text.title() if text.isupper() and len(text) > 5 else text
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", re.sub(r"(Segments?)?Member$", "", local)) or local


def _days(c):
    return (date.fromisoformat(c["end"]) - date.fromisoformat(c["start"])).days


def _years(contexts, fye):
    """기간 -> 0(당기)·1(전기)·2(전전기). 52·53주 회계연도도 맞도록 실제 기간 길이로 찾는다."""
    end = date.fromisoformat(fye)

    def back(c):
        if not (c["start"] and c["end"] and 350 <= _days(c) <= 380):
            return None
        gap = (end - date.fromisoformat(c["end"])).days
        return next((n for n in range(3) if abs(gap - 365.25 * n) <= 10), None)
    return {k: back(c) for k, c in contexts.items()}


def _unit(values):
    """표의 반올림 단위: 모든 값을 나누는 가장 큰 10의 거듭제곱 (100만까지)."""
    u = 1
    while u < 1e6 and all(abs(v) % (u * 10) == 0 for v in values):
        u *= 10
    return u


def _cover(values: dict, targets: list) -> tuple | None:
    """합이 target 과 맞는 가장 큰 묶음 (멤버들, target 이름). 전부 쓰는 묶음부터, 하나씩 덜어 가며 찾는다."""
    items = sorted(values.items(), key=lambda kv: -abs(kv[1]))
    n = len(items)
    unit = _unit([v for _, v in items] or [1])
    for name, target in targets:
        if target and abs(sum(v for _, v in items) - target) <= max(0.002 * abs(target), unit * n / 2):
            return tuple(m for m, _ in items), name
    if n > 40:
        return None
    for k in range(1, n - 1):
        for name, target in targets:
            if not target:
                continue
            tol = unit * (n - k) / 2 + 1
            if comb(n, k) > 200_000 or comb(n, k) * 2 * tol / abs(target) > 0.05:
                continue            # 우연히 맞을 수 있을 만큼 조합이 많다
            total = sum(v for _, v in items)
            for drop in combinations(range(n), k):
                if abs(total - sum(items[i][1] for i in drop) - target) <= tol:
                    return tuple(m for i, (m, _) in enumerate(items) if i not in drop), name
    return None


def sec_segments(instance: bytes, *, fiscal_year_end: str, labels: dict | None = None, accession: str | None = None,
                 source_url: str | None = None) -> dict | None:
    labels = labels or {}
    contexts, facts = parse_instance(instance)
    years = _years(contexts, fiscal_year_end)
    face, totals, recon, cells = {}, {}, {}, {}
    customers = {}
    for f in facts:
        ctx = contexts.get(f["context"])
        if not ctx or ctx["typed"]:
            continue
        back = years.get(f["context"])
        try:
            value = float(f["text"])
        except ValueError:
            continue
        dims = {a.split(":")[-1]: m for a, m in ctx["dims"].items()}
        if f["concept"] in ("ConcentrationRiskPercentage1", "ConcentrationRiskPercentage"):
            if back == 0:
                bench, kind, who = (dims.get(a, "").split(":")[-1] for a in ("ConcentrationRiskByBenchmarkAxis", "ConcentrationRiskByTypeAxis", "MajorCustomersAxis"))
                if set(dims) - {"StatementBusinessSegmentsAxis", "ConsolidationItemsAxis"} == {
                        "ConcentrationRiskByBenchmarkAxis", "ConcentrationRiskByTypeAxis", "MajorCustomersAxis"} and re.match(r"(SalesRevenue|RevenueFromContract|Revenue)", bench) and kind == "CustomerConcentrationRiskMember" and who:
                    customers.setdefault(dims["MajorCustomersAxis"], set()).add(value)
            continue
        concept = PRETAX if f["concept"].startswith(PRETAX) else f["concept"]
        balance = concept == "Assets" and ctx["instant"]
        if balance:
            back = {fiscal_year_end: 0}.get(ctx["instant"])
        measure = ("revenue" if concept in REVENUE else "assets" if balance
                   else "op" if concept in dict(PROFIT) or CUSTOM_PROFIT.search(concept) else None)
        if back is None or not measure or not f["unit"] or "share" in f["unit"].lower():
            continue
        dims = {a: m for a, m in dims.items() if (a, m.split(":")[-1]) not in NEUTRAL}
        if not dims:
            if measure == "revenue":
                face.setdefault((concept, back), set()).add(value)
            continue
        consol = dims.pop(CONSOL, None)
        local = consol.split(":")[-1] if consol else None
        variant = "plain" if not consol else "gross" if OPERATING.match(local) else "external" if EXTERNAL.match(local) else "recon"
        if not dims:
            if variant == "gross":
                totals.setdefault((measure, concept, back), set()).add(value)
            elif variant == "recon" and back == 0:
                recon.setdefault((measure, concept), {}).setdefault(local, set()).add(value)
            continue
        if len(dims) != 1 or variant == "recon":
            continue
        (axis, member), = dims.items()
        if axis in KINDS and "Aggregation" not in member:       # 보고부문을 더한 소계 멤버 (CVX, CAT)
            cells.setdefault((KINDS[axis], measure, concept, variant), {}).setdefault(member, {}).setdefault(back, set()).add(value)

    def one(s):
        """한 문맥의 값 하나. 같은 값을 다른 자릿수로 반올림해 두 번 적은 것이면 자세한 쪽, 정말 엇갈리면 None."""
        if not s:
            return None
        if len(s) == 1:
            return next(iter(s))
        fine = min(s, key=lambda v: _unit([v]))
        return fine if all(abs(v - fine) <= _unit([v]) / 2 for v in s) else None
    faces = [v for c in REVENUE if (v := one(face.get((c, 0)))) is not None]
    if not faces:
        return None
    face_revenue = max(faces)

    tables = []
    for (kind, measure, concept, variant), members in cells.items():
        if measure != "revenue":
            continue
        cur = {m: v for m, y in members.items() if (v := one(y.get(0))) is not None}
        if variant == "gross":      # 기타 부문은 통합 축 없이 적는 회사가 있다 (CAT)
            for m, y in cells.get((kind, measure, concept, "plain"), {}).items():
                if m not in cur and m.split(":")[-1] == "AllOtherSegmentsMember" and (v := one(y.get(0))) is not None:
                    cur[m] = v
                    members = {**members, m: y}
        cur = {m: v for m, v in cur.items() if v}
        if len(cur) < 2:
            continue
        own = one(face.get((concept, 0))) or face_revenue
        seg_total = one(totals.get(("revenue", concept, 0))) if kind == "segment" else None
        rec = {k: one(v) for k, v in recon.get(("revenue", concept), {}).items() if one(v)} if kind == "segment" and variant != "external" else {}
        targets = [("segment_total", seg_total)] if seg_total and variant == "gross" else []
        targets += [("income_statement", own)] + ([("income_statement", face_revenue)] if face_revenue != own else [])
        # 조정 항목 중에도 소계가 섞인다(KO 는 부문 합계를 MaterialReconcilingItems 로 적는다): 일부만 더한 경우까지 본다
        rv = list(rec.values())[:6]
        targets += [("income_statement", own - sum(c)) for k in range(1, len(rv) + 1) for c in combinations(rv, k)]
        hit = _cover(cur, targets)
        chosen = hit[0] if hit else tuple(cur)
        tables.append({"kind": kind, "concept": concept, "variant": variant, "chosen": chosen, "members": members, "cur": cur,
                       "ok": hit[1] if hit else None, "own": own, "seg_total": seg_total, "recon": rec})

    def profit(t):
        """고른 부문들에 가장 많이 달린 손익 태그. 같은 수면 PROFIT 순서."""
        order = [c for c, _ in PROFIT]
        best = None
        for (kind, measure, concept, variant), members in cells.items():
            if kind != t["kind"] or measure != "op":
                continue
            got = {m: members[m] for m in t["chosen"] if m in members and one(members[m].get(0)) is not None}
            rank = (len(got), -(order.index(concept) if concept in order else len(order)), variant == t["variant"])
            if len(got) >= 2 and (best is None or rank > best[0]):
                best = (rank, concept, got)
        return best

    out, history = [], {}
    order = {"segment": 0, "product": 1, "geography": 2}
    for kind in order:
        ranked = []
        for t in (t for t in tables if t["kind"] == kind):
            p = profit(t)
            ranked.append(((t["ok"] is not None, p is not None, len(t["chosen"]), t["variant"] == "gross"), t, p))
        if not ranked:
            continue
        _, t, p = max(ranked, key=lambda r: r[0])
        fy = int(fiscal_year_end[:4])
        rows = []
        for m in t["chosen"]:
            y = t["members"][m]
            cur, prior = t["cur"][m], one(y.get(1))
            ops = p[2].get(m, {}) if p else {}
            op, op_prior = one(ops.get(0)), one(ops.get(1))
            assets = next((v for (k, ms, _c, _v), mem in cells.items() if k == kind and ms == "assets" and (v := one(mem.get(m, {}).get(0)))), None)
            row = {"member": m.split(":")[-1], "label": _label(m, labels), "revenue": cur, "revenue_prior": prior, "op": op, "op_prior": op_prior,
                   "assets": assets, "assets_prior": None, "da": None}
            if m.startswith("country:"):
                row["country"] = m.split(":")[-1]
            if prior:
                row["revenue_yoy"] = cur / prior - 1
            if op is not None:
                row["margin"] = op / cur if cur > 0 else None
                if op_prior and op_prior > 0:
                    row["op_yoy"] = op / op_prior - 1
                if assets:
                    row["roa"] = op / assets
            rows.append(row)
            if kind == "segment" and t["ok"]:
                h = {str(fy - n): {k: v for k, v in (("revenue", one(y.get(n))), ("op", one(ops.get(n)))) if v is not None} for n in range(3)}
                h = {k: v for k, v in sorted(h.items()) if v}
                if len(h) >= 2:
                    history[row["label"]] = h
        rows.sort(key=lambda r: -r["revenue"])
        total = sum(r["revenue"] for r in rows)
        for r in rows:
            r["share"] = r["revenue"] / total if total else None
        out.append({"kind": kind, "label": KIND_LABEL[kind], "table": t["concept"], "rows": rows,
                    "has_operating_income": p is not None, "op_concept": p[1] if p else None,
                    "op_label": (dict(PROFIT).get(p[1]) or ("조정 EBITDA" if re.search("ebitda", p[1], re.I) else "부문이익")) if p else None,
                    "has_assets": sum(r["assets"] is not None for r in rows) >= 2, "sum_revenue": total, "total_revenue_reported": t["seg_total"],
                    "reconciling_items": ({"ReconcilingItems": face_revenue - total} if t["ok"] and abs(face_revenue - total) > 0.002 * face_revenue else None),
                    "face_revenue": face_revenue, "reconciles": t["ok"] is not None, "reconciled_against": t["ok"]})
    if not out and not customers:
        return None
    return {"fiscal_year_end": fiscal_year_end, "fs_div": "CFS", "breakdowns": out, "history": history or None, "receipt": accession, "url": source_url,
            "major_customers": sorted(({"name": _label(m, labels), "share": one(v)} for m, v in customers.items()
                                       if one(v) is not None and 0 < one(v) <= 1), key=lambda c: -c["share"]) or None,
            "source": "SEC 10-K 원본 XBRL (부문·매출 구분 주석)"}
