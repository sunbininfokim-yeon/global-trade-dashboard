#!/usr/bin/env python3
"""India gold cards: rupee gold price, fall from the 12-month high, and gold-loan LTV under RBI's caps
(see macro_monitor/ind_gold.py).

    python3 wire_ind_gold.py

Keyless (Yahoo daily closes). A failed read leaves the cards as they were and exits 1.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from macro_monitor import ind_gold as ig  # noqa: E402
from macro_monitor import us_public_series as ups  # noqa: E402
from macro_monitor.world_public_series import Fetch, card, run_country  # noqa: E402

PACK = ROOT.parent.parent / "public" / "data" / "macro_monitor_v1.json"
YAHOO = "https://finance.yahoo.com/quote/GC=F"

ups._FORMATS.setdefault("inr0", lambda v: f"₹{v:,.0f}")


def cards(built: dict) -> list:
    day = built["last_day"]
    return [
        card("gold_inr", "monthly", "inr", "inr0", "금값 (루피/10g)",
             "국제 금값(COMEX, 달러/온스) × 달러/루피 환율을 10g으로 환산한 월말 값입니다. 인도 시중가는 수입관세·GST만큼 "
             "높지만 등락률은 거의 같습니다. Yahoo GC=F, INR=X.", "yahoo:GC=F*INR=X", YAHOO,
             lambda f: (built["gold_inr"], day), category="liquidity"),
        card("gold_drawdown", "monthly", "%", "pct1", "금값 1년 고점 대비",
             "루피 금값이 최근 1년 중 최고가(일별 종가)보다 몇 % 낮은지입니다. 0이면 신고가. 금담보대출의 담보가치가 그만큼 "
             "줄었다는 뜻입니다.", "yahoo:GC=F*INR=X", YAHOO,
             lambda f: (built["gold_drawdown"], day), chart="bar", category="liquidity"),
        card("gold_loan_ltv", "monthly", "%", "pct1", "금담보대출 LTV (고점 대출)",
             "1년 고점에 LTV 75%로 빌린 대출의 지금 LTV입니다(= 75 × 고점 ÷ 현재가). RBI 지침은 대출 기간 내내 "
             "상한(₹2.5 lakh 이하 85%, 2.5~5 lakh 80%, 초과 75%)을 지키게 하므로, 넘으면 추가 담보·일부 상환 요구나 "
             "경매로 이어질 수 있습니다. 상한별 비교는 '규제 상한별 LTV' 탭.", "rbi:gold_collateral_directions_2025",
             ig.RULE_URL, lambda f: (built["ltv75"], day), category="liquidity"),
    ]


def main() -> int:
    try:
        built = ig.build(ig.yahoo_daily("GC=F"), ig.yahoo_daily("INR=X"))
    except Exception as exc:  # noqa: BLE001
        print(f"India gold: read failed ({exc})", file=sys.stderr)
        return 1
    text = PACK.read_text(encoding="utf-8")
    pack = json.loads(text)
    india = next(c for c in pack["countries"] if c["iso3"] == "IND")
    result, patches, fails = run_country(india, cards(built), Fetch(), retrieved_at=ups.now_iso())
    ltv = next((i for i in india["indicators"] if i["id"] == "gold_loan_ltv"), None)
    if ltv is not None:
        ltv["panels"] = [p for p in ltv.get("panels", []) if p["id"] != built["panel"]["id"]] + [built["panel"]]
        ltv["thresholds"] = [{"kind": "threshold", "level": 100.0, "relation": ">", "unit": "%",
                              "label_ko": "100% (담보 = 원금)", "source_ko": "담보가치가 대출 원금과 같아지는 선"}]
    print(built["summary_ko"])
    for sid, p in patches.items():
        print(f"  {sid:16s} {p['display']:>10s}  {p['reference_period']}")
    out = json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if out != text:
        PACK.write_text(out, encoding="utf-8")
    for f in fails:
        print(f"  FAILED {f}", file=sys.stderr)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
