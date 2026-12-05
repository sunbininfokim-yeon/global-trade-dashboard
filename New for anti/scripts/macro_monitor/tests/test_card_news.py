from __future__ import annotations

import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from macro_monitor import card_news as cn  # noqa: E402

BEA = """<rss><channel><item name="GDP"><title>GDP, (Second Estimate), 3rd Quarter 2026</title>
<link>https://www.bea.gov/news/2026/gdp</link><pubDate>Wed, 25 Nov 2026 08:30:00 EST</pubDate></item>
<item name="U.S. International Transactions"><title>Trade</title><link>https://www.bea.gov/t</link>
<pubDate>Tue, 24 Nov 2026 08:30:00 EST</pubDate></item></channel></rss>"""
GOOGLE = """<rss><channel><item><title>US CPI rises 0.4% - Reuters</title><link>https://n/1</link><source url="x">Reuters</source>
<pubDate>Tue, 24 Nov 2026 10:00:00 GMT</pubDate></item>
<item><title>Australia CPI jumps to 4.9% - FXStreet</title><link>https://n/2</link><source url="x">FXStreet</source>
<pubDate>Tue, 24 Nov 2026 10:00:00 GMT</pubDate></item>
<item><title>US CPI was hot in 2025 - Old</title><link>https://n/3</link><source url="x">Old</source>
<pubDate>Tue, 01 Jul 2026 10:00:00 GMT</pubDate></item></channel></rss>"""


class CardNews(unittest.TestCase):
    def test_bea_items_keep_their_release_name(self):
        items = cn.parse_rss(BEA, "bea")
        self.assertEqual([x["name"] for x in items], ["GDP", "U.S. International Transactions"])
        self.assertEqual(items[0]["published_at"], "2026-11-25")

    def test_official_picks_by_source_and_puts_static_links_first(self):
        feeds = {"bea": cn.parse_rss(BEA, "bea"), "fed": []}
        gdp = cn.official_for("gdp", feeds, [])
        self.assertEqual([x["title"][:3] for x in gdp], ["GDP"])
        cpi = cn.official_for("cpi_yoy", feeds, [])
        self.assertEqual(cpi[0]["url"], "https://www.bls.gov/news.release/cpi.nr0.htm")
        tre = [{"title": "Quarterly Refunding Statement", "url": "u", "date": "2026-11-04", "kind": "refunding"},
               {"title": "Buyback", "url": "b", "date": "2026-11-05", "kind": "buyback"}]
        self.assertEqual([x["url"] for x in cn.official_for("qra_issuance", feeds, tre)], ["u"])

    def test_press_filters_country_topic_and_age(self):
        google = lambda lang, q: cn.parse_rss(GOOGLE, "google") if lang == "en" else []
        out = cn.press_for("cpi_yoy", google, date(2026, 11, 26))
        self.assertEqual([x["title"] for x in out], ["US CPI rises 0.4%"])      # source suffix dropped
        self.assertEqual(out[0]["source"], "Reuters")

    def test_apply_only_reports_changes(self):
        usa = {"indicators": [{"id": "gdp"}]}
        self.assertEqual(cn.apply(usa, {"gdp": [1]}, {"gdp": []}), ["gdp.news_official", "gdp.news_press"])
        self.assertEqual(cn.apply(usa, {"gdp": [1]}, {"gdp": []}), [])


if __name__ == "__main__":
    unittest.main()


def test_korea_feeds_filters_and_keep():
    from datetime import date as _d
    from macro_monitor import card_news as cn
    assert cn._date("202612021119") == "2026-12-02" and cn._date("2026-12-04 00:00") == "2026-12-04"
    feeds = {"mods": [{"title": "2026년 11월 소비자물가동향", "url": "m1", "published_at": "2026-12-02"},
                      {"title": "2026년 10월 온라인쇼핑동향", "url": "m2", "published_at": "2026-12-01"}],
             "moef": [{"title": "'26.11월 소비자물가 동향", "url": "e1", "published_at": "2026-12-02"}]}
    off = cn.official_for("cpi_yoy", feeds, [], cn.KR_CARDS)
    assert [x["url"] for x in off] == ["m1", "e1"] and off[0]["source"] == "국가데이터처"
    old = [{"title": "10월 수출입동향", "url": "t0", "source": "산업통상부", "published_at": "2026-11-01"}]
    assert [x["url"] for x in cn.with_previous([], old)] == ["t0"]

    def google(lang, q):
        return [{"title": "미국 소비자물가 3% 상승", "url": "a", "source": "x", "published_at": "2026-12-02"},
                {"title": "11월 소비자물가 2.4% 상승", "url": "b", "source": "x", "published_at": "2026-12-02"},
                {"title": "Korea inflation eases", "url": "c", "source": "x", "published_at": "2026-12-02"},
                {"title": "US inflation eases", "url": "d", "source": "x", "published_at": "2026-12-02"}]
    got = {x["url"] for x in cn.press_for("cpi_yoy", google, _d(2026, 12, 4), cn.KR_CARDS, cn.kr_keep)}
    assert got == {"b", "c"}


def test_fed_noise_and_speech_cap():
    feeds = {
        "fed": [{"title": "Minutes of the Board's discount rate meetings on October 19", "url": "d", "published_at": "2026-11-24"},
                {"title": "Federal Reserve issues FOMC statement", "url": "s", "published_at": "2026-10-28"}],
        "fed_speech": [{"title": f"Gov{i}, Monetary Policy Outlook", "url": f"sp{i}", "published_at": f"2026-11-2{i}"} for i in range(5)],
        "fed_testimony": [],
    }
    got = cn.official_for("effr", feeds, [])
    urls = [x["url"] for x in got]
    assert "d" not in urls and "s" in urls
    assert sum(x["source"] == "연준 연설" for x in got) == 2


def test_gb_jp_cn_cover_and_filter():
    atom = ('<feed><entry><updated>2026-12-03T11:02:03Z</updated><link rel="alternate" href="https://gov.uk/x"/>'
            '<title>Autumn Budget 2026</title></entry></feed>')
    assert cn.parse_rss(atom, "hmt") == [{"title": "Autumn Budget 2026", "url": "https://gov.uk/x", "source": "hmt",
                                          "published_at": "2026-12-03", "name": None}]
    feeds = {"mof_jp": [{"title": "Treasury Discount Bills to Be Auctioned on December 11, 2026", "url": "a", "published_at": "2026-12-04"},
                        {"title": "Auction Result of 10-Year JGBs on December 3, 2026", "url": "b", "published_at": "2026-12-03"}],
             "boj": [], "nbs": [{"title": "2026年10月份居民消费价格同比上涨0.7%", "url": "c", "published_at": "2026-11-09"}]}
    assert [x["url"] for x in cn.official_for("bond_30y", feeds, [], cn.JP_CARDS)] == ["b"]
    assert [x["url"] for x in cn.official_for("cpi_yoy", feeds, [], cn.CN_CARDS)] == ["c"]
    assert cn.GB_MARK.search("Gilt yields jump after Budget") and not cn.GB_MARK.search("US yields jump")
    assert cn.JP_MARK.search("엔화 약세") and cn.CN_MARK.search("위안화 강세") and not cn.CN_MARK.search("Taiwan dollar")


def test_kept_items_follow_current_sources():
    fomc = {"title": "Federal Reserve issues FOMC statement", "url": "f", "source": "연준", "published_at": "2026-10-28"}
    bok = {"title": "통화정책방향(2026.10.22)", "url": "b", "source": "한국은행", "published_at": "2026-10-22"}
    got = cn.with_previous([], [fomc, bok], lambda x: cn.admits("us_kr_rate_gap", x, cn.KR_CARDS))
    assert [x["url"] for x in got] == ["b"]
