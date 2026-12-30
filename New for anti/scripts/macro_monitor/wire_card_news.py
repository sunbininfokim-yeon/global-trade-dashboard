#!/usr/bin/env python3
"""Official releases and press articles beside the macro cards (US, Taiwan, Korea, UK, Japan, China, India, Europe) (see macro_monitor/card_news.py).

    python3 wire_card_news.py

Runs last among the card builders (after wire_ust_toolkit_feed.py, whose Treasury feed it reuses, and after every
wire that rebuilds a US card -- wire_us_monetary.py, wire_ust_auctions.py, ... -- which would drop the news otherwise). A feed or query that fails keeps the card's
previous list; exit status 1 names what failed. Keyless.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from macro_monitor import card_news as cn  # noqa: E402

PACK = ROOT.parent.parent / "public" / "data" / "macro_monitor_v1.json"


COUNTRIES = (("USA", cn.CARDS, None), ("TWN", cn.TW_CARDS, cn.TW_MARK), ("KOR", cn.KR_CARDS, cn.kr_keep),
             ("GBR", cn.GB_CARDS, cn.GB_MARK), ("JPN", cn.JP_CARDS, cn.JP_MARK), ("CHN", cn.CN_CARDS, cn.CN_MARK),
             ("IND", cn.IN_CARDS, cn.IN_MARK),
             *((iso, cn.EU_CARDS[iso], cn.EU_MARKS[iso]) for iso in ("FRA", "DEU", "ITA", "ESP", "SWE", "POL", "CHE")))
# Feeds that hold only days or weeks of posts: keep what a card already showed so monthly releases do not vanish.
KEEP_HISTORY = {"USA", "KOR", "GBR", "JPN", "CHN", "IND", "FRA", "DEU", "ITA", "ESP", "SWE", "POL", "CHE"}


def main() -> int:
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    feeds, errors = cn.fetch_feeds(tuple(cn.FEEDS))
    treasury = cn.treasury_items()
    google = cn.google_reader()
    changed: list[str] = []
    for iso, cards, mark in COUNTRIES:
        country = next((c for c in pack["countries"] if c["iso3"] == iso), None)
        if not country:
            continue
        present = {i["id"] for i in country.get("indicators") or []}
        official, press = {}, {}
        for card in cards:
            if card not in present:
                continue
            srcs = cards[card][0]
            if all(s.split(":")[0] in ("bls", "treasury", "link") or s.split(":")[0] in feeds for s in srcs):
                official[card] = cn.official_for(card, feeds, treasury, cards)
                if iso in KEEP_HISTORY:
                    prev = next((i.get("news_official") for i in country["indicators"] if i["id"] == card), None)
                    official[card] = cn.with_previous(official[card], prev,
                                                      lambda x, c=card: cn.admits(c, x, cards))
                official[card] = cn.with_key_docs(official[card], date.today())
            try:
                press[card] = cn.press_for(card, google, date.today(), cards, mark)
            except Exception as exc:  # noqa: BLE001
                errors.append(f"press {iso} {card}: {exc}")
        changed += [f"{iso}.{x}" for x in cn.apply(country, official, press)]
        print(f"{iso} card news: {len(official)} official, {len(press)} press lists")
        for card in official:
            print(f"  {card:20s} official {len(official[card]):2d}  press {len(press.get(card, [])):2d}")
    if changed:
        PACK.write_text(json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"card news: changed {len(changed)}")
    for e in errors:
        print(f"  FAILED {e}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
