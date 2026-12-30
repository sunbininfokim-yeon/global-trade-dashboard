#!/usr/bin/env python3
"""Saudi Arabia: the oil price its budget and its current account need, against Brent, next to other producers.

    python3 wire_oil_breakeven.py

Breakevens: config/oil_breakeven_v1.json (IMF appendix table, copied by hand). Brent: World Bank Pink Sheet, monthly.
Creates the country in the pack when it is not there yet. Keyless.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from macro_monitor import us_public_series as ups  # noqa: E402
from macro_monitor import world_public_series as wps  # noqa: E402
from macro_monitor.za_public_series import fetch_pink_sheet  # noqa: E402
from wire_soma_interest import put_panel  # noqa: E402

PACK = ROOT.parent.parent / "public" / "data" / "macro_monitor_v1.json"
TABLE = ROOT / "config" / "oil_breakeven_v1.json"
PINK = "https://www.worldbank.org/en/research/commodity-markets"
IDENTITY = {"iso3": "SAU", "iso2": "SA", "name_ko": "사우디아라비아", "name_en": "Saudi Arabia",
            "aliases": ["Saudi Arabia", "Kingdom of Saudi Arabia"], "currency": "SAR", "coords": {"lat": 23.9, "lon": 45.1},
            "kit": "sa_oil_v1", "benchmark": False, "featured": False}


def annual_mean(points: list[tuple[str, float]]) -> dict[int, float]:
    by: dict[int, list[float]] = {}
    for d, v in points:
        by.setdefault(int(d[:4]), []).append(v)
    return {y: round(sum(v) / len(v), 1) for y, v in by.items()}


def panels(doc: dict, brent: list[tuple[str, float]]) -> tuple[dict, dict]:
    year = int(brent[-1][0][:4])
    years = [y for y in doc["years"] if y <= year]
    if year not in years:
        raise ValueError(f"breakeven table has no {year}")
    at, avg = doc["years"].index(year), annual_mean(brent)
    sau = next(c for c in doc["countries"] if c["name_en"] == "Saudi Arabia")
    n = sum(1 for d, _ in brent if d.startswith(str(year)))
    gap = avg[year] - sau["fiscal"][at]
    vintage = f"IMF {doc['published'][:4]}년 {int(doc['published'][5:7])}월 표이며 {doc['first_projection_year']}년부터는 그때의 전망치라 이후 전쟁·감산은 반영되지 않았습니다."
    versus = {"id": "vs_brent", "label": "유가와 비교", "type": "lines", "unit": "달러", "dates": [str(y) for y in years], "asof": brent[-1][0][:7],
              "series": [{"label": "재정 균형유가", "values": sau["fiscal"][:len(years)]},
                         {"label": "경상수지 균형유가", "values": sau["external"][:len(years)]},
                         {"label": "브렌트유 연평균", "values": [avg.get(y) for y in years]}],
              "view_title_ko": "사우디 균형유가와 브렌트유 (배럴당 달러)",
              "note_ko": f"{year}년 브렌트유 {n}개월 평균 {avg[year]:.1f}달러는 재정 균형유가 {sau['fiscal'][at]:.1f}달러보다 {abs(gap):.1f}달러 "
                         f"{'높습니다' if gap >= 0 else '낮습니다'}. 다만 사우디 원유의 실제 판매가와 수출량은 브렌트유 가격과 다르므로 이 차이가 곧 흑자·적자는 아닙니다. {vintage}"}
    rows = sorted(({"label": c["name_ko"], "value": c["fiscal"][at], "sub": f"경상 {c['external'][at]:.1f}"} for c in doc["countries"]),
                  key=lambda r: -r["value"])
    peers = {"id": "producers", "label": "산유국 비교", "type": "hbar", "unit": "달러", "asof": f"{year}년 전망", "rows": rows,
             "note_ko": f"나라별 재정 균형유가(막대)와 경상수지 균형유가(오른쪽)입니다. 낮을수록 저유가를 오래 버틸 수 있습니다. {vintage}"}
    return versus, peers


def new_country() -> dict:
    return {**IDENTITY, "asof": None, "data_status_summary": {}, "active_categories": [], "headlines": [], "categories": {},
            "purpose_ko": "산유국. 재정과 경상수지가 균형을 이루는 유가와 실제 유가의 차이가 핵심.", "indicators": []}


def main() -> int:
    text = PACK.read_text(encoding="utf-8")
    pack, doc = json.loads(text), json.loads(TABLE.read_text(encoding="utf-8"))
    now = ups.now_iso()
    brent = fetch_pink_sheet()["Crude oil, Brent"]
    year = int(brent[-1][0][:4])
    versus, peers = panels(doc, brent)
    sau = next(c for c in doc["countries"] if c["name_en"] == "Saudi Arabia")

    def annual(key):
        return [(f"{y}-01-01", v) for y, v in zip(doc["years"], sau[key]) if y <= year]

    def note(what):
        return (f"사우디의 {what} 유가(배럴당 달러)입니다. IMF {doc['published'][:4]}년 {int(doc['published'][5:7])}월 중동·중앙아시아 경제전망 부록 표 6의 "
                f"{year}년 전망치로, 실시간 값이 아닙니다. 더 최신 표는 IMF 공개 자료에서 찾지 못했습니다.")

    cards = [wps.card("fiscal_breakeven_oil", "annual", "usd_bbl", "usd1", "재정 균형유가", note("재정수지가 0이 되는"), "imf:MCDREO_2025MAY", doc["source_url"],
                      lambda f: annual("fiscal"), category="growth"),
             wps.card("external_breakeven_oil", "annual", "usd_bbl", "usd1", "경상수지 균형유가", note("경상수지가 0이 되는"), "imf:MCDREO_2025MAY", doc["source_url"],
                      lambda f: annual("external"), category="growth"),
             wps.card("brent", "monthly", "usd_bbl", "usd1", "브렌트유", "브렌트유(달러/배럴, 월평균)입니다. 세계은행 Pink Sheet.", "worldbank:pinksheet", PINK,
                      lambda f: brent[-180:], category="growth")]
    patches = {c.spec.id: wps.build_patch(c, c.read(None), retrieved_at=now) for c in cards}
    for k in ("fiscal_breakeven_oil", "external_breakeven_oil"):      # a 2025 projection: dated by its publication, not by the year it is about
        patches[k].update({"asof": doc["published"], "observed_at": doc["published"], "reference_period": f"{year} 전망",
                           "data_status": "official_snapshot", "quality": "official_snapshot"})
    country = next((c for c in pack["countries"] if c["iso3"] == "SAU"), None)
    if country is None:
        country = new_country()
        pack["countries"].append(country)
    wps.apply_country(country, cards, patches, retrieved_at=now)
    by = {i["id"]: i for i in country["indicators"]}
    put_panel(by["fiscal_breakeven_oil"], versus)
    put_panel(by["fiscal_breakeven_oil"], peers)
    for k in ("fiscal_breakeven_oil", "external_breakeven_oil"):
        by[k]["news_official"] = [{"title": doc["title"], "url": doc["source_url"], "source": "IMF", "published_at": doc["published"]}]
    country["headlines"] = [{"id": i["id"], "category": i["category"], "label_ko": i["label_ko"], "display": i["display"], "data_status": i["data_status"]}
                            for i in country["indicators"]]
    country["active_categories"] = sorted({i["category"] for i in country["indicators"]})
    country["asof"] = by["brent"]["asof"]
    row = {**{k: country[k] for k in ("iso3", "name_ko", "name_en", "aliases", "coords", "kit", "benchmark", "featured", "headlines", "data_status_summary")}}
    index = pack.setdefault("countries_index", [])
    at = next((n for n, r in enumerate(index) if r["iso3"] == "SAU"), None)
    if at is None:
        index.append(row)
    else:
        index[at] = row
    out = json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if out != text:
        PACK.write_text(out, encoding="utf-8")
    print(f"SAU: fiscal breakeven {by['fiscal_breakeven_oil']['display']}, Brent {by['brent']['display']} ({by['brent']['asof']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
