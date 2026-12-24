#!/usr/bin/env python3
"""US growth tab: ERCOT's audit of large loads (75 MW+, mostly data centres) asking to connect to the Texas grid.

    python3 wire_ercot_load.py

Reads config/ercot_batch_zero_v1.json only: ERCOT and the Texas PUC refuse automated reads, so the figures are entered by
hand after each decision and the card says when they were last checked. The headline is the share of AUDITED capacity that
failed; the 110 loads that were already running were never audited and are left out of it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from macro_monitor import us_public_series as ups  # noqa: E402
from macro_monitor.ust_auctions import upsert  # noqa: E402

PACK = ROOT.parent.parent / "public" / "data" / "macro_monitor_v1.json"
CONFIG = ROOT / "config" / "ercot_batch_zero_v1.json"


def _rate(gs: list[dict], unit: str = "_mw") -> float:
    bad = sum(g["disqualified" + unit] for g in gs)
    return bad / (bad + sum(g["qualified" + unit] for g in gs)) * 100


def build(doc: dict) -> dict:
    gs, pub = doc["groups"], doc["published"]
    for k in ("qualified", "qualified_mw", "disqualified", "disqualified_mw"):
        if sum(g[k] for g in gs) != pub[k]:
            raise ValueError(f"ERCOT groups do not add up to the published {k}")
    aud = [g for g in gs if g["audited"]]
    n = lambda g: g["qualified"] + g["disqualified"]  # noqa: E731
    if sum(map(n, aud)) != pub["audited"]:
        raise ValueError("ERCOT audited count does not match")
    rate, count_rate, adv = _rate(aud), _rate(aud, ""), next(g for g in gs if g["id"] == "advancing")
    fails = sorted(({"label": g["label_ko"], "value": round(_rate([g]), 1), "sub": f"{n(g)}건 중 {g['disqualified']}건"} for g in aud),
                   key=lambda r: -r["value"])
    held = sorted(({"label": g["label_ko"], "value": round(g["qualified_mw"] / 1000, 1), "sub": f"{g['qualified']}건"} for g in gs),
                  key=lambda r: -r["value"])
    note = (f"텍사스 전력망 운영기관(ERCOT)이 전력망 연결을 신청한 75MW 이상 대형 수요를 심사한 결과입니다({doc['report_date']} 발표). 대부분 데이터센터지만 전부는 아닙니다. "
            f"심사한 {pub['audited']}건 중 {pub['disqualified']}건이 탈락했고, 용량으로는 {rate:.1f}%({pub['disqualified_mw'] / 1000:.1f}GW)입니다. "
            "탈락은 착공·추진 중이라고 신고한 사업에 몰렸습니다.")
    more = (f"'통과율 95%'는 이미 가동 중이라 심사하지 않은 110건까지 넣은 숫자입니다. 착공·추진 중(Base e) 사업의 탈락률은 용량 기준 {_rate([adv]):.1f}%입니다. "
            "탈락해도 사업 취소는 아니며 이후 차수에 다시 신청할 수 있습니다. "
            f"통과한 용량 중 {next(g for g in gs if g['id'] == 'studied')['qualified_mw'] / 1000:.0f}GW는 아직 연구 단계라, 신청한 만큼 전기를 받는다는 뜻이 아닙니다.")
    hand = f" 원문 사이트가 자동 접속을 막아 손으로 확인해 넣은 값입니다(마지막 확인 {doc['checked_on']})."
    return {"id": "ercot_large_load", "category": "growth", "label_ko": "텍사스 데이터센터 전력 심사", "unit": "%", "format": "pct1",
            "value": round(rate, 1), "display": f"{rate:.1f}% 탈락", "display_chip": f"{rate:.1f}% 탈락", "asof": doc["report_date"],
            "observed_at": doc["report_date"], "reference_period": doc["report_date"][:7], "source": "ercot:batch_zero",
            "source_urls": [doc["report_url"]], "quality": "live", "data_status": "live", "history": {}, "change_1m_pct": None, "change_1y_pct": None,
            "refresh_tier": "manual", "note_ko": note + hand, "ui": {"first_panel": "audit"},
            "panels": [
                {"id": "audit", "label": "심사 결과", "type": "charts", "asof": doc["report_date"], "charts": [
                    {"title_ko": "① 신고한 단계별 탈락률 (용량 기준)", "type": "hbar", "unit": "%", "asof": doc["report_date"], "rows": fails},
                    {"title_ko": "② 통과한 180GW는 지금 어떤 상태인가", "type": "hbar", "unit": "GW", "asof": doc["report_date"], "rows": held}],
                 "note_ko": f"건수로 세면 전체 탈락률은 {count_rate:.1f}%입니다. {more}", "source_url": doc["report_url"], "source_label": "ERCOT 보고서"},
                {"id": "timeline", "label": "일정·결정", "type": "table", "head": ["날짜", "내용", "출처"],
                 "rows": [[e["date"], e["what_ko"], {"text": e["source"], "url": e["url"]}] for e in doc["events"]]}]}


def main() -> int:
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    usa = next(c for c in pack["countries"] if c["iso3"] == "USA")
    card = build(json.loads(CONFIG.read_text(encoding="utf-8")))
    old = next((i for i in usa["indicators"] if i["id"] == card["id"]), {})
    card.update({k: old[k] for k in ("news_official", "news_press") if k in old})
    changed = upsert(usa, card)
    ups.refresh_status_summary(usa)
    if changed:
        PACK.write_text(json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"ERCOT large loads: {card['display']}, {'changed' if changed else 'unchanged'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
