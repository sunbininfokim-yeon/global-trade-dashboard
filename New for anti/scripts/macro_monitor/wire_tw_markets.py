#!/usr/bin/env python3
"""Taiwan: foreign net buying and the TAIEX price-level flows (Taiwan Stock Exchange), manufacturing PMI (CIER).

    python3 wire_tw_markets.py            # daily: reads the few new days
    python3 wire_tw_markets.py --backfill # first run: months since 2016, days for a year (~25 minutes, spaced)

Also writes public/data/tw_price_levels_v1.json: the market-microstructure page's '대만 가권' price-level chart
(a year of daily 3-institution flows, margin balances and the market-value weighted foreign holding ratio).

Cards (TWN): fii_flow_tw (monthly foreign net buying, '주체별' panel), pmi_mfg_tw (CIER PMI, '구성 지수' and
'산업별' panels), and a '가격대별 수급' panel on taiex (whose value stays the live Yahoo quote).
See macro_monitor/tw_market_flow.py and tw_pmi.py. Keyless. A source that fails leaves its cards as they were;
exit status 1 names it.
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from macro_monitor import tw_market_flow as tf  # noqa: E402
from macro_monitor import tw_pmi  # noqa: E402
from macro_monitor import tw_public_series as tws  # noqa: E402
from macro_monitor import us_public_series as ups  # noqa: E402
from wire_soma_interest import put_panel  # noqa: E402

PACK = ROOT.parent.parent / "public" / "data" / "macro_monitor_v1.json"

ups._FORMATS.update({"eok_twd": lambda v: f"{v:+,.0f}억 NT$", "idx1": lambda v: f"{v:.1f}"})

FII = ups.Spec("fii_flow_tw", "monthly", "억 대만달러", "eok_twd",
               "외국인(외국·중국 투자자, 외국계 자영상 포함)의 대만증권거래소 상장시장 월간 순매수(억 대만달러, 끝난 달 기준)입니다. "
               "카드를 열면 투신·자영상과 나란히 보는 '주체별' 탭이 있습니다. 대만증권거래소 BFI82U.",
               "twse:BFI82U", (tf.PAGE,), "monthly", label_ko="외국인 순매수", chart_type="bar")
PMI = ups.Spec("pmi_mfg_tw", "monthly", "index", "idx1",
               "대만 제조업 구매관리자지수(PMI, 계절조정, 50 위 = 확장)입니다. 중화경제연구원(CIER)이 매달 첫 영업일에 냅니다. "
               "S&P Global이 따로 내는 대만 PMI와는 다른 조사입니다. 카드를 열면 구성 지수와 산업별 탭이 있습니다.",
               "cier:PMI", (tw_pmi.FEED,), "monthly", label_ko="제조업 PMI (CIER)", chart_type="line")


def main() -> int:
    backfill = "--backfill" in sys.argv
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    twn = next(c for c in pack["countries"] if c["iso3"] == "TWN")
    by = {i["id"]: i for i in twn["indicators"]}
    patches, changed, errors = {}, [], []

    try:
        store = tf.load()
        n = tf.update(store, date.today(), max_requests=900 if backfill else 60)
        n["extras"] = tf.update_extras(store, max_requests=900 if backfill else 15)
        tf.save(store)
        doc = tf.publish(store)
        if doc:
            text = json.dumps(doc, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
            if not tf.PUBLIC.exists() or tf.PUBLIC.read_text(encoding="utf-8") != text:
                tf.PUBLIC.write_text(text, encoding="utf-8")
                changed.append("tw_price_levels_v1.json")
        print(f"TWSE flows: +{n['months']} months, +{n['days']} days ({n['requests']} requests); "
              f"{len(store['months'])} months, {len(store['days'])} days stored; extras {n['extras']} requests")
        patches["fii_flow_tw"] = ups.build_patch(FII, tf.foreign_points(store, date.today()), retrieved_at=now)
        patches["fii_flow_tw"]["note_ko"] += tf.month_to_date(store, date.today()) or ""
        if put_panel(by["fii_flow_tw"], tf.flows_panel(store)):
            changed.append("fii_flow_tw.panel")
        if "taiex" in by and put_panel(by["taiex"], tf.level_panel(store)):
            changed.append("taiex.price_levels")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"TWSE flows: {type(exc).__name__}: {exc}")

    try:
        book, rel, note = tw_pmi.fetch()
        if note:
            print(f"  PMI: {note} (workbook value kept)")
        patches["pmi_mfg_tw"] = ups.build_patch(PMI, tw_pmi.points(book), retrieved_at=now)
        patches["pmi_mfg_tw"]["source_urls"] = [tw_pmi.FEED, rel["link"], book["workbook_url"]]
        for panel in (tw_pmi.components_panel(book), tw_pmi.industry_panel(book)):
            if put_panel(by["pmi_mfg_tw"], panel):
                changed.append(f"pmi_mfg_tw.{panel['id']}")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"CIER PMI: {type(exc).__name__}: {exc}")

    res = tws.apply_all(twn, patches, retrieved_at=now)
    changed += res["changed"]
    for k in res["changed"]:
        by[k].pop("ma", None)                     # the fixture's 5-day moving average means nothing on a monthly sum
    if changed or res["summary_changed"]:
        PACK.write_text(json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    for k, p in patches.items():
        print(f"  {k:14s} {p['display']:>16s}  {p['reference_period']}")
    print(f"TWN markets: changed {changed or 'none'}")
    for e in errors:
        print(f"  FAILED {e}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
