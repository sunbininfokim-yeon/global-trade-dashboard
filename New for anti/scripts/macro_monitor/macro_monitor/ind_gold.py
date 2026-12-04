"""India gold: the rupee gold price, how far it sits below its 12-month high, and what that does to gold-loan LTVs.

Gold loans are lent against jewellery at a capped loan-to-value, and the cap must hold for the life of the loan
(RBI (Lending Against Gold and Silver Collateral) Directions, 2025, in force 2026-04-01):
    loan up to Rs 2.5 lakh: 85%   Rs 2.5-5 lakh: 80%   above Rs 5 lakh: 75%
A loan written at the cap when gold was at its 12-month high now sits at  cap x high / today.
That is the worst case among loans still outstanding (gold loans are mostly 6-12 months), not the
average loan book, which nobody publishes in machine-readable form.

Price: COMEX gold (Yahoo GC=F, USD/oz) x USD/INR (Yahoo INR=X), per 10 g -- the international parity
price. The domestic price adds import duty and GST, which move the level but barely the percentage fall.

Not here, and why: the outstanding gold-loan balance. RBI publishes bank 'loans against gold jewellery' in
the Sectoral Deployment of Bank Credit workbook, but rbidocs.rbi.org.in answers automated readers with a
captcha; NBFC gold-loan books (the larger part) are only in company filings. The release text is linked.
"""

from __future__ import annotations

import json
import time
import urllib.parse
from datetime import date, timedelta

from .live_overlay import _curl

GRAMS_PER_OZ = 31.1035
CAPS = ((85, "≤₹2.5 lakh 대출 (상한 85%)"), (80, "₹2.5~5 lakh (상한 80%)"), (75, "₹5 lakh 초과 (상한 75%)"))
RULE_URL = "https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12859"
CREDIT_URL = "https://www.rbi.org.in/Scripts/Data_Sectoral_Deployment.aspx"

Points = list[tuple[str, float]]


def yahoo_daily(symbol: str, years: int = 6) -> dict[str, float]:
    end = int(time.time())
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol, safe='')}"
           f"?period1={end - years * 365 * 86400}&period2={end}&interval=1d")
    res = json.loads(_curl(url).decode("utf-8"))["chart"]["result"][0]
    closes = res["indicators"]["quote"][0]["close"]
    out = {}
    for ts, v in zip(res["timestamp"], closes):
        if v is not None:
            out[date.fromtimestamp(ts).isoformat()] = float(v)
    if not out:
        raise ValueError(f"Yahoo {symbol}: no daily closes")
    return out


def inr_per_10g(gold_usd: dict[str, float], usdinr: dict[str, float]) -> Points:
    """Each gold day priced at that day's rupee (or the latest rupee before it)."""
    fx_days = sorted(usdinr)
    out, j, fx = [], 0, None
    for d in sorted(gold_usd):
        while j < len(fx_days) and fx_days[j] <= d:
            fx = usdinr[fx_days[j]]
            j += 1
        if fx:
            out.append((d, gold_usd[d] * fx / GRAMS_PER_OZ * 10))
    return out


def month_ends(daily: Points) -> Points:
    last: dict[str, tuple[str, float]] = {}
    for d, v in daily:
        last[d[:7]] = (d, v)
    return [last[k] for k in sorted(last)]


def drawdown_from_high(daily: Points, window_days: int = 365) -> list[tuple[str, float, float]]:
    """(month-end day, price, highest daily price in the trailing window) for each month."""
    out = []
    for d, v in month_ends(daily):
        start = (date.fromisoformat(d) - timedelta(days=window_days)).isoformat()
        high = max(x for k, x in daily if start < k <= d)
        out.append((d, v, high))
    return out


def ltv_now(cap: float, price: float, high: float) -> float:
    return cap * high / price


def build(gold_usd: dict[str, float], usdinr: dict[str, float], months: int = 60) -> dict:
    daily = inr_per_10g(gold_usd, usdinr)
    rows = drawdown_from_high(daily)[-months:]
    dates = [d[:7] for d, _, _ in rows]
    last_day, price, high = rows[-1]
    high_day = max((k for k, x in daily if x == high), default=last_day)
    fall = (price / high - 1) * 100
    worst = {cap: ltv_now(cap, price, high) for cap, _ in CAPS}
    summary = (f"{last_day} 금값은 10g당 ₹{price:,.0f}로 최근 1년 고점(₹{high:,.0f}, {high_day})보다 {abs(fall):.1f}% "
               f"{'낮습니다' if fall < 0 else '높습니다'}. 고점에 상한까지 빌린 대출의 LTV는 지금 75% → {worst[75]:.1f}%, "
               f"80% → {worst[80]:.1f}%, 85% → {worst[85]:.1f}%입니다.")
    return {
        "gold_inr": [(d[:7] + "-01", v) for d, v, _ in rows],
        "gold_drawdown": [(d[:7] + "-01", (v / h - 1) * 100) for d, v, h in rows],
        "ltv75": [(d[:7] + "-01", ltv_now(75, v, h)) for d, v, h in rows],
        "last_day": last_day,
        "panel": {
            "id": "gold_ltv_caps",
            "label": "규제 상한별 LTV",
            "type": "lines",
            "unit": "%",
            "view_title_ko": f"{last_day} 기준 · 1년 고점에 상한까지 빌린 대출의 지금 LTV",
            "dates": dates,
            "series": [{"label": label, "values": [round(ltv_now(cap, v, h), 1) for _, v, h in rows]}
                       for cap, label in CAPS],
            "line": {"label": "100% = 담보가치와 대출 원금이 같음", "values": [100.0] * len(rows)},
            "asof": last_day,
            "source_url": RULE_URL,
            "source_name": "RBI 금·은 담보대출 지침(2025) · Yahoo GC=F, INR=X",
            "note_ko": (f"{summary} 대출 기간 내내 상한을 지켜야 하므로, 넘으면 차입자는 추가 담보나 일부 상환을 요구받고 "
                        "못 하면 경매로 넘어갈 수 있습니다. 실제 대출 잔액·평균 LTV는 공개 데이터가 없어 넣지 않았습니다 "
                        "(은행분은 RBI 업종별 신용 통계에만 있고, 비은행(NBFC)분은 각사 공시)."),
        },
        "summary_ko": summary,
    }
