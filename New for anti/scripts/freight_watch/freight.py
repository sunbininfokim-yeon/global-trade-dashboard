"""Freight and port-cost news, and local articles that quote the price publishers.

  freight.py build [--no-fetch] [--out F]   write the dashboard file
  freight.py explain "headline"             show how one headline is read

Collecting is commodity_reports' job (sources with "board": "freight"); this
reads its snapshot, sorts headlines by rule and applies rights.py.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import open_rates
import rights

DATA = Path(__file__).resolve().parents[2] / "public" / "data"
SOURCES = Path(__file__).resolve().parents[1] / "commodity_reports" / "config" / "sources.json"
OUT = DATA / "freight_watch_v1.json"

KIND_KO = {"sea": "해상운임", "port": "항만·하역", "rail": "철도·화차", "barge": "바지선", "truck": "육상 운송", "price": "시세 인용"}
DIRECTION_KO = {"up": "비용 상승", "down": "비용 하락", "disrupted": "운송 차질", "unclear": "방향 불명"}

R = lambda p: re.compile(p, re.I)  # noqa: E731
# First match wins: a barge story also says "freight", a port story also says "rail".
KINDS = [
    ("barge", R(r"\bbarg(?:e|es|ing)\b|\btongkang\b|\bbarito\b|барж|바지선")),
    ("port", R(r"\bdemurrage\b|\bcongestion\b|\b(?:port|terminal|stevedor\w+|handling)\s+(?:\w+\s+)?(?:fees?|charges?|tariffs?|costs?|dues|rates?)\b"
               r"|\b(?:vessel|ship|coal|bulk\w*)\s+queues?\b|\bport strike\b|перевал(?:к|очн)|портов\w+ (?:сбор|тариф)|체선|항만\s*(?:적체|이용료|사용료)|하역료|\bbiaya pelabuhan\b|\bantrean kapal\b")),
    ("rail", R(r"\brail(?:way|road)?\s+(?:freight|tariffs?|rates?|costs?|access|charges?|strike|line)\b|\bfreight rail\b|\b(?:wagon|railcar|gondola)s?\b|\bTransnet\b|\bAurizon\b"
               r"|полувагон|железнодорожн\w+ тариф|тариф\w* РЖД|тариф\w* на (?:ж/д|железнодорожн)|РЖД[^.]*(?:тариф|скидк|индексац)|ж/д тариф|철도\s*운임|\btarif kereta\b")),
    ("truck", R(r"\btruck(?:ing)?\s+(?:rates?|costs?|freight|strike)\b|\bhaul(?:age|ing)\s+(?:rates?|costs?|fees?|road)\b|\b(?:tarif|biaya|jalan) hauling\b|\bbiaya angkut\b|автоперевоз")),
    ("sea", R(r"\bbaltic(?:'s)?\s+(?:dry\s+)?(?:exchange|index)\b|\bBDI\b|\b(?:capesize|panamax|supramax|handysize|kamsarmax)\w*\b|\bfreight (?:rates?|costs?|market|index)\b"
              r"|\b(?:shipping|vessel|charter|bunker|tanker)\s+(?:rates?|costs?|prices?)\b|\bdry bulk\b|\bbulk carrier rates?\b|стоимость перевозки угля из порт|\bocean freight\b|\bfreight\b|фрахт|벌크선|해운\s*운임|해상\s*운임|운임지수|\btarif (?:kapal|angkutan laut)\b")),
]
PRICE = R(r"\b(?:prices?|index|benchmark|assessed|assessment|harga|indeks)\b|цен[аыуе]?\b|подорож|подешев|индекс|котиров|가격|시세|지수")
UP = R(r"\b(?:rise|rises|rising|rose|jump\w*|surge\w*|soar\w*|climb\w*|gain\w*|higher|increase[sd]?|increasing|hike[sd]?|rall(?:y|ies|ied)|firm(?:s|ed|er)?|spike[sd]?|record high|highest|peak|double[sd]?"
       r"|naik|melonjak|meroket|menguat|tertinggi)\b|\bup\b(?! to\b)|вырос|раст[уё]т|рост|подорож|повы[сш]|увелич|максимум|рекорд|상승|급등|인상|올라|최고")
DOWN = R(r"\b(?:fall|falls|falling|fell|drop\w*|declin\w*|slid(?:e|es)?|slip\w*|lower|cuts?|decreas\w*|ease[sd]?|easing|plung\w*|tumbl\w*|weak(?:en\w*|er)?|discount\w*|lowest|slump\w*|retreat\w*"
         r"|turun|anjlok|melemah|terendah)\b|\bdown\b|сниз|снижен|пад(?:а|ен)|упал|подешев|скидк|минимум|하락|급락|인하|내려|최저")
STOPPED = R(r"\b(?:disrupt\w*|halt\w*|strike|blockade|congest\w*|bottleneck|delay\w*|clos(?:ed|ure)|derail\w*|low water|low river|queues?|terhambat|terganggu|surut|mogok|antrean)\b|приостан|задерж|забастов|нехватк|дефицит|차질|중단|파업|적체|지연")
NOT_MOVED = R(r"\bне\s+(?:повыш|вырас|сниж|увелич)|\bholding up\b|\b(?:unchanged|won't|will not|not to|no (?:increase|hike|cut))\b|\btidak (?:naik|turun)\b|동결")
# "Panamax" is also a canal lock and a container size; a tanker is not dry bulk; boxes and parcels are not commodities.
NOT_OURS = R(r"\b(?:containers?|containerships?|TEU|air ?freight|air cargo|parcels?|e-?commerce|cruise|passenger|SCFI|WCI|Drewry|LTL|less-than-truckload|collision|grounding|capsiz\w*|(?:ter|di|me)?(?:tabrak|hantam)|senggol|stocks? to buy|share price|shares)\b|контейнер|пассажир|авиа|аэрофлот|туроператор|컨테이너|항공\s*화물|주가|관련주|특징주")

CITES = [("Argus", R(r"\bargus\b|\bаргус\w*|아거스")), ("McCloskey", R(r"\bmc\s?closkey\b")), ("Platts", R(r"\bplatts\b|플래츠")),
         ("Baltic Exchange", R(r"\bbaltic\b|\bBDI\b|발틱")), ("ICI", R(r"\bICI\s?[1-5]\b|\bindonesian coal index\b")), ("CCI", R(r"\bЦЦИ\b|\bcoal price centre\b"))]

# Named no commodity: what the vessel or wagon mostly carries, shown as such.
WIDE = {"sea": ["iron_ore", "thermal_coal", "met_coal", "bauxite", "wheat", "corn", "soybeans"], "wagon": ["thermal_coal", "met_coal"]}
GRAIN = R(r"\bgrains?\b|зерн|\bgandum\b|곡물")
COAL = R(r"\bcoal\b|\bугл[яюье]\w*|\bугол\w*|\bbatu ?bara\b|석탄")
TANKER = R(r"\btankers?\b|\bVLCC\b|\bLNG\b|танкер|유조선")


def read(title: str) -> dict | None:
    """kind, direction and quoted publishers of one headline; None when it is about none of this."""
    if NOT_OURS.search(title):
        return None
    cites = [name for name, pat in CITES if pat.search(title)]
    kind = next((k for k, pat in KINDS if pat.search(title)), None)
    if kind is None:
        kind = "price" if PRICE.search(title) else None
    if kind is None:
        return None
    up, down = UP.search(title), DOWN.search(title)
    if NOT_MOVED.search(title) or re.match(r"(?:what|why|how|will|could|can)\b", title, re.I):
        direction = "unclear"
    elif bool(up) != bool(down):
        direction = "up" if up else "down"
    else:
        direction = "disrupted" if STOPPED.search(title) and not up else "unclear"
    return {"kind": kind, "direction": direction, "cites": cites}


def article(item: dict, source: dict) -> tuple[dict | None, str]:
    """One output row, or None and the reason."""
    why = rights.refusal(item.get("url") or "")
    if why:
        return None, why
    title = " ".join(((item.get("title") or {}).get("original") or "").split())
    if not title or not item.get("published_at"):
        return None, "no_date_or_title"
    if len(title) > rights.RULES["max_title_chars"]:
        return None, "longer_than_a_headline"
    note = read(title) or read((item.get("title") or {}).get("en") or "")
    if not note:
        return None, "not_about_cost"
    # Once the headline names one, what the search also asked for says nothing more.
    searched = [] if note["cites"] else list(source.get("cites", []))
    # A price story belongs here only as somebody quoting a price publisher.
    if note["kind"] == "price" and not (note["cites"] or searched):
        return None, "not_about_cost"
    commodities, wide = list(item.get("commodities") or []), False
    if not commodities:
        if COAL.search(title):
            commodities = ["thermal_coal"]
        elif GRAIN.search(title):
            commodities, wide = ["wheat", "corn"], True
        elif note["kind"] == "sea" and (not TANKER.search(title) or re.search(r"\bbulk\b", title, re.I)):
            commodities, wide = WIDE["sea"], True
        elif note["kind"] == "rail" and re.search(r"полувагон|\bgondola", title, re.I):
            commodities, wide = WIDE["wagon"], True
        else:
            return None, "no_commodity"
    return {"id": item["id"], "title": title, "title_ko": (item.get("title") or {}).get("ko"), "url": item["url"],
            "outlet": item.get("agency_ko") or item.get("agency") or "", "date": item["published_at"][:10], "kind": note["kind"],
            "direction": note["direction"], "cites": note["cites"], "cites_by_search": searched, "commodities": commodities,
            "countries": list(item.get("countries") or []), "wide": wide}, ""


def build(reports: dict, sources: dict, previous: dict, today: date, fetch=open_rates.get) -> dict:
    board = set((reports.get("boards") or {}).get("freight") or [])
    oldest = (today - timedelta(days=rights.RULES["retention_days"])).isoformat()
    rows, dropped, seen = [], {}, set()
    for item in reports["items"]:
        ours = item["id"] in board
        # Other news feeds carry freight stories too; their price stories stay where they are.
        if not ours and item.get("publisher_type") != "news":
            continue
        row, why = article(item, sources.get(item.get("source_id")) or {})
        if row and not ours and (row["kind"] == "price" or row["wide"]):
            continue
        if row and row["date"] < oldest:
            row, why = None, "too_old"
        if row and row["url"] in seen:
            row, why = None, "duplicate"
        if row is None:
            if ours:
                dropped[why] = dropped.get(why, 0) + 1
            continue
        seen.add(row["url"])
        rows.append(row)
    rows.sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    rates = previous.get("open_rates", []) if fetch is None else open_rates.collect(previous.get("open_rates", []), today.isoformat(), fetch)
    doc = {"schema_version": "freight_watch_v1", "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "labels": {"kind": KIND_KO, "direction": DIRECTION_KO}, "credits": rights.RULES["open_data"],
           "open_rates": rates, "articles": rows, "dropped": dropped}
    rights.check(doc)
    return doc


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["build", "explain"])
    p.add_argument("title", nargs="?")
    p.add_argument("--no-fetch", action="store_true")
    p.add_argument("--out", type=Path, default=OUT)
    a = p.parse_args()
    if a.command == "explain":
        print(json.dumps(read(a.title or ""), ensure_ascii=False))
        return
    load = lambda f: json.loads(f.read_text(encoding="utf-8"))  # noqa: E731
    sources = {s["id"]: s for s in load(SOURCES)["sources"]}
    doc = build(load(DATA / "commodity_reports_v1.json"), sources, load(OUT) if OUT.exists() else {},
                datetime.now(timezone.utc).date(), None if a.no_fetch else open_rates.get)
    a.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(doc['articles'])} articles, open rates {[(s['id'], s['status'], len(s['points'])) for s in doc['open_rates']]}, dropped {doc['dropped']}")


if __name__ == "__main__":
    main()
