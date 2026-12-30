"""Korea's direct investment, from the Bank of Korea's balance of payments (ECOS).

The world total is monthly (301Y013); the split by partner, the United States included, is annual only (301Y016).
Amounts are net flows in million USD: a year in which more is brought home than sent out is negative. This is what
companies and others actually moved, not the progress of the 350 billion dollar government commitment."""
from __future__ import annotations

from typing import Any, Callable

from . import us_public_series as ups

Points = list[tuple[str, float]]
CARD = "direct_investment"
PAGE = "https://ecos.bok.or.kr/"
MONTHLY, OUT_M, IN_M = "301Y013", "BOPF11000000", "BOPF12000000"
ANNUAL, OUT_A, IN_A = "301Y016", "BF1100000", "BF1200000"
REGIONS = [("미국", "US"), ("동남아", "SEA"), ("EU", "EU"), ("일본", "JP"), ("중국", "CN"), ("중남미", "CSA"), ("중동", "MDA"), ("기타", "ETC")]
TOTAL = "SUM"
LABEL = "한국은행 ECOS"


def requests() -> list[tuple[str, str, tuple[str, ...]]]:
    return [(MONTHLY, "M", (OUT_M,)), (MONTHLY, "M", (IN_M,)), (ANNUAL, "A", (OUT_A, TOTAL)), (ANNUAL, "A", (IN_A, "US")),
            *((ANNUAL, "A", (OUT_A, code)) for _, code in REGIONS)]


def rolling(points: Points, n: int = 12) -> Points:
    """n-month sums in billion USD; a window with a missing month is left out."""
    out = []
    for i in range(n - 1, len(points)):
        a, b = points[i - n + 1][0], points[i][0]
        if (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7]) == n - 1:
            out.append((b, sum(v for _, v in points[i - n + 1:i + 1]) / 1000))
    return out


def build(read: Callable[[str, str, tuple[str, ...]], Points]) -> tuple[Points, list[dict[str, Any]], str]:
    """(card series, panels, a sentence on the United States)."""
    out, back = rolling(read(MONTHLY, "M", (OUT_M,))), rolling(read(MONTHLY, "M", (IN_M,)))
    total = dict(read(ANNUAL, "A", (OUT_A, TOTAL)))
    by = {name: dict(read(ANNUAL, "A", (OUT_A, code))) for name, code in REGIONS}
    us_in = dict(read(ANNUAL, "A", (IN_A, "US")))
    years = sorted(set(total).intersection(*by.values()))
    if len(years) < 5:
        raise ValueError(f"only {len(years)} common years")
    for y in years:
        gap = total[y] - sum(v[y] for v in by.values())
        if abs(gap) > 1:
            raise ValueError(f"regions miss the {y[:4]} total by {gap:,.1f} million USD")
    bn = lambda d, ds: [round(d[x] / 1000, 2) if x in d else None for x in ds]  # noqa: E731
    dates, us, last = [y[:4] for y in years], by["미국"], years[-1]
    share = us[last] / total[last] * 100
    text = f"{last[:4]}년 미국으로 나간 투자는 {us[last] / 100:.0f}억 달러로 전체의 {share:.0f}%입니다(전년 {us[years[-2]] / 100:.0f}억 달러)."
    common = sorted(set(dict(out)) & set(dict(back)))[-120:]
    o, b = dict(out), dict(back)
    src = {"source_url": PAGE, "source_label": LABEL, "unit": "십억 달러"}
    net = "나간 돈에서 되가져온 돈을 뺀 순액이라 회수가 더 많으면 음수가 됩니다."
    return out, [
        {"id": "us", "label": "미국과 주고받은 투자", "type": "bars", "compare_ko": "전년", "asof": dates[-1], "dates": dates, **src,
         "series": [{"label": "한국 → 미국", "values": bn(us, years)}, {"label": "미국 → 한국", "values": bn(us_in, years)}],
         "note_ko": f"{text} 미국 몫은 연간으로만 나옵니다. {net} 정부의 3,500억 달러 대미투자 약속이 얼마나 집행됐는지를 보여주는 통계는 아닙니다."},
        {"id": "region", "label": "지역별", "type": "stack", "compare_ko": "전년", "asof": dates[-1], "dates": dates, **src,
         "series": [{"label": n, "values": bn(by[n], years)} for n, _ in REGIONS], "line": {"label": "합계", "values": bn(total, years)},
         "note_ko": f"한국이 해외에 한 직접투자를 지역별로 나눈 연간 순액입니다. {net}"},
        {"id": "flow", "label": "나간 투자·들어온 투자", "type": "lines", "compare_ko": "전월", "asof": common[-1][:7], "dates": [d[:7] for d in common], **src,
         "series": [{"label": "나간 투자", "values": [round(o[d], 2) for d in common]}, {"label": "들어온 투자", "values": [round(b[d], 2) for d in common]}],
         "note_ko": "전 세계 기준 최근 12개월 합계입니다. 월별 수치는 이후 수정될 수 있습니다."}], text


def spec(text: str) -> ups.Spec:
    return ups.Spec(CARD, "monthly", "bn_usd", "bn1usd", f"한국이 해외에 한 직접투자(순액)의 최근 12개월 합계, 십억 달러입니다. {text} 출처: 한국은행 국제수지(ECOS).",
                    "ecos:301Y013+301Y016", (PAGE,), "monthly", label_ko="해외직접투자 (12개월 합)", chart_type="line")


def put(country: dict[str, Any], points: Points, panels: list[dict[str, Any]], text: str, retrieved_at: str) -> bool:
    s = spec(text)
    patch = ups.build_patch(s, points, retrieved_at=retrieved_at)
    changed = ups.ensure_card(country, CARD, "fx", s)
    ind = next(i for i in country["indicators"] if i["id"] == CARD)
    changed = ups.apply_patch(ind, patch) or changed
    ups.sync_chips(country, {CARD: ind}, {CARD})
    ui = {**(ind.get("ui") or {}), "first_panel": "us"}
    if ind.get("panels") != panels or ind.get("ui") != ui:
        ind["panels"], ind["ui"], changed = panels, ui, True
    ups.refresh_status_summary(country)
    return changed
