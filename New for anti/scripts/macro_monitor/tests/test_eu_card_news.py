"""European card news maps, SNB's title-dated feed, and the tab list following the cards."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macro_monitor import card_news as cn  # noqa: E402
from macro_monitor import us_public_series as ups  # noqa: E402


def test_every_source_is_a_known_feed_or_link():
    for iso, cards in cn.EU_CARDS.items():
        for card, (srcs, en, ko, need) in cards.items():
            for s in srcs:
                kind, _, arg = s.partition(":")
                assert kind in cn.SOURCE_KO or (kind == "link" and arg in cn.LINKS), (iso, card, s)
                if kind in cn.SOURCE_KO:
                    assert kind in cn.FEEDS, (iso, card, s)


def test_snb_date_comes_from_the_title():
    xml = "<rss><channel><item><title>2026-11-24 - Issuance calendar for Confederation bonds</title><link>https://x</link></item></channel></rss>"
    (item,) = cn.parse_rss(xml, "snb")
    assert item["published_at"] == "2026-11-24" and item["title"] == "Issuance calendar for Confederation bonds"


def test_press_needs_the_country_in_the_headline():
    hits = [{"title": "France inflation slows to 1.1%", "url": "a", "source": "x", "published_at": "2026-12-01"},
            {"title": "Euro area inflation slows", "url": "b", "source": "x", "published_at": "2026-12-01"}]
    from datetime import date
    got = cn.press_for("hicp_yoy", lambda lang, q: hits if lang == "en" else [], date(2026, 12, 5),
                       cn.EU_CARDS["FRA"], cn.EU_MARKS["FRA"])
    assert [x["url"] for x in got] == ["a"]


def test_tabs_follow_the_cards():
    c = {"active_categories": ["rates"], "categories": {"rates": [{"id": "a"}], "growth": [{"id": "b"}], "fx": []}}
    assert ups.sync_active_categories(c) is True
    assert c["active_categories"] == ["rates", "growth"]
    assert ups.sync_active_categories(c) is False
