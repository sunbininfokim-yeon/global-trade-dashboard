#!/usr/bin/env python3
"""Australia: how the RBA's 2026 moves compare with other central banks, and bank deposits at the RBA against banks' needs.

    python3 wire_rba.py

Runs after wire_free_cards.py (rba_es_balances) and wire_aus_public_series.py (rba_cash_rate). The rate comparison reads
cb_policy_v1.json and FRED DFEDTARU; RBA documents come from config/rba_mpb_v1.json, which is kept by hand.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from macro_monitor import us_public_series as ups  # noqa: E402
from wire_soma_interest import put_panel  # noqa: E402

DATA = ROOT.parent.parent / "public" / "data"
PACK, POLICY = DATA / "macro_monitor_v1.json", DATA / "cb_policy_v1.json"
RBA = ROOT / "config" / "rba_mpb_v1.json"
BANKS = (("AUS", "호주"), ("EMU", "유로존"), ("JPN", "일본"), ("KOR", "한국"), ("USA", "미국"), ("GBR", "영국"))


def fed_moves(points: list[tuple[str, float]], year: str) -> list[dict]:
    """Each change of the target's upper bound. FRED dates it the day it takes effect, one day after the decision."""
    out = []
    for (_, a), (d, b) in zip(points, points[1:]):
        if a != b and d[:4] == year:
            out.append({"meeting_date": d, "change_bp": round((b - a) * 100)})
    return out


def moves_panel(moves: dict[str, list[dict]], today: str) -> dict:
    year = today[:4]
    dates = [f"{year}-{m:02d}" for m in range(1, int(today[5:7]) + 1)]
    ko = dict(BANKS)
    series, first = [], []
    for iso, name in BANKS:
        rows = [r for r in moves[iso] if r["meeting_date"][:4] == year]
        series.append({"label": name, "values": [sum(r["change_bp"] for r in rows if r["meeting_date"][:7] <= d) for d in dates]})
        hike = next((r["meeting_date"] for r in rows if r["change_bp"] > 0), None)
        if hike:
            first.append((hike, iso))
    first.sort()
    same = [f"{x['label']}·{y['label']}" for i, x in enumerate(series) for y in series[i + 1:] if x["values"] == y["values"]]
    overlap = f" {', '.join(same)}은 월말 값이 같아 선이 겹칩니다." if same else ""
    order = " → ".join(f"{ko[i]} {int(d[5:7])}/{int(d[8:])}" for d, i in first)
    return {"id": "peer_moves", "label": "주요국 비교", "type": "lines", "unit": "bp", "dates": dates, "series": series,
            "view_title_ko": f"{year}년 누적 정책금리 변화 (월말까지)", "asof": today,
            "note_ko": f"{year}년 첫 인상 순서: {order}. 비교한 여섯 곳 가운데 순서일 뿐이고, 먼저 움직였다고 해서 다른 나라가 "
                       "호주를 따라갔다는 뜻은 아닙니다. 캐나다·뉴질랜드 등은 비교에 넣지 않았습니다. 일본은 이전 해부터 올리던 중이었습니다. "
                       "미국 날짜는 적용일(결정 다음 날)입니다. 출처: 각 중앙은행 결정문, FRED(DFEDTARU)." + overlap}


def es_panel(card: dict, doc: dict) -> dict:
    h, bs, am = card["history"]["5y"], doc["balance_sheet"], doc["ample"]
    return {"id": "es_vs_demand", "label": "필요 수준 대비", "type": "lines", "unit": "십억 호주달러", "dates": h["dates"],
            "series": [{"label": "은행 예치금", "values": h["values"]}],
            "refs": [{"value": am["demand_high_bn"], "label": "은행이 필요하다고 답한 범위 상단"},
                     {"value": am["demand_low_bn"], "label": "하단"}],
            "view_title_ko": "은행 예치금과 은행들이 필요하다고 답한 범위", "asof": card["asof"],
            "note_ko": f"RBA 공식 대차대조표로는 {bs['date']} 기준 {bs['es_bn'] * 10:,.0f}억 호주달러입니다(그래프의 IMF 월간 자료보다 최신). "
                       f"점선은 RBA가 {am['date']} 연설에서 공개한 은행 설문 평균 {am['demand_low_bn'] * 10}억~{am['demand_high_bn'] * 10:,}억입니다. "
                       f"RBA는 아직 '충분(ample)' 단계가 아니라 그보다 많은 상태라고 밝혔고, 국채 만기로 해마다 {am['drain_low_bn'] * 10}억~{am['drain_high_bn'] * 10}억씩 "
                       "줄어듭니다. 목표 금액을 정해 두지는 않으며 도달 시점도 매우 불확실하다고 했습니다. 연설·대차대조표 숫자는 사람이 확인해 넣은 값입니다."}


def documents(doc: dict) -> list[dict]:
    last, am = doc["meetings"][-1], doc["ample"]
    d = last["meeting_date"]
    out = [{"title": f"RBA 통화정책 결정문 ({d})", "url": last["source_url"], "source": "RBA", "published_at": d, "key_ko": "RBA 결정문"}]
    if (doc.get("latest_minutes") or {}).get("meeting_date") == d:
        out.append({"title": f"RBA 통화정책위원회 의사록 ({d} 회의)", "url": last["minutes_url"], "source": "RBA", "published_at": None, "key_ko": "RBA 의사록"})
    return out + [{"title": am["title"], "url": am["source_url"], "source": "RBA", "published_at": am["date"]},
                  {"title": "RBA 주간 대차대조표 — 최신", "url": doc["balance_sheet"]["source_url"], "source": "RBA", "published_at": None, "static": True}]


def main() -> int:
    text = PACK.read_text(encoding="utf-8")
    pack = json.loads(text)
    doc, policy = json.loads(RBA.read_text(encoding="utf-8")), json.loads(POLICY.read_text(encoding="utf-8"))
    by = {i["id"]: i for i in next(c for c in pack["countries"] if c["iso3"] == "AUS")["indicators"]}
    today, errors = ups.now_iso()[:10], []
    try:
        moves = {iso: policy[iso]["decision_history"] for iso, _ in BANKS if iso != "USA"}
        moves["USA"] = fed_moves(ups.fetch_fred("DFEDTARU"), today[:4])
        moves["AUS"] = [{"meeting_date": m["meeting_date"], "change_bp": round((m["rate_pct"] - m["prior_rate_pct"]) * 100)} for m in doc["meetings"]]
        put_panel(by["rba_cash_rate"], moves_panel(moves, today))
    except Exception as exc:  # noqa: BLE001 -- keep the previous tab
        errors.append(f"peer moves: {str(exc)[:200]}")
    if by.get("rba_es_balances"):
        put_panel(by["rba_es_balances"], es_panel(by["rba_es_balances"], doc))
    for k in ("rba_cash_rate", "rba_es_balances", "rba_total_assets"):
        if by.get(k):
            by[k]["news_official"] = documents(doc)
    out = json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if out != text:
        PACK.write_text(out, encoding="utf-8")
    print(f"RBA: {'updated' if out != text else 'unchanged'}")
    for e in errors:
        print(f"  FAILED {e}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
