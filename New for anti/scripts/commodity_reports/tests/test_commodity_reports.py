from __future__ import annotations

import json
import re
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from commodity_reports.build import (  # noqa: E402
    GLOBAL_BUCKET,
    apply_series_commodity_fallback,
    build_commodity_reports,
)
from commodity_reports.feeds import (  # noqa: E402
    RawReport,
    add_pdf_summaries,
    fetch_fas_gain_pages,
    gain_links,
    parse_fas_gain_cards,
    parse_fas_gain_page,
    parse_feed,
    parse_html_list,
)
from commodity_reports.score import ReportScorer, append_label, load_learned_multipliers  # noqa: E402
from commodity_reports import build as build_module  # noqa: E402
from commodity_reports.build import mined_by_country  # noqa: E402
from commodity_reports.tag import CommodityTagger, CountryTagger, mine_wide_head, tag_report  # noqa: E402

# The waits are real in a build; no test here should sit through them.
build_module.GNEWS_PAUSE, build_module.GNEWS_COOL_DOWN = 0.001, 0.002

FIXTURES = ROOT / "tests" / "fixtures"
NOW = datetime(2026, 8, 14, tzinfo=timezone.utc)


def cfg(name: str):
    return json.loads((ROOT / "config" / name).read_text(encoding="utf-8"))


class CommodityTagTests(unittest.TestCase):
    def setUp(self):
        self.tagger = CommodityTagger.from_config(cfg("commodities.json"))

    def test_english_and_portuguese_aliases(self):
        self.assertIn("soybeans", self.tagger.tag("U.S. soybean production forecast raised"))
        self.assertIn("soybeans", self.tagger.tag("producao de soja estimada em 172 milhoes"))

    def test_coal_mines_and_coal_ports_are_coal(self):
        for title in ("Russia bans coal handling in Vladivostok port", "Safety inspection shuts coal mines in Shanxi",
                      "Запрет на перевалку угля во Владивостоке отложен"):
            self.assertIn("thermal_coal", self.tagger.tag(title), title)
        self.assertNotIn("thermal_coal", self.tagger.tag("Coal-black paint wins design prize"))

    def test_indian_press_names_its_government(self):
        countries = CountryTagger.from_config(cfg("countries.json"))
        for title in ("Centre to undertake safety audit of all mines across country: Union Minister Reddy", "Centre asks all CMs to review mine safety following Chinakuri blast",
                      "Centre Orders Nationwide Mine Safety Audit After Chinakuri Blast",
                      "Bengal CM orders statewide mine safety audit after Chinakuri disaster"):
            self.assertEqual(countries.tag(title), ["IND"], title)
            self.assertTrue(mine_wide_head(title), title)
        self.assertEqual(countries.tag("Research Centre to open in spring"), [])

    def test_google_is_asked_slowly_and_left_alone_after_two_refusals(self):
        from unittest import mock
        from commodity_reports import build as b
        gn = [{"id": f"g{i}", "url": "https://news.google.com/rss/search?q=x"} for i in range(5)]
        sources = [gn[0], {"id": "own", "url": "https://example.org/feed"}, *gn[1:]]
        self.assertEqual(sorted(s["id"] for s in b.google_news_turns(sources, 3)), sorted(s["id"] for s in sources))
        self.assertEqual(b.google_news_turns(sources, 1)[0]["id"], "g1")
        real = [s for s in cfg("sources.json")["sources"] if s["id"].startswith("gn_")]
        self.assertTrue(real and all(b._asks_google(s) for s in real))
        for refuse, asked in ((False, 6), (True, 3)):
            calls, naps = [], []

            def fetch(s, **_):
                calls.append(s["id"])
                bad = refuse and s["id"].startswith("g")
                return {"source_id": s["id"], "ok": not bad, "count": 0, "items": [], "error": "HTTP Error 429" if bad else None}
            with mock.patch.object(b, "google_allowed", lambda: True), mock.patch.object(b, "fetch_source", fetch), mock.patch.object(b.time, "sleep", naps.append):
                _, status = b._collect_live(sources, ua="t", timeout=1, max_per=5)
            self.assertEqual(len(calls), asked)
            self.assertIn("own", calls)
            self.assertEqual(len(status), 6)
            self.assertEqual(sum(s["error"] == b.GNEWS_PAUSED for s in status), 4 if refuse else 0)
            self.assertEqual(naps, [b.GNEWS_COOL_DOWN] if refuse else [b.GNEWS_PAUSE] * 4)

    def test_a_build_asks_only_the_searches_that_waited_longest(self):
        from unittest import mock
        from commodity_reports import build as b
        sources = [{"id": f"g{i}", "url": "https://news.google.com/rss/search?q=x"} for i in range(5)] + [{"id": "own", "url": "https://example.org/feed"}]
        ask = lambda s, **_: {"source_id": s["id"], "ok": s["id"] != "g3", "count": 0, "items": [], "error": None if s["id"] != "g3" else "timeout"}
        before = {"g0": "2026-12-30T06", "g1": "2026-12-30T03", "g2": "2026-12-30T06", "g3": "2026-12-30T03"}  # g4 is new
        with mock.patch.object(b, "google_allowed", lambda: True), mock.patch.object(b, "fetch_source", ask), mock.patch.object(b.time, "sleep", lambda _: None), mock.patch.object(b, "GNEWS_PER_BUILD", 3):
            raw, status = b._collect_live(sources, ua="t", timeout=1, max_per=5, carried={"g0": ["kept"]}, asked_at=before, asked_count={"g0": 21})
        rows = {s["source_id"]: s for s in status}
        self.assertEqual(sorted(k for k, s in rows.items() if s["mode"] == "live"), ["g1", "g3", "g4", "own"])
        self.assertEqual((raw, rows["g0"]["asked_at"], rows["g0"]["asked_count"]), (["kept"], "2026-12-30T06", 21))
        self.assertEqual(rows["g3"]["asked_at"], "2026-12-30T03")  # it failed, so it stays first in line
        self.assertGreater(rows["g1"]["asked_at"], "2026-12-30T03")

    def test_address_lookups_rest_once_then_leave_google_alone(self):
        from unittest import mock
        from commodity_reports import build as b
        naps, asked = [], []
        with mock.patch.object(b.time, "sleep", naps.append), mock.patch.object(b.newsfilter, "resolve_google_news_url", lambda url, **_: asked.append(url)):
            resolve = b.make_gnews_resolver("t", 1)
            for n in range(9):
                resolve(str(n))
        self.assertEqual((len(asked), naps.count(b.GNEWS_COOL_DOWN)), (6, 1))

    def test_anglo_american_is_a_miner_not_the_united_states(self):
        tagged = tag_report(title="Anglo American extends Los Bronces copper mine suspension for 15 days", summary="",
                            commodity_tagger=self.tagger, country_tagger=CountryTagger.from_config(cfg("countries.json")))
        self.assertEqual(tagged.countries, [])

    def test_mine_wide_step_ignores_what_set_it_off(self):
        head = mine_wide_head("Indonesia tightens mine safety checks after China coal mine disaster")
        self.assertEqual(head, "Indonesia tightens mine safety checks")
        self.assertEqual(self.tagger.tag(head), [])
        self.assertTrue(mine_wide_head("ESDM perketat pengawasan keselamatan tambang usai kecelakaan di China"))
        for title in ("Iran naval mines halt Hormuz traffic", "Bitcoin mining companies halt operations", "Copper mine output rises",
                      "Mining companies report record profit"):
            self.assertEqual(mine_wide_head(title), "", title)

    def test_country_mines_come_from_the_resource_monitor(self):
        mined = mined_by_country()
        self.assertTrue({"thermal_coal", "nickel", "tin"} <= set(mined["IDN"]))
        self.assertNotIn("lithium", mined["IDN"])

    def test_rail_tariffs_on_coal_are_coal(self):
        for title in ("РЖД снизили тариф на перевозку угля в Китай", "Russian Railways cuts coal rail tariff to China"):
            self.assertIn("thermal_coal", self.tagger.tag(title), title)

    def test_russian_rail_feed_keeps_freight_tariffs_and_drops_other_goods(self):
        src = next(s for s in cfg("sources.json")["sources"] if s["id"] == "gn_russia_coal_rail")
        drop = re.compile(src["title_exclude"], re.I)
        for title in ("РЖД объявили о скидках до 20% на перевозку грузов в Китай через Амур",
                      "РЖД предоставят скидки на перевозки мяса и угля в спецконтейнерах на экспорт"):
            self.assertFalse(drop.search(title), title)
            self.assertTrue(self.tagger.has_context(title), title)
        for title in ("РЖД продлили скидки на перевозку нефтепродуктов", "РЖД открыли новый вокзал", "Тарифы на билеты РЖД вырастут"):
            self.assertTrue(drop.search(title), title)

    def test_bare_oil_is_not_crude(self):
        # Palm oil has its own window; it must not land on the crude board.
        hits = self.tagger.tag("Malaysia palm oil exports rise in July")
        self.assertIn("palm_oil", hits)
        self.assertNotIn("oil", hits)

    def test_natural_rubber_has_its_own_window(self):
        self.assertIn("rubber", self.tagger.tag("Thailand natural rubber exports fell 6 percent in August"))
        self.assertIn("rubber", self.tagger.tag("ANRPC: global NR production forecast at 14.9 million tonnes; rubber demand"))
        self.assertIn("rubber", self.tagger.tag("Harga karet alam naik, ekspor meningkat"))

    def test_crude_steel_and_crude_palm_oil_are_not_crude_oil(self):
        # worldsteel's monthly release and MPOB's CPO notices landed on the
        # crude oil board on the first live build (2026-09-26).
        self.assertNotIn("oil", self.tagger.tag("August 2026 crude steel production"))
        hits = self.tagger.tag("Crude palm oil exports rose 5% in August")
        self.assertIn("palm_oil", hits)
        self.assertNotIn("oil", hits)
        self.assertIn("oil", self.tagger.tag("Crude oil stocks fell 3 million barrels"))

    def test_unambiguous_rubber_names_need_no_market_term(self):
        # VRA headlines name the crop ("cao su") without an English market word.
        self.assertIn("rubber", self.tagger.tag("VRA mời tham gia hội nghị doanh nhân cao su Việt Nam"))
        self.assertNotIn("rubber", self.tagger.tag("Kinh tế Việt Nam giữ đà tích cực trước biến động lãi suất"))

    def test_rss_the_feed_is_not_rss_the_rubber_grade(self):
        # Every feed calls itself RSS; only the numbered grade means rubber.
        self.assertNotIn("rubber", self.tagger.tag("Subscribe to our RSS feed for market prices"))
        self.assertIn("rubber", self.tagger.tag("RSS3 prices at the Bangkok market rose"))

    def test_rubber_stamp_is_not_rubber(self):
        self.assertNotIn("rubber", self.tagger.tag("Parliament gives rubber-stamp approval to the budget"))

    def test_lead_the_verb_is_not_lead_the_metal(self):
        self.assertNotIn("lead", self.tagger.tag("Ministers lead the grain corridor talks"))
        self.assertIn("lead", self.tagger.tag("Refined lead output at the smelter fell 4 percent"))

    def test_ambiguous_nouns_need_market_context(self):
        self.assertNotIn("gold", self.tagger.tag("The team took gold at the championship"))
        self.assertIn("gold", self.tagger.tag("Gold mine output rose to 118 tonnes"))

    def test_coking_coal_is_its_own_window(self):
        hits = self.tagger.tag("Coking coal exports from Queensland fell 3 percent")
        self.assertIn("met_coal", hits)


class CountryTagTests(unittest.TestCase):
    def setUp(self):
        self.tagger = CountryTagger.from_config(cfg("countries.json"))

    def test_longest_alias_wins(self):
        self.assertEqual(self.tagger.tag("North Korea grain imports"), ["PRK"])
        self.assertEqual(self.tagger.tag("Papua New Guinea LNG"), ["PNG"])

    def test_lowercase_us_is_a_pronoun(self):
        self.assertEqual(self.tagger.tag("The ministry told us the harvest is late"), [])
        self.assertIn("USA", self.tagger.tag("US wheat exports climbed"))

    def test_producing_region_implies_country(self):
        self.assertIn("BRA", self.tagger.tag("Dryness across Mato Grosso delayed planting"))
        self.assertIn("USA", self.tagger.tag("Corn Belt rainfall was below normal"))


class RoutingTests(unittest.TestCase):
    """The rule that defines this feature: the text picks the window."""

    def setUp(self):
        self.commodity = CommodityTagger.from_config(cfg("commodities.json"))
        self.country = CountryTagger.from_config(cfg("countries.json"))

    def route(self, title, summary="", **kw):
        return tag_report(
            title=title,
            summary=summary,
            commodity_tagger=self.commodity,
            country_tagger=self.country,
            **kw,
        )

    def test_british_thermal_units_is_not_the_uk(self):
        # Real miscount, live EIA data: a purely domestic US gas report
        # quoting a price in "million British thermal units (MMBtu)" landed
        # on GBR's window because "British" alone reads as the country.
        t = self.route(
            "EIA raises natural gas price forecast following increased heating demand",
            "Natural gas prices rose sharply, averaging $7.72 per million British "
            "thermal units (MMBtu), as cold weather increased heating demand.",
            default_country="USA",
        )
        self.assertNotIn("GBR", t.countries)
        self.assertEqual(t.countries, ["USA"])

    def test_british_still_means_the_uk_outside_that_one_phrase(self):
        t = self.route("British wheat exports climb on strong harvest")
        self.assertIn("GBR", t.countries)

    def test_usda_report_about_brazil_goes_to_brazil(self):
        t = self.route(
            "Brazil wheat production lowered on dry Parana weather",
            "USDA lowered Brazil wheat production to 8.9 million tonnes.",
            default_country="USA",
        )
        self.assertEqual(t.commodities, ["wheat"])
        self.assertEqual(t.countries, ["BRA"])
        self.assertEqual(t.country_source, "text")

    def test_publisher_country_is_only_a_fallback(self):
        t = self.route(
            "Acompanhamento da safra: producao de soja sobe 3,4 por cento",
            default_country="BRA",
        )
        self.assertEqual(t.countries, ["BRA"])
        self.assertEqual(t.country_source, "source_default")

    def test_headline_country_outranks_body_country(self):
        t = self.route(
            "US soybean exports climb",
            "Argentina's drought pushed buyers to Gulf Coast supplies.",
        )
        self.assertEqual(t.countries[0], "USA")
        self.assertIn("ARG", t.countries)

    def test_world_balance_sheet_has_no_country(self):
        t = self.route("World wheat production forecast at a record 812 million tonnes")
        self.assertEqual(t.scope, "global")
        self.assertEqual(t.countries, [])


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.scorer = ReportScorer(cfg("series_catalog.json"))
        self.commodity = CommodityTagger.from_config(cfg("commodities.json"))
        self.country = CountryTagger.from_config(cfg("countries.json"))

    def make(self, title, summary="", published_at="2026-08-13T12:00:00+00:00"):
        raw = RawReport(
            source_id="us_usda_newsroom", agency="USDA", agency_ko="미 농무부",
            url=f"https://example.test/{abs(hash(title))}", title=title, summary=summary,
            published_at=published_at,
        )
        tagged = tag_report(
            title=title, summary=summary,
            commodity_tagger=self.commodity, country_tagger=self.country,
            default_country="USA",
        )
        apply_series_commodity_fallback(tagged, self.scorer, title, summary)
        return self.scorer.score(raw, tagged, now=NOW)

    def test_series_wrapper_headline_with_no_crop_name_still_tags(self):
        # Real-world case: USDA's own WASDE announcement headline often names
        # no crop at all ("USDA Releases September World Agricultural Supply
        # and Demand Estimates") even though the report revises corn, wheat,
        # soybeans and more. Without the series fallback this is dropped
        # outright by the "no commodity, no window" gate, and the dashboard
        # is left showing whatever older report happened to name a crop.
        wasde = self.make(
            "USDA Releases September World Agricultural Supply and Demand Estimates",
            "The monthly report updates supply and demand forecasts.",
        )
        self.assertIsNotNone(wasde)
        self.assertEqual(wasde.series_id, "USDA_WASDE")
        self.assertIn("corn", wasde.commodities)
        self.assertIn("wheat", wasde.commodities)

    def test_named_series_outranks_a_bare_mention(self):
        wasde = self.make("WASDE raises US soybean production to 4.52 billion bushels")
        chat = self.make("US soybean growers visit the state fair")
        self.assertIsNotNone(wasde)
        self.assertIsNotNone(chat)
        self.assertEqual(wasde.series_id, "USDA_WASDE")
        self.assertGreater(wasde.importance, chat.importance)

    def test_recency_decays(self):
        fresh = self.make("WASDE raises US corn yield", published_at="2026-08-13T12:00:00+00:00")
        stale = self.make("WASDE raises US corn yield estimate", published_at="2026-02-13T12:00:00+00:00")
        self.assertGreater(fresh.importance, stale.importance)

    def test_off_topic_release_is_dropped(self):
        self.assertIsNone(self.make("National School Lunch Week photo gallery"))
        self.assertIsNone(self.make("Secretary announces staff appointments"))

    def test_label_history_reweights_a_series(self):
        path = ROOT / "cache" / "_test_labels.jsonl"
        path.unlink(missing_ok=True)
        append_label(path, series_id="USDA_WASDE", url="u", title="t", label="promote")
        self.assertGreater(load_learned_multipliers(path)["USDA_WASDE"], 1.0)
        path.unlink()


class FeedParseTests(unittest.TestCase):
    def test_atom_and_rss_both_parse(self):
        source = {"id": "int_fao_newsroom", "agency": "FAO"}
        items = parse_feed((FIXTURES / "int_fao_newsroom.xml").read_text(encoding="utf-8"), source)
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0].url.startswith("https://www.fao.org/"))
        self.assertTrue(items[0].published_at.startswith("2026-08-07"))

    def test_rss_link_is_absolutized_against_the_feed_url(self):
        # Real bug, found in live EIA output: <link> came back as
        # "/pressroom/releases/press589.php" -- a relative path that resolved
        # against our own domain instead of eia.gov, 404ing the card's link.
        source = {"id": "us_eia_press", "agency": "EIA", "url": "https://www.eia.gov/rss/press_rss.xml"}
        body = """<?xml version="1.0"?><rss version="2.0"><channel>
            <item>
                <title>EIA press release</title>
                <link>/pressroom/releases/press589.php</link>
                <description>Body text.</description>
            </item>
        </channel></rss>"""
        items = parse_feed(body, source)
        self.assertEqual(items[0].url, "https://www.eia.gov/pressroom/releases/press589.php")

    def test_html_list_dedupes_and_absolutizes(self):
        source = {
            "id": "int_opec_press", "agency": "OPEC",
            "html": {"base": "https://www.opec.org", "item_href_re": "[^\"']*press_room[^\"']*"},
        }
        items = parse_html_list((FIXTURES / "int_opec_press.html").read_text(encoding="utf-8"), source)
        urls = [i.url for i in items]
        self.assertEqual(len(urls), len(set(urls)))
        self.assertTrue(all(u.startswith("https://www.opec.org/") for u in urls))
        self.assertNotIn("about_us", " ".join(urls))

    def test_fas_gain_cards_extracts_date_title_link_and_summary(self):
        # fas.usda.gov/data/search (report_type:10251) replaced gain.fas.usda.gov
        # in 2026: a Drupal Views listing that server-renders each result as a
        # .c-card block, confirmed from a real page source pasted by the operator.
        source = {
            "id": "us_fas_gain_reports", "agency": "USDA FAS GAIN",
            "html": {"base": "https://www.fas.usda.gov"},
        }
        body = (FIXTURES / "us_fas_gain_reports.html").read_text(encoding="utf-8")
        items = parse_fas_gain_cards(body, source)
        # Four cards in the fixture, one a duplicate (tracking query string) of
        # another -- three distinct reports.
        self.assertEqual(len(items), 3)

        brazil = next(i for i in items if i.title.startswith("Brazil"))
        self.assertEqual(brazil.url, "https://www.fas.usda.gov/data/gain/2026/08/brazil-oilseeds-and-products-update")
        self.assertEqual(brazil.published_at, "2026-08-31T15:00:00+00:00")
        self.assertIn("soybean production", brazil.summary)

    def test_fas_gain_cards_dedupes_the_tracking_query_string(self):
        source = {"id": "us_fas_gain_reports", "html": {"base": "https://www.fas.usda.gov"}}
        body = (FIXTURES / "us_fas_gain_reports.html").read_text(encoding="utf-8")
        items = parse_fas_gain_cards(body, source)
        urls = [i.url for i in items]
        self.assertEqual(len(urls), len(set(u.split("?", 1)[0] for u in urls)))
        self.assertEqual(sum(1 for u in urls if "saudi-arabia" in u), 1)


class NonLatinCaseTests(unittest.TestCase):
    def test_capitalized_vietnamese_country_names_match(self):
        tagger = CountryTagger.from_config(cfg("countries.json"))
        self.assertEqual(tagger.tag("Xuất khẩu cao su của Thái Lan tăng"), ["THA"])
        self.assertIn("VNM", tagger.tag("Ngành cao su Việt Nam"))


class HtmlListTitleTests(unittest.TestCase):
    def test_slug_title_is_decoded_and_capitalized(self):
        source = {"id": "int_anrpc", "html": {"base": "https://www.anrpc.org",
                                               "item_href_re": "/newsla/[^\"'#?]+"}}
        body = '<a href="/newsla/anrpc-releases-monthly-nr-statistical-report%2C-june-2026"><img/></a>'
        items = parse_html_list(body, source)
        self.assertEqual(items[0].title, "Anrpc releases monthly nr statistical report, june 2026")


class LongAnchorTests(unittest.TestCase):
    def test_a_card_wrapped_in_its_link_is_still_found(self):
        source = {"id": "int_wgc_press", "html": {"base": "https://www.gold.org",
                  "item_href_re": "(?:https://www\\.gold\\.org)?/news-and-events/press-releases/[a-z0-9-]{10,}"}}
        teaser = "<div class='card'><img src='x.jpg'/><p>" + ("lorem ipsum " * 60) + "</p></div>"
        body = f'<a href="/news-and-events/press-releases/world-gold-council-launches-standard">{teaser}</a>'
        items = parse_html_list(body, source)
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "World gold council launches standard")


class PdfSummaryTests(unittest.TestCase):
    def test_pdf_items_get_their_opening_text_and_known_ones_are_skipped(self):
        source = {"id": "int_ilzsg", "html": {"base": "https://www.ilzsg.org",
                                                "item_href_re": "[^\"']+\\.pdf"}}
        body = ('<a href="/wp-content/uploads/3.PRESS%20RELEASES/ILZSG%20Press%20Release%20August%202026.pdf">x</a>'
                '<a href="/wp-content/uploads/3.PRESS%20RELEASES/ILZSG%20Press%20Release%20July%202026.pdf">x</a>')
        items = parse_html_list(body, source)
        self.assertEqual(items[0].title, "ILZSG Press Release August 2026")
        fetched = []

        def fetch(url):
            fetched.append(url)
            return b"%PDF"

        n = add_pdf_summaries(items, fetch_pdf=fetch, extract=lambda b: "World  refined zinc\nsurplus of 45kt",
                              skip_urls={items[1].url})
        self.assertEqual(n, 1)
        self.assertEqual(items[0].summary, "World refined zinc surplus of 45kt")
        self.assertEqual(items[1].summary, "")
        self.assertEqual(len(fetched), 1)


class FasGainPagesTests(unittest.TestCase):
    """GAIN via FAS commodity/country pages, since /data/search is blocked."""

    def setUp(self):
        import json as _json

        self.store = _json.loads((FIXTURES / "us_fas_gain_reports.pages.json").read_text(encoding="utf-8"))
        self.source = {
            "id": "us_fas_gain_reports", "agency": "USDA FAS GAIN", "kind": "fas_gain_pages",
            "scope_hint": "global",
            "html": {
                "base": "https://www.fas.usda.gov",
                "list_urls": ["/data/commodities/coffee", "/regions/brazil", "/regions/nowhere"],
                "max_age_days": 150,
                "exclude_slug_re": "(exporter-guide|fairs-)",
                "slug_commodities": {"grain-and-feed": ["wheat", "corn", "rice"]},
            },
        }

    def fetch(self, url):
        if url not in self.store:
            raise FileNotFoundError(url)
        return self.store[url]

    def test_links_carry_year_and_month_and_drop_query_strings(self):
        links = gain_links(self.store["https://www.fas.usda.gov/data/commodities/coffee"])
        self.assertIn(("/data/gain/2026/08/vietnam-coffee-annual", 2026, 8), links)
        self.assertIn(("/data/gain/2026/08/brazil-oilseeds-and-products-update", 2026, 8), links)

    def test_reads_reports_skips_marketing_and_old_and_survives_a_dead_list_page(self):
        now = datetime(2026, 9, 26, tzinfo=timezone.utc)
        res = fetch_fas_gain_pages(self.source, fetch=self.fetch, max_items=40, now=now)
        self.assertTrue(res["ok"])
        urls = [i.url for i in res["items"]]
        # Same report linked from two list pages is read once.
        self.assertEqual(len(urls), len(set(urls)))
        self.assertEqual(len(urls), 3)
        self.assertFalse(any("exporter-guide" in u for u in urls))
        self.assertFalse(any("2025/01" in u for u in urls))

    def test_page_date_used_when_inside_the_url_month_else_month_precision(self):
        now = datetime(2026, 9, 26, tzinfo=timezone.utc)
        items = {i.title: i for i in fetch_fas_gain_pages(self.source, fetch=self.fetch, max_items=40, now=now)["items"]}
        brazil = items["Brazil: Oilseeds and Products Update"]
        self.assertEqual(brazil.published_at, "2026-08-31T15:00:00+00:00")
        self.assertEqual(brazil.date_precision, "day")
        self.assertIn("soybean production", brazil.summary)
        grain = items["Brazil: Grain and Feed Update"]
        self.assertEqual(grain.published_at, "2026-08-01T00:00:00+00:00")
        self.assertEqual(grain.date_precision, "month")
        # "Grain and Feed Update" names no crop; the slug prior supplies them.
        self.assertEqual(grain.commodity_hint, ["wheat", "corn", "rice"])

    def test_a_time_outside_the_url_month_is_not_trusted(self):
        body = '<meta property="og:title" content="X: Y" /><time datetime="2019-01-02T00:00:00Z">'
        item = parse_fas_gain_page(body, "https://x/data/gain/2026/08/x-y", 2026, 8, self.source)
        self.assertEqual(item.date_precision, "month")
        self.assertTrue(item.published_at.startswith("2026-08-01"))


class GainReuseAndBlockTests(FasGainPagesTests):
    def test_known_pages_are_not_fetched_again(self):
        now = datetime(2026, 9, 26, tzinfo=timezone.utc)
        first = fetch_fas_gain_pages(self.source, fetch=self.fetch, max_items=40, now=now)["items"]
        fetched = []

        def counting(url):
            fetched.append(url)
            return self.fetch(url)

        res = fetch_fas_gain_pages(self.source, fetch=counting, max_items=40, now=now, known=first)
        self.assertEqual(len(res["items"]), len(first))
        self.assertFalse(any("/data/gain/" in u for u in fetched))

    def test_a_blocked_site_stops_after_five_list_pages(self):
        calls = []

        def blocked(url):
            calls.append(url)
            raise OSError("403")

        source = dict(self.source, html=dict(self.source["html"], list_urls=[f"/regions/r{i}" for i in range(40)]))
        res = fetch_fas_gain_pages(source, fetch=blocked, max_items=40)
        self.assertFalse(res["ok"])
        self.assertEqual(len(calls), 5)


class GoogleFromMainOnlyTests(unittest.TestCase):
    def test_a_branch_or_local_build_never_asks_google(self):
        import os
        from unittest import mock
        from commodity_reports import build as b
        sources = [{"id": "g0", "url": "https://news.google.com/rss/search?q=x"}, {"id": "own", "url": "https://example.org/feed"}]
        kept = RawReport(source_id="g0", agency="A", agency_ko="A", url="https://a.example/1", title="Kept", summary="", published_at=None)
        for env, asked in (({}, ["own"]), ({"GITHUB_REF": "refs/heads/claude/x"}, ["own"]),
                           ({"GITHUB_REF": "refs/heads/main"}, ["g0", "own"]), ({"ASK_GOOGLE_NEWS": "1"}, ["g0", "own"])):
            calls = []
            fetch = lambda s, **_: calls.append(s["id"]) or {"source_id": s["id"], "ok": True, "count": 0, "items": [], "error": None}
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(b, "fetch_source", fetch), mock.patch.object(b.time, "sleep", lambda _: None):
                raw, status = b._collect_live(sources, ua="t", timeout=1, max_per=5, carried={"g0": [kept]}, asked_at={}, asked_count={"g0": 9})
            self.assertEqual(sorted(calls), asked, env)
            if "g0" not in asked:
                self.assertEqual((raw, status[0]["mode"], status[0]["asked_count"]), ([kept], "waiting", 9))


class CarryOverTests(unittest.TestCase):
    def test_failed_source_keeps_its_last_reports(self):
        from commodity_reports import build as build_mod

        sources = [{"id": "src_a", "agency": "A", "kind": "rss", "url": "https://a.example/feed"}]
        previous = {"items": [
            {"source_id": "src_a", "url": "https://a.example/1", "title": {"original": "Fresh"},
             "summary": "", "published_at": "2026-09-20T00:00:00+00:00"},
            {"source_id": "src_a", "url": "https://a.example/2", "title": {"original": "Stale"},
             "summary": "", "published_at": "2026-06-01T00:00:00+00:00"},
            {"source_id": "gone", "url": "https://b.example/1", "title": {"original": "Removed source"},
             "summary": "", "published_at": "2026-09-20T00:00:00+00:00"},
        ]}
        now = datetime(2026, 9, 26, tzinfo=timezone.utc)
        carried = build_mod.previous_raws(previous, sources, now)
        self.assertEqual([r.title for r in carried["src_a"]], ["Fresh"])
        self.assertNotIn("gone", carried)
        # A source with its own longer window (GAIN: 150 days) carries its
        # older reports too.
        long_src = [{"id": "src_a", "agency": "A", "kind": "fas_gain_pages", "url": "u", "html": {"max_age_days": 150}}]
        self.assertEqual(sorted(r.title for r in build_mod.previous_raws(previous, long_src, now)["src_a"]),
                         ["Fresh", "Stale"])

        orig = build_mod.fetch_source
        build_mod.fetch_source = lambda s, **kw: {"source_id": s["id"], "ok": False, "items": [],
                                                   "count": 0, "error": "HTTPError: 403"}
        try:
            raw, status = build_mod._collect_live(sources, ua="t", timeout=1, max_per=10, carried=carried)
        finally:
            build_mod.fetch_source = orig
        self.assertEqual([r.title for r in raw], ["Fresh"])
        self.assertEqual(status[0]["carried_over"], 1)
        self.assertFalse(status[0]["ok"])


class SourcePriorNeedsAMarketStoryTests(unittest.TestCase):
    def setUp(self):
        self.commodity = CommodityTagger.from_config(cfg("commodities.json"))
        self.country = CountryTagger.from_config(cfg("countries.json"))
        self.scorer = ReportScorer(cfg("series_catalog.json"))

    def tagged(self, title, summary=""):
        t = tag_report(title=title, summary=summary, commodity_tagger=self.commodity,
                       country_tagger=self.country, commodity_hint=["rubber"])
        apply_series_commodity_fallback(t, self.scorer, title, summary)
        return t.commodities

    def test_event_news_from_a_rubber_body_is_not_a_rubber_report(self):
        self.assertEqual(self.tagged(
            "Dr. suttipong angthong secretary general of the association of natural rubber producing "
            "countries anrpc took center stage as a distinguished speaker at the prestigious world "
            "elastomer technology and engineering forum wetef held in shanghai"), [])
        self.assertEqual(self.tagged("Anrpc strengthens global engagement at irgce 2026"), [])

    def test_market_news_and_named_reports_still_land(self):
        self.assertEqual(self.tagged("Anrpc releases monthly nr statistical report july 2026"), ["rubber"])
        self.assertEqual(self.tagged("Thailand to cut exports under new AETS quota"), ["rubber"])
        tin = tag_report(title="Tin to be traded on Indonesia's new commodity exchange", summary="",
                         commodity_tagger=self.commodity, country_tagger=self.country, commodity_hint=["tin"])
        self.assertEqual(tin.commodities, ["tin"])


class EventHeadlineTests(unittest.TestCase):
    def setUp(self):
        self.commodity = CommodityTagger.from_config(cfg("commodities.json"))
        self.country = CountryTagger.from_config(cfg("countries.json"))
        self.scorer = ReportScorer(cfg("series_catalog.json"))

    def score(self, title, summary=""):
        raw = RawReport(source_id="int_anrpc", agency="ANRPC", agency_ko="ANRPC", url="https://x/1",
                        title=title, summary=summary, published_at=None, commodity_hint=["rubber"])
        t = tag_report(title=title, summary=summary, commodity_tagger=self.commodity,
                       country_tagger=self.country, commodity_hint=["rubber"])
        apply_series_commodity_fallback(t, self.scorer, title, summary)
        return self.scorer.score(raw, t, now=NOW)

    def test_forum_and_meeting_headlines_are_dropped(self):
        self.assertIsNone(self.score("Sustainable natural rubber forum: aligning priorities for resilient supply chain"))
        self.assertIsNone(self.score("PEFC International and ANRPC convene to advance sustainability standards in the global natural rubber sector"))
        self.assertIsNone(self.score("VRA mời tham gia hội nghị và họp mặt doanh nhân cao su Việt Nam năm 2026"))
        # Slug-derived headline, diacritics gone.
        self.assertIsNone(self.score("Vra moi tham gia hoi nghi va hop mat doanh nhan cao su viet nam nam 2026"))

    def test_reports_and_figures_survive(self):
        self.assertIsNotNone(self.score("ANRPC releases Monthly NR Statistical Report July 2026"))
        self.assertIsNotNone(self.score("Natural rubber exports at the forum's host country fell 12%"))


class RelevanceByCommodityTests(unittest.TestCase):
    """EIA, crops, metals: only market stories, only the right window."""

    def setUp(self):
        self.commodity = CommodityTagger.from_config(cfg("commodities.json"))
        self.country = CountryTagger.from_config(cfg("countries.json"))
        self.scorer = ReportScorer(cfg("series_catalog.json"))

    def run_one(self, title, summary="", **raw_kw):
        raw = RawReport(source_id="s", agency="A", agency_ko="A", url="https://x/" + title[:20],
                        title=title, summary=summary, published_at=None, **raw_kw)
        t = tag_report(title=title, summary=summary, commodity_tagger=self.commodity,
                       country_tagger=self.country, commodity_hint=raw.commodity_hint,
                       commodity_text=raw.commodity_from)
        apply_series_commodity_fallback(t, self.scorer, title, summary)
        item = self.scorer.score(raw, t, now=NOW)
        return item.commodities if item else None

    def test_eia_electricity_is_not_crude_and_oil_market_news_is(self):
        self.assertIsNone(self.run_one("EIA forecasts strongest four-year growth in U.S. electricity demand since 2000"))
        self.assertIn("oil", self.run_one("EIA increases global oil production forecast after the opening of the Strait of Hormuz"))
        self.assertEqual(sorted(self.run_one("EIA releases latest Short-Term Energy Outlook amid Middle East conflict")),
                         ["gas", "oil", "thermal_coal"])
        self.assertNotIn("oil", self.commodity.tag("Malaysia palm oil production rose 4% in August"))
        self.assertNotIn("oil", self.commodity.tag("Brazil: Biofuels Annual -- ethanol blending and renewable diesel capacity"))

    def test_multi_commodity_series_reach_every_window_they_cover(self):
        # EIA's STEO revises oil, gas and coal even when the headline names oil only.
        got = self.run_one("Short-Term Energy Outlook: EIA expects lower crude oil prices")
        self.assertEqual(sorted(got), ["gas", "oil", "thermal_coal"])
        # An oil story that cites the STEO in its body is still an oil story.
        self.assertEqual(self.run_one("United States on track for record crude oil production in 2026",
                                      "In our latest Short-Term Energy Outlook we forecast 13.9 million b/d."),
                         ["oil"])
        # A single-commodity EIA story stays on its own window.
        self.assertEqual(self.run_one("EIA expects highest natural gas inventories in a decade heading into winter"), ["gas"])

    def test_housekeeping_notices_are_dropped(self):
        for title in ("USDA Crop Progress report delayed until 5pm ET",
                      "NASS suspends pecan estimates for December and January",
                      "USDA NASS to Re-Survey Operators with Previously Unharvested Corn and Soybeans",
                      "Aviso de pauta 2013 3o levantamento da safra de cafe 2026",
                      "MPOB(T/P)39/26 – Kerja-Kerja Penyelenggaraan Am Ladang Sawit",
                      "International Aluminium Institute Appoints Jonathan Grant as New Secretary General",
                      "IAI has new a Secretary General",
                      "NASS Reinstates Select Data Collection Programs and Reports"):
            self.assertIsNone(self.run_one(title, market_only=True), title)
        self.assertEqual(self.run_one("Produção de café é estimada em 67,6 milhões de sacas", market_only=True), ["coffee"])

    def test_a_publisher_name_in_the_body_is_not_its_supply_series(self):
        # MPOB_SUPPLY_DEMAND used to match on "mpob", so every MPOB post was
        # a series item and skipped the event filter.
        self.assertIsNone(self.run_one("Persidangan Kebangsaan Pekebun Kecil Sawit (PKPKS) 2026",
                                       "Anjuran MPOB di Kuala Lumpur.", market_only=True))

    def test_market_only_board_keeps_market_news_only(self):
        self.assertIsNone(self.run_one("Aluminium cans lead global beverage recycling", market_only=True))
        self.assertEqual(self.run_one("Gulf aluminium output collapses by 40% as global supply crisis deepens",
                                      market_only=True), ["aluminum"])

    def test_title_only_feed_ignores_crops_mentioned_in_passing(self):
        self.assertIsNone(self.run_one("Rewiring the Egg Supply Chain in Austria",
                                       "Feed made from imported soybean meal is a large share of costs.",
                                       market_only=True, commodity_from="title"))


class FirstSeenTests(unittest.TestCase):
    def test_first_seen_is_set_then_kept_across_builds(self):
        import json as _json
        import tempfile

        doc = build_commodity_reports(fetch_live=False, fixture_dir=FIXTURES, per_bucket=8, now=NOW)
        self.assertTrue(all(i["first_seen_at"] == NOW.isoformat() for i in doc["items"]))
        # A later live build reads the previous file; with nothing fetched the
        # items it republishes (none here) would keep their first_seen_at.
        # Exercise the carry directly through a fixture rebuild that names
        # the previous file.
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            _json.dump(doc, fh)
        from commodity_reports import build as build_mod

        later = datetime(2026, 8, 20, tzinfo=timezone.utc)
        orig = build_mod._collect_live
        raw_fixture, _ = build_mod._collect_fixtures(
            [s for s in build_mod.load_json(build_mod.CONFIG / "sources.json")["sources"] if s.get("enabled", True)],
            FIXTURES, 40, NOW)
        build_mod._collect_live = lambda *a, **k: (raw_fixture, [])
        try:
            doc2 = build_commodity_reports(fetch_live=True, per_bucket=8, now=later, previous_path=fh.name)
        finally:
            build_mod._collect_live = orig
        firsts = {i["id"]: i["first_seen_at"] for i in doc2["items"]}
        shared = set(firsts) & {i["id"] for i in doc["items"]}
        self.assertTrue(shared)
        self.assertTrue(all(firsts[i] == NOW.isoformat() for i in shared))


class ArchiveTests(unittest.TestCase):
    """The board keeps what scrolled off a feed, up to ARCHIVE_DAYS."""

    def test_scrolled_off_reports_stay_and_old_ones_go(self):
        from commodity_reports import build as build_mod

        now = datetime(2026, 9, 26, tzinfo=timezone.utc)
        sources = [{"id": "src_a", "agency": "A", "kind": "rss", "url": "https://a.example/feed"}]
        previous = {"items": [
            {"source_id": "src_a", "url": "https://a.example/old-but-recent", "title": {"original": "Recent"},
             "summary": "", "published_at": "2026-09-01T00:00:00+00:00"},
            {"source_id": "src_a", "url": "https://a.example/too-old", "title": {"original": "Too old"},
             "summary": "", "published_at": "2026-05-01T00:00:00+00:00"},
            {"source_id": "src_a", "url": "https://a.example/undated", "title": {"original": "Undated"},
             "summary": "", "published_at": None, "first_seen_at": "2026-06-01T00:00:00+00:00"},
        ]}
        carried = build_mod.previous_raws(previous, sources, now)
        self.assertEqual([r.title for r in carried["src_a"]], ["Recent"])

        fresh = RawReport(source_id="src_a", agency="A", agency_ko="A", url="https://a.example/new",
                          title="New", summary="", published_at="2026-09-25T00:00:00+00:00")
        orig = build_mod.fetch_source
        build_mod.fetch_source = lambda s, **kw: {"source_id": s["id"], "ok": True, "items": [fresh],
                                                   "count": 1, "error": None}
        try:
            raw, status = build_mod._collect_live(sources, ua="t", timeout=1, max_per=10, carried=carried)
        finally:
            build_mod.fetch_source = orig
        self.assertEqual(sorted(r.title for r in raw), ["New", "Recent"])
        self.assertEqual(status[0]["archived"], 1)

    def test_news_time_uses_month_end_and_first_seen(self):
        from commodity_reports.build import news_time

        now = datetime(2026, 9, 26, tzinfo=timezone.utc)
        self.assertEqual(news_time("2026-07-01T00:00:00+00:00", "month", None, now).date().isoformat(), "2026-07-31")
        self.assertEqual(news_time(None, None, "2026-09-20T00:00:00+00:00", now).date().isoformat(), "2026-09-20")
        self.assertEqual(news_time(None, None, None, now), now)


class BrowserRetryTests(unittest.TestCase):
    """MOFCOM resets the first connection and serves the next."""

    def _patched(self, outcomes):
        from commodity_reports import feeds
        calls = []

        def once(url, **kw):
            calls.append(kw["browser"])
            out = outcomes.pop(0)
            if isinstance(out, BaseException):
                raise out
            return out

        orig = feeds._fetch_text_once
        feeds._fetch_text_once = once
        self.addCleanup(setattr, feeds, "_fetch_text_once", orig)
        return feeds, calls

    def test_reset_then_page(self):
        import urllib.error
        feeds, calls = self._patched([urllib.error.URLError(ConnectionResetError(104, "reset")), "<html>ok</html>"])
        self.assertEqual(feeds.fetch_text("https://x", user_agent="t", browser=True, pause=0), "<html>ok</html>")
        self.assertEqual(calls, [True, True])

    def test_gives_up_after_retries_and_http_errors_are_final(self):
        import urllib.error
        feeds, calls = self._patched([OSError("reset")] * feeds_retries())
        with self.assertRaises(OSError):
            feeds.fetch_text("https://x", user_agent="t", browser=True, pause=0)
        self.assertEqual(len(calls), feeds_retries())

        feeds, calls = self._patched([urllib.error.HTTPError("https://x", 403, "Forbidden", {}, None)])
        with self.assertRaises(urllib.error.HTTPError):
            feeds.fetch_text("https://x", user_agent="t", browser=True, pause=0)
        self.assertEqual(len(calls), 1)

    def test_other_sources_are_tried_once(self):
        feeds, calls = self._patched([OSError("reset")])
        with self.assertRaises(OSError):
            feeds.fetch_text("https://x", user_agent="t", pause=0)
        self.assertEqual(calls, [False])


def feeds_retries():
    from commodity_reports import feeds
    return feeds.BROWSER_RETRIES


class ExportControlBoardTests(unittest.TestCase):
    """MOFCOM's export-control bureau: Chinese originals on their own board."""

    HTML = """
    <ul>
      <li><a href="https://aqygzj.mofcom.gov.cn/gywm/art/2014/art_10cb9b9b10ef40678ca0e7b533428487.html">联系方式</a></li>
      <li><a href="https://aqygzj.mofcom.gov.cn/gzdt/art/2026/art_5f65b9c9ea0a497f86578fd282dd0eee.html">中韩出口管制对话机制第三次会议及政企交流活动在陕西西安举行</a><span>2026-09-24</span></li>
      <li><a href="http://aqygzj.mofcom.gov.cn/gzdt/art/2024/art_fef437d2cf714402bcc7afa73daf9ba6.html">安全与管制局党支部受邀参加中央和国家机关“四强”党支部建设经验交流会</a></li>
      <li><a href="https://aqygzj.mofcom.gov.cn/zhxx/art/2026/art_90f295b25fce4401b72ddf1b9adac31f.html">商务部新闻发言人就将14家欧盟实体列入出口管制管控名单答记者问</a></li>
      <li><a href="https://aqygzj.mofcom.gov.cn/qdml/art/2026/art_aaaa0000000000000000000000000001.html">关于对稀土相关物项实施出口管制的公告</a></li>
      <li><a href="https://aqygzj.mofcom.gov.cn/zsyd/art/2023/art_88bb651d465d42a4afd455d943788a1a.html">中国的出口管制（白皮书）</a></li>
    </ul>"""

    def test_freight_board_keeps_untagged_headlines_without_a_control_reading(self):
        from commodity_reports import build as build_mod
        from commodity_reports.feeds import RawReport

        def fake_fetch(s, **kw):
            items = []
            if s["id"] == "gn_freight_dry_bulk":
                items = [RawReport(source_id=s["id"], agency="Splash247", agency_ko="Splash247", url="https://splash247.com/a", title="Capesize rates slump",
                                   summary="", published_at="2026-12-29T00:00:00+00:00", lang="en", weight=0.5, default_country=None, commodity_hint=[],
                                   scope_hint="global", board="freight", publisher_url="https://splash247.com")]
            return {"source_id": s["id"], "ok": bool(items), "items": items, "count": len(items), "error": None if items else "skipped"}

        orig = build_mod.fetch_source, build_mod.GNEWS_PAUSE, build_mod.google_allowed
        build_mod.fetch_source, build_mod.GNEWS_PAUSE, build_mod.google_allowed = fake_fetch, 0, lambda: True
        try:
            doc = build_commodity_reports(fetch_live=True, now=datetime(2026, 12, 30, tzinfo=timezone.utc))
        finally:
            build_mod.fetch_source, build_mod.GNEWS_PAUSE, build_mod.google_allowed = orig
        self.assertEqual(len(doc["boards"]["freight"]), 1)
        self.assertNotIn("control", doc["items"][0])
        self.assertEqual(doc["index"], {})

    def test_board_keeps_export_control_notices_in_chinese(self):
        from commodity_reports import build as build_mod
        from commodity_reports.feeds import parse_html_list

        def fake_fetch(s, **kw):
            if s["id"] != "cn_mofcom_aqygzj":
                return {"source_id": s["id"], "ok": False, "items": [], "count": 0, "error": "skipped"}
            items = parse_html_list(self.HTML, s)
            return {"source_id": s["id"], "ok": True, "items": items, "count": len(items), "error": None}

        orig = build_mod.fetch_source, build_mod.fetch_fas_gain_pages
        build_mod.fetch_source = fake_fetch
        build_mod.fetch_fas_gain_pages = lambda s, **kw: fake_fetch(s)
        try:
            doc = build_commodity_reports(fetch_live=True, now=datetime(2026, 10, 1, tzinfo=timezone.utc))
        finally:
            build_mod.fetch_source, build_mod.fetch_fas_gain_pages = orig

        by_id = {it["id"]: it for it in doc["items"]}
        board = [by_id[i] for i in doc["boards"]["export_controls"]]
        titles = [it["title"]["original"] for it in board]
        self.assertEqual(len(titles), 3, titles)
        self.assertIn("商务部新闻发言人就将14家欧盟实体列入出口管制管控名单答记者问", titles)
        # Contact page, party-branch news and the knowledge section stay out.
        self.assertFalse(any("联系方式" in t or "党支部" in t or "白皮书" in t for t in titles))
        # Dated row first; its date read off the list.
        self.assertEqual(board[0]["published_at"][:10], "2026-09-24")
        for it in board:
            self.assertIsNone(it["title"]["ko"])
            self.assertEqual(it["agency_url"], "https://aqygzj.mofcom.gov.cn/")
            self.assertTrue(it["url"].startswith("http"))
        # Tagged rare earths, but board_only: export controls are shown in the
        # 수출통제 모니터 only (2026-10-07), never on a commodity window.
        rare = [it for it in board if "稀土" in it["title"]["original"]][0]
        self.assertIn("rare_earths", rare["commodities"])
        indexed = {rid for b in doc["index"].values() for ids in b.values() for rid in ids}
        self.assertNotIn(rare["id"], indexed)


class GeminiAnnotatorTests(unittest.TestCase):
    """Optional translation: answers when it can, never breaks the build."""

    def _payload(self, rows):
        import json as _json
        return {"candidates": [{"content": {"parts": [{"text": _json.dumps(rows, ensure_ascii=False)}]}}]}

    def test_falls_through_a_retired_model_and_parses(self):
        import urllib.error
        from commodity_reports.gemini import GeminiAnnotator
        seen = []

        def post(url, body, key, timeout):
            seen.append(url.split("/models/")[1].split(":")[0])
            if len(seen) == 1:
                raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
            return self._payload([{"key": "a", "en": "Gallium export controls", "ko": "갈륨 수출통제",
                                   "measure": "export_restriction", "items": ["Gallium", "germanium"],
                                   "targets": ["usa"]}])

        ann = GeminiAnnotator("k", models=["gone-model", "live-model"], post=post)
        out = ann.annotate([{"key": "a", "title": "关于对镓锗实施出口管制", "lang": "zh", "control": True}])
        self.assertEqual(seen, ["gone-model", "live-model"])
        self.assertEqual(ann.model_used, "live-model")
        self.assertEqual(out["a"]["en"], "Gallium export controls")
        self.assertEqual(out["a"]["control"], {"measure": "export_restriction",
                                               "items": ["gallium", "germanium"], "targets": ["USA"]})

    def test_no_key_or_quota_error_means_no_translation(self):
        import urllib.error
        from commodity_reports.gemini import GeminiAnnotator
        self.assertEqual(GeminiAnnotator("").annotate([{"key": "a", "title": "x", "control": False}]), {})

        def post(url, body, key, timeout):
            raise urllib.error.HTTPError(url, 429, "RESOURCE_EXHAUSTED", {}, None)

        ann = GeminiAnnotator("k", models=["m"], post=post)
        self.assertEqual(ann.annotate([{"key": "a", "title": "x", "control": False}]), {})
        self.assertEqual(ann.error, "HTTP 429 on m")


class ExportControlTranslationTests(unittest.TestCase):
    """English before tagging: what the Chinese alias list misses still lands."""

    HTML = """
      <a href="https://aqygzj.mofcom.gov.cn/qdml/art/2026/art_bbbb0000000000000000000000000001.html">关于对钕铁硼永磁材料相关物项实施出口管制的公告</a>
      <a href="https://aqygzj.mofcom.gov.cn/qdml/art/2026/art_bbbb0000000000000000000000000002.html">关于对碲、铋相关物项实施出口管制的公告</a>"""

    def _build(self, annotator, previous=None):
        from commodity_reports import build as build_mod
        from commodity_reports.feeds import parse_html_list

        def fake_fetch(s, **kw):
            if s["id"] != "cn_mofcom_aqygzj":
                return {"source_id": s["id"], "ok": False, "items": [], "count": 0, "error": "skipped"}
            items = parse_html_list(self.HTML, s)
            return {"source_id": s["id"], "ok": True, "items": items, "count": len(items), "error": None}

        import json as _json
        import tempfile
        orig = build_mod.fetch_source, build_mod.fetch_fas_gain_pages
        build_mod.fetch_source = fake_fetch
        build_mod.fetch_fas_gain_pages = lambda s, **kw: fake_fetch(s)
        with tempfile.TemporaryDirectory() as tmp:
            prev_path = Path(tmp) / "prev.json"
            if previous is not None:
                prev_path.write_text(_json.dumps(previous, ensure_ascii=False), encoding="utf-8")
            try:
                return build_commodity_reports(
                    fetch_live=True, now=datetime(2026, 10, 1, tzinfo=timezone.utc), annotator=annotator,
                    previous_path=prev_path,
                )
            finally:
                build_mod.fetch_source, build_mod.fetch_fas_gain_pages = orig

    def test_translation_tags_and_reads_the_measure(self):
        from commodity_reports.gemini import GeminiAnnotator
        answers = {
            "钕铁硼": {"en": "Announcement on export controls on NdFeB (neodymium-iron-boron) permanent magnet items",
                     "ko": "네오디뮴 영구자석 품목 수출통제 공고", "measure": "export_restriction",
                     "items": ["ndfeb permanent magnets"], "targets": []},
            "碲": {"en": "Announcement on export controls on tellurium and bismuth items",
                   "ko": "텔루륨·비스무트 품목 수출통제 공고", "measure": "export_restriction",
                   "items": ["tellurium", "bismuth"], "targets": []},
        }
        calls = []

        def post(url, body, key, timeout):
            import json as _json
            listing = body["contents"][0]["parts"][0]["text"].split("Items:\n", 1)[1]
            items = _json.loads(listing)
            calls.append(len(items))
            rows = []
            for it in items:
                hit = next(v for k, v in answers.items() if k in it["title"])
                rows.append({"key": it["key"], **hit})
            return {"candidates": [{"content": {"parts": [{"text": _json.dumps(rows, ensure_ascii=False)}]}}]}

        doc = self._build(GeminiAnnotator("k", models=["m"], post=post))
        by_id = {it["id"]: it for it in doc["items"]}
        board = [by_id[i] for i in doc["boards"]["export_controls"]]
        self.assertEqual(len(board), 2)
        magnet = next(it for it in board if "钕铁硼" in it["title"]["original"])
        tellurium = next(it for it in board if "碲" in it["title"]["original"])
        # The Chinese title names no tracked commodity; its English does.
        self.assertEqual(magnet["commodities"], ["rare_earths"])
        self.assertTrue(magnet["title"]["en"].startswith("Announcement on export controls"))
        self.assertEqual(magnet["title"]["ko"], "네오디뮴 영구자석 품목 수출통제 공고")
        # Not a dashboard commodity -- kept for the export-controls window anyway.
        self.assertEqual(tellurium["commodities"], [])
        self.assertEqual(tellurium["control"]["items"], ["bismuth", "tellurium"])
        self.assertEqual(tellurium["control"]["measure"], "export_restriction")
        self.assertEqual(tellurium["control"]["issuer"], "CHN")
        self.assertEqual(tellurium["control"]["extracted_by"], "gemini")
        self.assertEqual(doc["translation"]["annotated"], 2)
        self.assertEqual(calls, [2])

    def test_without_a_key_the_board_still_fills_untranslated(self):
        from commodity_reports.gemini import GeminiAnnotator
        doc = self._build(GeminiAnnotator(""))
        by_id = {it["id"]: it for it in doc["items"]}
        board = [by_id[i] for i in doc["boards"]["export_controls"]]
        self.assertEqual(len(board), 2)
        for it in board:
            self.assertNotIn("en", it["title"])
            self.assertIsNone(it["control"]["measure"])
            self.assertEqual(it["control"]["issuer"], "CHN")
        self.assertFalse(doc["translation"]["enabled"])

    def test_previous_translation_is_reused_not_resent(self):
        from commodity_reports.gemini import GeminiAnnotator
        first = self._build(GeminiAnnotator(""))
        for it in first["items"]:
            if it["source_id"] == "cn_mofcom_aqygzj":
                it["title"]["en"] = "cached " + it["id"]
                it["title"]["ko"] = "캐시"
                it["control"] = {"measure": "other", "items": ["x"], "targets": []}

        def post(url, body, key, timeout):
            raise AssertionError("a cached headline was sent again")

        doc = self._build(GeminiAnnotator("k", models=["m"], post=post), previous=first)
        board = [it for it in doc["items"] if it["source_id"] == "cn_mofcom_aqygzj"]
        self.assertEqual(len(board), 2)
        self.assertTrue(all(it["title"]["en"].startswith("cached ") for it in board))
        self.assertEqual(doc["translation"]["reused"], 2)


class BoardOnlySourceTests(unittest.TestCase):
    """OFAC/BIS feed the export-controls board and no commodity window yet."""

    def test_ofac_action_stays_off_the_oil_board(self):
        from commodity_reports import build as build_mod
        from commodity_reports.feeds import parse_html_list
        html = """<a href="/recent-actions/20260930">Iran-related Designations; Shadow Fleet Crude Oil Tankers Identified</a>
                  <a href="/recent-actions/20260929_33">Publication of Cuba Sanctions Regulations</a>"""

        def fake_fetch(s, **kw):
            if s["id"] != "us_ofac_recent_actions":
                return {"source_id": s["id"], "ok": False, "items": [], "count": 0, "error": "skipped"}
            items = parse_html_list(html, s)
            return {"source_id": s["id"], "ok": True, "items": items, "count": len(items), "error": None}

        from commodity_reports.gemini import GeminiAnnotator
        orig = build_mod.fetch_source, build_mod.fetch_fas_gain_pages
        build_mod.fetch_source = fake_fetch
        build_mod.fetch_fas_gain_pages = lambda s, **kw: fake_fetch(s)
        try:
            doc = build_commodity_reports(fetch_live=True, now=datetime(2026, 10, 1, tzinfo=timezone.utc),
                                          annotator=GeminiAnnotator(""))
        finally:
            build_mod.fetch_source, build_mod.fetch_fas_gain_pages = orig
        by_id = {it["id"]: it for it in doc["items"]}
        board = [by_id[i] for i in doc["boards"]["export_controls"]]
        self.assertEqual(len(board), 2)
        tanker = next(it for it in board if "Tankers" in it["title"]["original"])
        self.assertEqual(tanker["published_at"][:10], "2026-09-30")
        self.assertEqual(tanker["control"]["issuer"], "USA")
        self.assertEqual(tanker["agency_url"], "https://ofac.treasury.gov/")
        self.assertIn("oil", tanker["commodities"])  # tagged, but...
        indexed = {rid for b in doc["index"].values() for ids in b.values() for rid in ids}
        self.assertNotIn(tanker["id"], indexed)       # ...on no commodity window


class ExporterSourcesTests(unittest.TestCase):
    """Russia, India and Indonesia feed the export-controls board (2026-10-02)."""

    @staticmethod
    def _source(sid):
        doc = json.loads((ROOT / "config" / "sources.json").read_text(encoding="utf-8"))
        return next(s for s in doc["sources"] if s["id"] == sid)

    def test_dgft_table_reads_the_description_cell_and_keeps_export_policy_rows(self):
        from commodity_reports.feeds import parse_html_table
        html = """<table><tr><th>Sl.No.</th><th>Number</th></tr>
          <tr><td>1</td><td>37/2026-27</td><td>2026-27</td>
              <td>Extension of timelines under RELIEF Intervention for Export Facilitation - reg.</td>
              <td>30/09/2026</td><td style="display:none">x</td>
              <td><a title="Download" href="https://content.dgft.gov.in/a/RELIEF Notif 37.pdf">Download</a></td></tr>
          <tr><td>2</td><td>35/2026-27</td><td>2026-27</td>
              <td>Amendment in the Export Policy of Wheat - reg.</td>
              <td>24/08/2026</td><td style="display:none">x</td>
              <td><a title="Download" href="https://content.dgft.gov.in/b/Scan wheat english.pdf">Download</a></td></tr>
          <tr><td>3</td><td>31/2026-27</td><td>2026-27</td>
              <td>Amendment in import policy of Raw Sugar</td>
              <td>20/08/2026</td><td style="display:none">x</td>
              <td><a href="https://content.dgft.gov.in/c/sugar.pdf">Download</a></td></tr></table>"""
        items = parse_html_table(html, self._source("in_dgft_notifications"))
        self.assertEqual(len(items), 1)
        wheat = items[0]
        self.assertEqual(wheat.title, "DGFT Notification 35/2026-27: Amendment in the Export Policy of Wheat - reg.")
        self.assertEqual(wheat.published_at[:10], "2026-08-24")
        self.assertEqual(wheat.url, "https://content.dgft.gov.in/b/Scan%20wheat%20english.pdf")
        self.assertEqual(wheat.board, "export_controls")

    def test_argentine_gazette_keeps_export_items(self):
        html = """
          <a href="/detalleAviso/primera/348894/20261014"><div class="linea-aviso">
            <p class="item">DERECHOS DE EXPORTACIÓN </p><p class="item-detalle"><small>Decreto 1180/2026</small></p>
            <p class="item-detalle"><small>DECTO-2026-1180-APN-PTE - Fíjanse alícuotas.</small></p></div></a>
          <a href="/detalleAviso/primera/348895/20261014"><div class="linea-aviso">
            <p class="item">NOMENCLATURA COMÚN DEL MERCOSUR </p><p class="item-detalle"><small>Decreto 1181/2026 - Derechos de importación.</small></p></div></a>
          <a href="/detalleAviso/primera/348894/20261014?anexos=1">anexos</a>"""
        items = parse_html_list(html, self._source("ar_boletin_oficial"))
        self.assertEqual(len(items), 1)
        self.assertTrue(items[0].title.startswith("DERECHOS DE EXPORTACIÓN Decreto 1180/2026"))
        self.assertEqual(items[0].published_at[:10], "2026-10-14")
        self.assertEqual(items[0].board, "export_controls")

    def test_russian_cabinet_feed_keeps_export_decisions_only(self):
        rss = """<?xml version="1.0"?><rss><channel>
          <item><title>Правительство продлило временный запрет на вывоз отдельных видов топлива производителями</title>
                <link>http://government.ru/docs/1/</link><pubDate>Wed, 01 Oct 2026 10:00:00 +0300</pubDate></item>
          <item><title>Правительство утвердило Концепцию развития математических наук</title>
                <link>http://government.ru/docs/2/</link><pubDate>Wed, 01 Oct 2026 09:00:00 +0300</pubDate></item>
        </channel></rss>"""
        items = parse_feed(rss, self._source("ru_government_docs"))
        self.assertEqual([it.url for it in items], ["http://government.ru/docs/1/"])
        self.assertEqual(items[0].board, "export_controls")

    def test_carried_over_items_keep_the_board_title_filter(self):
        from commodity_reports import build as build_mod
        src = self._source("id_kemendag")
        prev = {"items": [
            {"id": "a", "source_id": "id_kemendag", "url": "https://www.kemendag.go.id/a",
             "title": {"original": "HPE dan HR Emas Periode II Oktober 2026 Kembali Turun"}},
            {"id": "b", "source_id": "id_kemendag", "url": "https://www.kemendag.go.id/b",
             "title": {"original": "Pemerintah Tetapkan Larangan Ekspor Bijih Bauksit"}},
        ]}
        for it in prev["items"]:
            it["published_at"] = "2026-10-14T00:00:00+00:00"
        carried = build_mod.previous_raws(prev, [src], datetime(2026, 10, 20, tzinfo=timezone.utc))
        boards = {r.url: r.board for r in carried.get("id_kemendag", [])}
        self.assertIsNone(boards["https://www.kemendag.go.id/a"])
        self.assertEqual(boards["https://www.kemendag.go.id/b"], "export_controls")

    def test_indonesian_trade_ministry_only_puts_export_controls_on_the_board(self):
        rss = """<?xml version="1.0"?><rss><channel>
          <item><title>Pemerintah Tetapkan Larangan Ekspor Bijih Bauksit Mulai Juni</title>
                <link>https://www.kemendag.go.id/a</link></item>
          <item><title>HR CPO dan HPE Biji Kakao Naik pada Oktober 2026</title>
                <link>https://www.kemendag.go.id/b</link></item>
        </channel></rss>"""
        items = {it.url: it for it in parse_feed(rss, self._source("id_kemendag"))}
        self.assertEqual(items["https://www.kemendag.go.id/a"].board, "export_controls")
        self.assertIsNone(items["https://www.kemendag.go.id/b"].board)  # still a palm/cocoa report


class FederalRegisterTests(unittest.TestCase):
    BODY = json.dumps({"results": [
        {"title": "Antidumping Duty Order on Active Anode Material (Natural and Artificial Graphite) From China",
         "abstract": "Commerce issues an antidumping order on anode material made from graphite.",
         "html_url": "https://www.federalregister.gov/documents/2026/09/30/x-graphite", "publication_date": "2026-09-30",
         "agency_names": ["Commerce Department", "International Trade Administration"]},
        {"title": "Agency Information Collection Activities", "abstract": "A form that lists many materials in passing.",
         "html_url": "https://www.federalregister.gov/documents/2026/09/29/x-form", "publication_date": "2026-09-29",
         "agency_names": ["Interior Department"]},
        {"title": "", "html_url": "https://www.federalregister.gov/documents/x-empty"},
    ]})

    def test_parse_and_tag(self):
        from commodity_reports.feeds import parse_federal_register
        src = {"id": "fr", "agency": "FR", "agency_ko": "관보", "default_country": "USA", "kind": "federal_register"}
        items = parse_federal_register(self.BODY, src)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].published_at[:10], "2026-09-30")
        self.assertTrue(items[0].summary.startswith("Commerce Department; International Trade Administration:"))
        self.assertEqual(parse_federal_register("not json", src), [])
        # title_exclude drops a mineral-by-the-way title; title_prefix labels a bare feed title.
        src2 = dict(src, title_exclude="Information Collection")
        self.assertEqual(len(parse_federal_register(self.BODY, src2)), 1)
        from commodity_reports.feeds import _raw_from
        self.assertEqual(_raw_from({"id": "x", "title_prefix": "EIA: "}, title="Data For 10/05/26", url="u",
                                   summary="", published_at=None).title, "EIA: Data For 10/05/26")

    def test_queries_one_per_term_and_duplicates_collapse(self):
        from commodity_reports import build as build_mod
        from commodity_reports.feeds import federal_register_urls
        from commodity_reports.gemini import GeminiAnnotator
        src = {"id": "us_federal_register_minerals", "agency": "FR", "agency_ko": "관보", "default_country": "USA",
               "kind": "federal_register", "url": "https://www.federalregister.gov/", "enabled": True,
               "federal_register": {"terms": ["graphite", "\"rare earth\""], "per_page": 5}}
        urls = federal_register_urls(src)
        self.assertEqual(len(urls), 2)
        self.assertIn("conditions%5Bterm%5D=graphite", urls[0])
        self.assertIn("per_page=5", urls[0])

        calls = []

        def fake_fetch_text(url, **kw):
            calls.append(url)
            return self.BODY

        orig = build_mod.fetch_source
        from commodity_reports import feeds
        orig_text = feeds.fetch_text
        feeds.fetch_text = fake_fetch_text
        try:
            res = feeds.fetch_source(src, user_agent="t", timeout=1, max_items=10)
        finally:
            feeds.fetch_text = orig_text
        self.assertTrue(res["ok"])
        self.assertEqual(len(calls), 2)
        self.assertEqual(res["count"], 2)  # the two queries return the same documents: de-duplicated by URL


class TitleExcludeCarriedTests(unittest.TestCase):
    def test_exclusion_also_removes_a_report_carried_from_an_earlier_build(self):
        from commodity_reports import build as build_mod
        from commodity_reports.gemini import GeminiAnnotator
        import json as _json, tempfile
        now = datetime(2026, 10, 7, tzinfo=timezone.utc)
        prev = {"items": [
            {"source_id": "us_federal_register_minerals", "url": "https://fr.example/brake",
             "title": {"original": "Certain Brake Drums From China: graphite determination"}, "summary": "",
             "published_at": "2026-09-22T00:00:00+00:00"},
            {"source_id": "us_federal_register_minerals", "url": "https://fr.example/ore",
             "title": {"original": "Rare earth ore project in Wyoming"}, "summary": "",
             "published_at": "2026-09-23T00:00:00+00:00"},
        ]}
        orig = build_mod.fetch_source, build_mod.fetch_fas_gain_pages
        build_mod.fetch_source = lambda s, **kw: {"source_id": s["id"], "ok": False, "items": [], "count": 0, "error": "down"}
        build_mod.fetch_fas_gain_pages = lambda s, **kw: build_mod.fetch_source(s)
        try:
            with tempfile.TemporaryDirectory() as tmp:
                pp = Path(tmp) / "prev.json"
                pp.write_text(_json.dumps(prev), encoding="utf-8")
                doc = build_commodity_reports(fetch_live=True, now=now, annotator=GeminiAnnotator(""), previous_path=pp)
        finally:
            build_mod.fetch_source, build_mod.fetch_fas_gain_pages = orig
        titles = [it["title"]["original"] for it in doc["items"] if it["source_id"] == "us_federal_register_minerals"]
        self.assertEqual(titles, ["Rare earth ore project in Wyoming"])


class CommodityScopeTests(unittest.TestCase):
    """commodity_scope: a narrow source is never filed under anything else."""

    def test_grain_exchange_macro_column_is_not_an_oil_report(self):
        from commodity_reports import build as build_mod

        def raw(url, title):
            return RawReport(source_id="ar_bcr", agency="BCR", agency_ko="BCR", url=url, title=title,
                             summary="", published_at="2026-09-25T00:00:00+00:00", lang="es",
                             default_country="ARG", commodity_scope=["soybeans", "corn", "wheat"])

        items = [
            raw("https://bcr.example/macro", "Reservas internacionales y petróleo marcan la agenda económica y financiera"),
            raw("https://bcr.example/maiz", "Maíz en racha: más de un millón de toneladas de maíz exportadas por semana"),
        ]

        def fake_fetch(s, **kw):
            ok = s["id"] == "ar_bcr"
            return {"source_id": s["id"], "ok": ok, "items": items if ok else [],
                    "count": len(items) if ok else 0, "error": None if ok else "skipped"}

        orig = build_mod.fetch_source, build_mod.fetch_fas_gain_pages
        build_mod.fetch_source = fake_fetch
        build_mod.fetch_fas_gain_pages = lambda s, **kw: fake_fetch(s)
        try:
            doc = build_commodity_reports(fetch_live=True, now=datetime(2026, 9, 26, tzinfo=timezone.utc))
        finally:
            build_mod.fetch_source, build_mod.fetch_fas_gain_pages = orig
        bcr = {it["url"]: it["commodities"] for it in doc["items"] if it["source_id"] == "ar_bcr"}
        self.assertNotIn("https://bcr.example/macro", bcr)
        self.assertEqual(bcr.get("https://bcr.example/maiz"), ["corn"])


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.doc = build_commodity_reports(
            fetch_live=False, fixture_dir=FIXTURES, per_bucket=8, now=NOW
        )

    def test_schema_and_stats(self):
        self.assertEqual(self.doc["schema_version"], "commodity-reports-v1")
        self.assertGreaterEqual(self.doc["stats"]["published"], 4)
        # Feeds with no fixture must be reported, not silently counted as empty.
        self.assertTrue(any(s.get("error") == "fixture_missing" for s in self.doc["feed_status"]))

    def test_nass_ag_prices_routes_to_every_commodity_it_names(self):
        # Real-world case: NASS's "Agricultural Prices" is one report covering many
        # crops at once. It has to land on each commodity's USA window, not just one,
        # and be recognized as the named series rather than an unranked mention.
        index = self.doc["index"]
        by_id = {i["id"]: i for i in self.doc["items"]}
        for commodity in ("corn", "wheat", "soybeans"):
            ids = index[commodity]["USA"]
            matches = [rid for rid in ids if by_id[rid]["series_id"] == "USDA_AG_PRICES"]
            self.assertTrue(matches, f"Agricultural Prices missing from {commodity}·USA")

    def test_report_with_no_tracked_commodity_is_dropped(self):
        # "Egg Products" names no commodity this dashboard tracks (no egg window
        # exists). Dropped -- no review queue to land in, by design for now.
        titles = [it["title"]["original"] for it in self.doc["items"]]
        self.assertNotIn("Egg Products", titles)
        self.assertNotIn("pending_review", self.doc)

    def test_windows_are_addressable_by_commodity_and_iso3(self):
        # br_conab and int_fao_newsroom are disabled (config/sources.json,
        # 2026-09-02: confirmed dead on the first live Actions run) so their
        # fixtures are intentionally excluded here -- this asserts cross-cutting
        # indexing via sources that are actually enabled.
        index = self.doc["index"]
        self.assertIn("USA", index["soybeans"])
        self.assertIn("BRA", index["wheat"])
        self.assertIn(GLOBAL_BUCKET, index["oil"])

    def test_bucket_order_is_newest_first_even_over_a_less_important_report(self):
        # soybeans/USA holds two real fixture reports: the Aug-12 WASDE release
        # (importance 5.24, the higher of the two) and the Aug-31 Agricultural
        # Prices release (5.11). Display order must be by date -- the operator
        # was reading a live board where the day's actual top release sat below
        # an older, slightly higher-scored administrative one, and asked for
        # newest-first instead. Importance still decides which reports make the
        # per_bucket cut; only the order they're shown in changed.
        by_id = {i["id"]: i for i in self.doc["items"]}
        ids = self.doc["index"]["soybeans"]["USA"]
        dates = [by_id[rid]["published_at"] for rid in ids]
        self.assertEqual(dates, sorted(dates, reverse=True))
        self.assertTrue(dates[0].startswith("2026-08-31"))

    def test_every_indexed_id_resolves_to_an_item(self):
        ids = {i["id"] for i in self.doc["items"]}
        for buckets in self.doc["index"].values():
            for rows in buckets.values():
                self.assertTrue(set(rows) <= ids)

    def test_items_carry_what_the_card_renders(self):
        item = next(i for i in self.doc["items"] if "WASDE" in (i["summary"] or ""))
        self.assertTrue(item["url"].startswith("https://"))
        self.assertTrue(item["summary"])
        self.assertEqual(item["agency_ko"], "미 농무부")
        self.assertEqual(item["series_id"], "USDA_WASDE")

    def test_no_orphan_items(self):
        referenced = {r for b in self.doc["index"].values() for rows in b.values() for r in rows}
        self.assertEqual({i["id"] for i in self.doc["items"]}, referenced)


class NuclearAndBauxiteWindowTests(unittest.TestCase):
    """Bauxite, uranium and uranium ore have their own menus (2026-10-16); the
    report keys are the menu keys, so each needs a window of its own."""

    def setUp(self):
        self.tagger = CommodityTagger.from_config(cfg("commodities.json"))

    def test_bauxite_is_its_own_window_not_aluminum(self):
        hits = self.tagger.tag("Guinea bauxite exports rise as new mines ramp up")
        self.assertIn("bauxite", hits)
        self.assertNotIn("aluminum", hits)

    def test_aluminum_and_alumina_stay_in_the_aluminum_window(self):
        hits = self.tagger.tag("Alumina refinery restart lifts aluminium output")
        self.assertIn("aluminum", hits)
        self.assertNotIn("bauxite", hits)

    def test_uranium_news_lands_in_both_uranium_windows(self):
        hits = self.tagger.tag("Cameco lifts uranium production guidance as spot price climbs")
        self.assertIn("uranium", hits)
        self.assertIn("uranium_ore", hits)

    def test_reactor_news_without_the_metal_is_not_uranium(self):
        self.assertEqual(self.tagger.tag("BWXT microreactor selected for Canadian project"), [])

    def test_enrichment_and_nuclear_fuel_land_in_the_uranium_windows(self):
        # User decision 2026-10-22: the uranium windows carry enrichment and
        # fuel-cycle news too, even when the headline never says "uranium".
        for title in ("Urenco to expand enrichment capacity in New Mexico",
                      "Centrus signs SWU supply contract with US utility",
                      "Kazatomprom and partners sign nuclear fuel supply deal",
                      "Orano UF6 conversion output rises",
                      "Westinghouse opens fuel fabrication line in Sweden",
                      "한수원, 핵연료 장기 공급 계약 체결",
                      "中核集团核燃料产能扩张"):
            hits = self.tagger.tag(title)
            self.assertIn("uranium", hits, title)
            self.assertIn("uranium_ore", hits, title)

    def test_enrichment_without_fuel_context_is_not_uranium(self):
        for title in ("Data enrichment startup raises Series A",
                      "Nutrient enrichment of flour mandated",
                      "Fuel prices rise at the pump"):
            hits = self.tagger.tag(title)
            self.assertNotIn("uranium", hits, title)
            self.assertNotIn("uranium_ore", hits, title)

    def test_minor_goods_are_tagged_without_catching_lookalikes(self):
        tag = CommodityTagger.from_config(cfg("commodities.json")).tag
        for title, key in (("China tightens antimony export licences", "antimony"), ("Indonesia ferronickel exports rise", "ferroalloys"),
                           ("Morocco phosphate rock output up", "phosphate"), ("Russia sets barley export quota", "barley"), ("Ukraine sunflower oil duty", "sunflower")):
            self.assertIn(key, tag(title), title)
        for title in ("Chipmaker unveils silicon wafer", "Sunflower festival opens", "Quartz watch sales climb", "Lithium iron phosphate battery plant opens"):
            self.assertFalse({"silicon", "sunflower", "phosphate"} & set(tag(title)), title)

    def test_rkab_headlines_are_kept(self):
        tag = CommodityTagger.from_config(cfg("commodities.json")).tag
        self.assertEqual(tag("RKAB Batubara 2027 Dipangkas, PNBP dan Pasokan PLTU Domestik Berpotensi Tertekan"), ["thermal_coal"])
        self.assertEqual(cfg("news_outlets.json")["outlet_commodities"]["nikel.co.id"], ["nickel"])

    def test_every_watched_issue_catches_its_own_headline(self):
        from commodity_reports.issues import issue_for, load_issues
        topics, known = load_issues(), set(cfg("commodities.json")["commodities"])
        self.assertEqual(len({t["id"] for t in topics}), len(topics))
        for t in topics:
            self.assertEqual((issue_for(t["example"], t["iso3"], t["commodities"][:1], [t]) or {}).get("id"), t["id"], t["example"])
            self.assertLessEqual(set(t["commodities"]), known, t["id"])

    def test_orders_of_the_russian_antimonopoly_service_go_to_their_goods(self):
        from commodity_reports.issues import goods_for, issue_for, load_issues
        topics = load_issues()
        for title, issue, goods in (
                ("ФАС рассматривает расширение перечня угольных марок с нормативами обязательных биржевых продаж", "rus-fas", ["thermal_coal", "met_coal"]),
                ("ФАС призвала нарастить биржевые продажи удобрений в 2027 году", "rus-fas", ["urea", "phosphate", "potash"]),
                ("ФАС продлила приостановку спецправил расчета цен при госзакупках топлива", "rus-fas", ["light_oils"]),
                ('Минюст зарегистрировал приказ ФАС об индексации тарифов "Транснефти" на 5,1%', "rus-fas", ["oil"]),
                ("ФАС установила надбавку 4% к грузовым железнодорожным тарифам", "rus-coal-rail", ["thermal_coal", "met_coal"]),
                ("ФАС проверит цены на яйца", None, []), ("ФАС оштрафовала банк за рекламу", None, [])):
            found = issue_for(title, ["RUS"], [], topics)
            self.assertEqual(((found or {}).get("id"), goods_for(found, title)), (issue, goods), title)

    def test_russian_stems_do_not_match_inside_other_words(self):
        tag = CommodityTagger.from_config(cfg("commodities.json")).tag
        for title in ("ФАС установила надбавку 4% к грузовым железнодорожным тарифам", "С Новым годом и Рождеством Христовым!", "Отложенные риски 2026-го"):
            self.assertEqual(tag(title), [], title)
        self.assertEqual(tag("Россия увеличила экспорт железной руды"), ["iron_ore"])
        self.assertEqual(tag("Урожай риса вырос"), ["rice"])

    def test_tariffs_and_state_buyers_reach_the_right_issue(self):
        from commodity_reports.issues import issue_for, load_issues
        find = lambda title, where, goods=(): (issue_for(title, where, goods, load_issues()) or {}).get("id")
        self.assertEqual(find("Trump imposes 15% tariff on refined copper imports from January 1", [], ["copper"]), "usa-232")
        self.assertIsNone(find("India weighs copper producers' requests for import tariffs", ["IND"], ["copper"]))
        self.assertIsNone(find("Telkom TLKM Lepas Kepemilikan Mediacast ke Danantara", ["IDN"]))
        self.assertEqual(find("Уравнение для угля: что мешает согласованию интересов на российской железной дороге", ["RUS"], ["thermal_coal"]), "rus-coal-rail")
        self.assertIsNone(find("В Таджикистане построят новые железнодорожные грузовые терминалы", ["RUS"]))

    def test_every_issue_says_how_much_it_matters_to_each_commodity_and_why(self):
        from commodity_reports.issues import load_issues
        for t in load_issues():
            self.assertEqual(list(t["weights"]), t["commodities"], t["id"])
            for goods, x in t["weights"].items():
                self.assertIn(x["w"], (1, 2, 3), (t["id"], goods))
                self.assertIn(x["by"], ("share", "judgement"), (t["id"], goods))
                self.assertTrue(x["why"], (t["id"], goods))

    def test_every_commodity_has_an_issue_to_watch(self):
        from commodity_reports.issues import load_issues
        watched = {c for t in load_issues() for c in t["commodities"]}
        self.assertEqual(set(cfg("commodities.json")["commodities"]) - watched, set())

    def test_a_charge_on_all_russian_rail_freight_is_coal_news(self):
        # 2026-12-30: the order names no commodity and was never seen.
        from commodity_reports.issues import issue_for, load_issues
        for title in ("ФАС установила надбавку 4% к грузовым железнодорожным тарифам", "ФАС предложила надбавку к тарифу ОАО РЖД на безопасность в 4%"):
            self.assertEqual(issue_for(title, ["RUS"], [], load_issues())["id"], "rus-coal-rail")
        for title in ("РЖД ввели скидки на билеты в купе", "РЖД отменили поезда из-за снегопада", "Более 30 тыс. человек остались без воды"):
            self.assertIsNone(issue_for(title, ["RUS"], [], load_issues()), title)

    def test_a_watched_issue_needs_its_country_and_its_goods(self):
        from commodity_reports.issues import issue_for, load_issues
        topics = load_issues()
        find = lambda title, countries, goods=(): (issue_for(title, countries, goods, topics) or {}).get("id")
        self.assertEqual(find("Sengkarut RKAB 2026, Blackout hingga Riuh Antrean Beli BBM", ["IDN"]), "idn-rkab")
        self.assertEqual(find("Indonesia to charge new levy on some miners", ["IDN"]), "idn-levy")
        self.assertIsNone(find("Indonesia raises tourist levy in Bali", ["IDN"]))
        self.assertIsNone(find("Kenya to charge new levy on some miners", ["KEN"]))
        self.assertIsNone(find("Kazatomprom opens gold unit", ["KAZ"], ["gold"]))
        for title, where in (("Brazil's top corn ethanol producers burned wood from the Amazon rainforest", "BRA"), ("An artificial reef off Port Hedland, six years on", "AUS"),
                             ("Aurubis' Hamburg copper smelter to shut for 50-day maintenance", "DEU"), ("Stocks little changed in US", "USA")):
            self.assertIsNone(find(title, [where]), title)

    def test_every_google_search_is_limited_to_recent_news(self):
        self.assertEqual([s["id"] for s in cfg("sources.json")["sources"] if "//news.google.com/" in s["url"] and "when" not in s["url"]], [])

    def test_manganese_ore_still_lands_in_manganese(self):
        self.assertIn("manganese", self.tagger.tag("Gabon manganese ore exports to China"))
        self.assertIn("manganese", self.tagger.tag("加蓬锰矿出口"))

    def test_every_new_source_names_a_known_commodity_and_country(self):
        known = set(cfg("commodities.json")["commodities"])
        countries = set(cfg("countries.json")["countries"])
        for src in cfg("sources.json")["sources"]:
            for key in (src.get("commodity_hint") or []) + (src.get("commodity_scope") or []):
                self.assertIn(key, known, f"{src['id']} names unknown commodity {key}")
            if src.get("default_country"):
                self.assertIn(src["default_country"], countries, src["id"])


class NewProducerCountryTests(unittest.TestCase):
    """Producer countries of the new menus (bauxite, uranium, manganese ore)
    must be clickable on the map, so a headline naming them has to tag them."""

    def setUp(self):
        self.tagger = CountryTagger.from_config(cfg("countries.json"))

    def test_producer_countries_are_tagged(self):
        self.assertEqual(self.tagger.tag("Jamaica bauxite levy raised"), ["JAM"])
        self.assertEqual(self.tagger.tag("Comilog manganese ore from Gabon"), ["GAB"])
        self.assertEqual(self.tagger.tag("Niger uranium mine Arlit output"), ["NER"])
        self.assertEqual(self.tagger.tag("Namibia uranium exports to China"), ["NAM", "CHN"])

    def test_new_mexico_is_not_mexico(self):
        from commodity_reports.tag import _strip_false_country_collocations as strip
        # The state is a US region now, not a stripped phrase: it tags the
        # US instead of nothing (a world publisher has no default country).
        self.assertEqual(self.tagger.tag(strip("Grants Reclamation Project, New Mexico")), ["USA"])
        self.assertEqual(self.tagger.tag(strip("Weekly retail prices: New England 4.347")), ["USA"])
        # The state is not Mexico; the country named separately is kept.
        self.assertEqual(
            set(self.tagger.tag(strip("Urenco USA in New Mexico expands; Mexico imports enriched uranium"))),
            {"USA", "MEX"},
        )
        self.assertEqual(self.tagger.tag(strip("Urenco USA expansion in New Mexico")), ["USA"])

    def test_us_dollar_sign_is_not_the_united_states(self):
        from commodity_reports.tag import _strip_false_country_collocations as strip
        for text in ("Govt targets up to US$50 billion in nickel exports",
                     "Precio spot del carbonato de litio alcanzó US$ 19.525 por tonelada"):
            self.assertEqual(self.tagger.tag(strip(text)), [], text)
        # The country is still found when it is named as one.
        self.assertEqual(self.tagger.tag(strip("US tariffs hit nickel; US$50 billion at stake")), ["USA"])
        self.assertEqual(self.tagger.tag(strip("U.S. sanctions cut US$2 billion of exports")), ["USA"])

    def test_congo_means_the_drc_unless_it_says_otherwise(self):
        self.assertEqual(self.tagger.tag("Congo cobalt export quota extended"), ["COD"])
        self.assertEqual(set(self.tagger.tag("Congo's Tshisekedi meets Zambia on the Lobito corridor")), {"COD", "ZMB"})
        self.assertEqual(self.tagger.tag("Republic of the Congo oil output"), ["COG"])
        self.assertEqual(set(self.tagger.tag("Congo-Brazzaville signs a deal; Democratic Republic of the Congo objects")), {"COD", "COG"})

    def test_more_african_producers_are_clickable(self):
        for text, iso in [("Botswana copper output", "BWA"), ("Madagascar graphite exports", "MDG"),
                          ("Mauritania's first uranium mine", "MRT"), ("Rwanda tin and tantalum", "RWA"),
                          ("Sudan gold smuggling", "SDN"), ("Malawi rare earths", "MWI")]:
            self.assertEqual(self.tagger.tag(text), [iso], text)

    def test_niger_is_not_nigeria(self):
        self.assertEqual(self.tagger.tag("Nigeria crude exports in the Niger Delta"), ["NGA"])
        self.assertEqual(self.tagger.tag("Nigerian output rises"), ["NGA"])

    def test_guinea_lookalikes(self):
        from commodity_reports.tag import _strip_false_country_collocations as strip
        self.assertEqual(self.tagger.tag(strip("Guinea-Bissau bans bauxite exports")), ["GNB"])
        self.assertEqual(self.tagger.tag(strip("Gulf of Guinea piracy hits shipping")), [])
        self.assertEqual(self.tagger.tag(strip("Bauxite deposits on New Guinea island")), [])
        self.assertEqual(self.tagger.tag(strip("Papua New Guinea gold output")), ["PNG"])
        self.assertEqual(self.tagger.tag(strip("Guinea bauxite exports at Boke")), ["GIN"])

    def test_west_african_cotton_report_keeps_its_countries(self):
        # FAS's "Senegal: Cotton" covers Burkina Faso and Mali too; before SEN
        # and BFA existed it was filed under Mali alone.
        r = tag_report(
            title="Senegal: Cotton and Products Update",
            summary="Burkina Faso, Mali, and Senegal combined MY 2026/27 cotton area harvested is forecast to decrease",
            commodity_tagger=CommodityTagger.from_config(cfg("commodities.json")),
            country_tagger=self.tagger,
        )
        self.assertEqual(r.countries[0], "SEN")
        self.assertEqual(set(r.countries), {"SEN", "BFA", "MLI"})


class BauxiteIsNotAluminiumTests(unittest.TestCase):
    def setUp(self):
        self.tagger = CommodityTagger.from_config(cfg("commodities.json"))

    def test_ore_names_stay_off_the_aluminium_window(self):
        for text in ("US imports of aluminium ore fall", "Aluminum ores exports from Guinea",
                     "铝土矿进口量增加", "알루미늄광 수입 증가"):
            self.assertEqual(self.tagger.tag(text), ["bauxite"], text)

    def test_metal_and_alumina_still_aluminium(self):
        self.assertEqual(self.tagger.tag("Aluminium smelter output rises"), ["aluminum"])
        self.assertEqual(set(self.tagger.tag("Alcoa bauxite and alumina production")), {"aluminum", "bauxite"})
        self.assertEqual(self.tagger.tag("铝价格上涨"), ["aluminum"])


class TwinWindowCapTests(unittest.TestCase):
    """uranium and uranium_ore share their aliases; the three-commodity cap
    must keep or drop them together."""

    def setUp(self):
        self.ct = CommodityTagger.from_config(cfg("commodities.json"))
        self.yt = CountryTagger.from_config(cfg("countries.json"))

    def tag(self, title):
        return tag_report(title=title, summary="", commodity_tagger=self.ct, country_tagger=self.yt).commodities

    def test_twins_share_one_slot(self):
        self.assertEqual(self.tag("Uranium, copper and gold output rises in Australia"),
                         ["gold", "copper", "uranium", "uranium_ore"])

    def test_twins_dropped_together_when_over_cap(self):
        got = self.tag("Uranium, copper, gold and silver output rises in Australia")
        self.assertEqual(len(got), 3)
        self.assertEqual("uranium" in got, "uranium_ore" in got)

    def test_cap_unchanged_for_ordinary_windows(self):
        self.assertEqual(self.ct.cap(["gold", "silver", "copper", "zinc"], 3), ["gold", "silver", "copper"])


class BareDateIsUtcTests(unittest.TestCase):
    def test_bare_date_does_not_depend_on_machine_zone(self):
        import os
        import time
        from commodity_reports.feeds import parse_date
        if not hasattr(time, "tzset"):
            self.skipTest("tzset unavailable")
        before = os.environ.get("TZ")
        try:
            for zone in ("Asia/Seoul", "America/Los_Angeles", "UTC"):
                os.environ["TZ"] = zone
                time.tzset()
                self.assertEqual(parse_date("2026-09-30"), "2026-09-30T00:00:00+00:00", zone)
                self.assertEqual(parse_date("2026-09-30T09:00:00+09:00"), "2026-09-30T00:00:00+00:00", zone)
        finally:
            if before is None:
                os.environ.pop("TZ", None)
            else:
                os.environ["TZ"] = before
            time.tzset()


class AggregatorFeedTests(unittest.TestCase):
    """Google News style feeds: the outlet is in <source>, not the feed owner."""

    FEED = """<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>
    <item><title>Indonesia weighs nickel smelter freeze - Reuters</title>
      <link>https://news.google.com/rss/articles/AAA</link><pubDate>Tue, 20 Oct 2026 08:00:00 GMT</pubDate>
      <description>&lt;a href="x"&gt;Indonesia weighs nickel smelter freeze&lt;/a&gt;&amp;nbsp;&amp;nbsp;&lt;font&gt;Reuters&lt;/font&gt;</description>
      <source url="https://www.reuters.com">Reuters</source></item>
    <item><title>Coal output rises</title>
      <link>https://news.google.com/rss/articles/BBB</link><pubDate>Tue, 20 Oct 2026 09:00:00 GMT</pubDate></item>
    </channel></rss>"""
    SRC = {"id": "gn_test", "agency": "Google News", "agency_ko": "구글 뉴스 경유", "kind": "rss",
           "url": "https://news.google.com/rss/search?q=x", "item_publisher": True}

    def test_outlet_is_credited_and_the_headline_tail_is_dropped(self):
        a, b = parse_feed(self.FEED, self.SRC)
        self.assertEqual(a.title, "Indonesia weighs nickel smelter freeze")
        self.assertEqual(a.agency, "Reuters · Google News")
        self.assertEqual(a.agency_ko, "Reuters (구글 뉴스 경유)")
        self.assertEqual(a.summary, "")
        # An item that names no outlet keeps the feed's own credit.
        self.assertEqual(b.agency, "Google News")
        self.assertEqual(b.title, "Coal output rises")

    def test_the_headline_tail_matches_the_outlet_ignoring_case(self):
        feed = ("<rss><channel><item><title>EcoPro BM tops rights issue, funds Indonesia nickel chain - CHOSUNBIZ</title>"
                "<link>https://news.google.com/rss/articles/C</link><source url='https://biz.chosun.com'>Chosunbiz</source></item></channel></rss>")
        got = parse_feed(feed, self.SRC)[0]
        self.assertEqual(got.title, "EcoPro BM tops rights issue, funds Indonesia nickel chain")
        self.assertEqual(got.agency, "Chosunbiz · Google News")

    def test_without_the_option_nothing_changes(self):
        plain = dict(self.SRC)
        plain.pop("item_publisher")
        a, _ = parse_feed(self.FEED, plain)
        self.assertEqual(a.agency, "Google News")
        self.assertTrue(a.title.endswith("- Reuters"))

    def test_an_aggregator_has_no_home_link(self):
        from commodity_reports import build as build_mod
        self.assertIsNone(build_mod.source_home(self.SRC))
        self.assertEqual(build_mod.source_home({"id": "x", "url": "https://a.example/feed"}), "https://a.example/")

    def test_a_news_source_can_keep_a_shorter_window(self):
        from commodity_reports import build as build_mod
        now = datetime(2026, 10, 21, tzinfo=timezone.utc)
        previous = {"items": [
            {"source_id": "news", "url": "https://n.example/1", "title": {"original": "Last week"},
             "summary": "", "published_at": "2026-10-14T00:00:00+00:00"},
            {"source_id": "news", "url": "https://n.example/2", "title": {"original": "Last month"},
             "summary": "", "published_at": "2026-09-14T00:00:00+00:00"},
        ]}
        base = {"id": "news", "agency": "N", "kind": "rss", "url": "https://n.example/feed"}
        self.assertEqual(len(build_mod.previous_raws(previous, [base], now)["news"]), 2)   # archive: 84 days
        short = dict(base, retention_days=14)
        self.assertEqual([r.title for r in build_mod.previous_raws(previous, [short], now)["news"]], ["Last week"])
        self.assertEqual(build_mod.horizon_days(short), 14)
        self.assertEqual(build_mod.horizon_days(base), build_mod.ARCHIVE_DAYS)

    def test_a_carried_aggregator_item_keeps_its_outlet(self):
        from commodity_reports import build as build_mod
        now = datetime(2026, 10, 21, tzinfo=timezone.utc)
        src = {"id": "gn", "agency": "Google News", "agency_ko": "구글 뉴스 경유", "kind": "rss",
               "url": "https://news.google.com/rss/search?q=x", "item_publisher": True}
        previous = {"items": [
            {"source_id": "gn", "url": "https://news.google.com/rss/articles/A", "title": {"original": "Nickel quota cut"},
             "summary": "", "published_at": "2026-10-20T00:00:00+00:00",
             "agency": "Reuters · Google News", "agency_ko": "Reuters (구글 뉴스 경유)"},
        ]}
        got = build_mod.previous_raws(previous, [src], now)["gn"][0]
        self.assertEqual(got.agency, "Reuters · Google News")
        self.assertEqual(got.agency_ko, "Reuters (구글 뉴스 경유)")
        # A source that is not an aggregator keeps the source's own name.
        plain = dict(src, item_publisher=False)
        self.assertEqual(build_mod.previous_raws(previous, [plain], now)["gn"][0].agency, "Google News")

    def test_items_carry_the_source_facts_consumers_need(self):
        from commodity_reports import build as build_mod
        sources = [
            {"id": "gn", "agency": "Google News", "agency_ko": "구글 뉴스 경유", "item_publisher": True, "publisher_type": "news"},
            {"id": "mining", "agency": "MINING.COM", "agency_ko": "마이닝닷컴", "publisher_type": "news"},
            {"id": "eia", "agency": "EIA", "agency_ko": "미국 에너지정보청"},
        ]
        items = [{"source_id": "gn", "agency": "Reuters · Google News"}, {"source_id": "mining", "agency": "MINING.COM"},
                 {"source_id": "eia", "agency": "EIA"}, {"source_id": "unknown"}]
        build_mod.stamp_source_fields(items, sources)
        # An aggregator's items keep the outlet in agency, and the source's own name apart from it.
        self.assertEqual(items[0]["publisher_type"], "news")
        self.assertEqual(items[0]["source_agency"], "Google News")
        self.assertEqual(items[0]["source_agency_ko"], "구글 뉴스 경유")
        # The link now opens the outlet's own article: the credit is the outlet alone.
        self.assertEqual(items[0]["agency"], "Reuters")
        # A plain news source needs no second name; an agency source gets neither field.
        self.assertEqual(items[1]["publisher_type"], "news")
        self.assertNotIn("source_agency", items[1])
        self.assertNotIn("publisher_type", items[2])
        self.assertNotIn("source_agency", items[2])
        self.assertEqual(items[3], {"source_id": "unknown"})

    def test_per_source_item_cap(self):
        from unittest import mock
        from commodity_reports import feeds as feeds_mod
        many = "<rss><channel>" + "".join(
            f"<item><title>Nickel report number {i}</title><link>https://a.example/{i}</link></item>" for i in range(30)
        ) + "</channel></rss>"
        with mock.patch.object(feeds_mod, "fetch_text", return_value=many):
            capped = feeds_mod.fetch_source({"id": "cap", "kind": "rss", "url": "https://a.example/f", "max_items": 7},
                                            user_agent="t", timeout=1, max_items=40)
            plain = feeds_mod.fetch_source({"id": "cap", "kind": "rss", "url": "https://a.example/f"},
                                           user_agent="t", timeout=1, max_items=12)
        self.assertEqual(capped["count"], 7)   # the source's own cap wins
        self.assertEqual(plain["count"], 12)   # else the build-wide cap


class NewsFilterTests(unittest.TestCase):
    """Links, outlets and story identity for news headlines (newsfilter.py)."""

    @staticmethod
    def _gn_page(sig="SIG", ts="1700000000"):
        return f'<c-wiz><div data-n-a-sg="{sig}" data-n-a-ts="{ts}" data-n-a-id="X"></div></c-wiz>'

    @staticmethod
    def _gn_reply(target):
        inner = json.dumps(["garturlres", target, 1])
        return ")]}'\n\n" + json.dumps([["wrb.fr", "Fbv4je", inner, None, None, None, "generic"]])

    def test_a_google_news_link_resolves_to_the_article_address(self):
        from commodity_reports import newsfilter as nf
        seen = {}

        def post(url, body):
            seen["body"] = body
            return self._gn_reply("https://www.reuters.com/markets/nickel-quota-2026-10-20/")

        got = nf.resolve_google_news_url("https://news.google.com/rss/articles/CBMiNEW?oc=5",
                                         get=lambda u: self._gn_page(), post=post)
        self.assertEqual(got, "https://www.reuters.com/markets/nickel-quota-2026-10-20/")
        # The request names the article and carries the page's signature, not a guess.
        self.assertIn("CBMiNEW", seen["body"])
        self.assertIn("SIG", seen["body"])

    def test_an_old_style_link_carries_its_address(self):
        import base64
        from commodity_reports import newsfilter as nf
        token = base64.urlsafe_b64encode(b"\x08\x13\x22\x20https://www.mining.com/web/a-story/\xd2\x01\x00").decode().rstrip("=")
        got = nf.resolve_google_news_url(f"https://news.google.com/rss/articles/{token}",
                                         get=lambda u: self.fail("no request needed"), post=lambda u, b: self.fail("no request needed"))
        self.assertEqual(got, "https://www.mining.com/web/a-story/")

    def test_an_unresolvable_link_is_none_never_a_guess(self):
        from commodity_reports import newsfilter as nf
        url = "https://news.google.com/rss/articles/CBMiNEW"

        def boom(*_a):
            raise OSError("blocked")

        self.assertIsNone(nf.resolve_google_news_url(url, get=boom, post=boom))
        self.assertIsNone(nf.resolve_google_news_url(url, get=lambda u: "<html>no signature</html>", post=boom))
        self.assertIsNone(nf.resolve_google_news_url(url, get=lambda u: self._gn_page(), post=lambda u, b: "garbage"))
        # A reply whose answer is not an http(s) address is not an address.
        self.assertIsNone(nf.resolve_google_news_url(url, get=lambda u: self._gn_page(), post=lambda u, b: self._gn_reply("javascript:alert(1)")))
        self.assertIsNone(nf.resolve_google_news_url("https://www.reuters.com/a", get=boom, post=boom))

    def test_outlet_domains(self):
        from commodity_reports import newsfilter as nf
        self.assertEqual(nf.registrable_domain("https://sg.finance.yahoo.com/news/x"), "yahoo.com")
        self.assertEqual(nf.registrable_domain("https://www.theguardian.co.uk/a"), "theguardian.co.uk")
        self.assertEqual(nf.registrable_domain("https://www.kontan.co.id/a"), "kontan.co.id")
        self.assertEqual(nf.registrable_domain("investasi.kontan.co.id"), "kontan.co.id")
        self.assertTrue(nf.same_outlet("https://investasi.kontan.co.id/news/x", "https://www.kontan.co.id"))
        # A redirect that lands on another site is not the outlet's article.
        self.assertFalse(nf.same_outlet("https://spam.example/reuters-nickel", "https://www.reuters.com"))
        self.assertFalse(nf.same_outlet("https://www.reuters.com/a", None))
        self.assertFalse(nf.same_outlet("", "https://www.reuters.com"))

    def test_trusted_outlets_come_from_the_list_not_the_feed(self):
        from commodity_reports import newsfilter as nf
        from commodity_reports.build import load_trusted_outlets
        trusted = load_trusted_outlets()
        self.assertGreaterEqual(len(trusted), 50)
        self.assertTrue(nf.trusted_outlet("https://www.reuters.com", trusted))
        self.assertTrue(nf.trusted_outlet("https://www.thejakartapost.com", trusted))
        self.assertFalse(nf.trusted_outlet("https://prnewswire.com", trusted))      # press-release wires are not news
        self.assertFalse(nf.trusted_outlet("https://someblog.example", trusted))
        self.assertTrue(nf.trusted_outlet("https://www.aa.com.tr", trusted))
        self.assertFalse(nf.trusted_outlet("https://other.com.tr", trusted))  # one outlet, not a whole country suffix
        self.assertFalse(nf.trusted_outlet(None, trusted))

    def test_same_story_needs_most_of_the_words_not_just_the_commodity(self):
        from commodity_reports import newsfilter as nf
        t = nf.story_tokens
        a = t("Indonesia weighs nickel smelter freeze: what it means for Chinese investors")
        b = t("Indonesia's nickel smelter freeze weighs on Chinese investors")
        self.assertTrue(nf.same_story(a, b))
        # Same commodity, same country, different news -- two rows.
        self.assertFalse(nf.same_story(a, t("Indonesia nickel ore imports from the Philippines hit record")))
        self.assertFalse(nf.same_story(t("Copper rises"), t("Copper falls")))
        self.assertFalse(nf.same_story(set(), a))


class NewsHeadlineBuildTests(unittest.TestCase):
    """End to end: a Google News feed in, only real, relevant, distinct headlines out."""

    NOW = datetime(2026, 10, 21, tzinfo=timezone.utc)
    SOURCE_ID = "gn_idn_nickel_coal_en"
    GN = "https://news.google.com/rss/articles/"

    @classmethod
    def _item(cls, token, title, outlet, site, day="Tue, 20 Oct 2026 08:00:00 GMT"):
        return (f"<item><title>{title} - {outlet}</title><link>{cls.GN}{token}</link><pubDate>{day}</pubDate>"
                f"<description>&lt;b&gt;{title}&lt;/b&gt; sneaky summary text about copper</description>"
                f"<source url=\"{site}\">{outlet}</source></item>")

    def _feed(self):
        items = [
            self._item("TOK_REUTERS", "Indonesia weighs nickel smelter freeze, what it means for Chinese investors",
                       "Reuters", "https://www.reuters.com"),
            # The same story from another trusted outlet: one row, not two.
            self._item("TOK_BLOOMBERG", "Indonesia's nickel smelter freeze weighs on Chinese investors",
                       "Bloomberg.com", "https://www.bloomberg.com"),
            # Different story, same commodity and country: stays.
            self._item("TOK_PRICES", "Nickel prices climb as LME stocks fall to a two year low", "Reuters", "https://www.reuters.com"),
            # An outlet that is not on the list: never even asked for.
            self._item("TOK_BLOG", "Nickel miners in Indonesia tripled their profits, insiders say", "NickelInsider", "https://nickelinsider.example"),
            # Google hands back a different site than the outlet it names.
            self._item("TOK_FAKE", "Nickel quota rumour moves Indonesia market", "Reuters", "https://www.reuters.com"),
            # Google cannot say where it points.
            self._item("TOK_LOST", "Indonesia nickel royalty change draws pushback from smelters", "Reuters", "https://www.reuters.com"),
            # Nothing we track.
            self._item("TOK_FOOTBALL", "Jakarta football derby ends in a draw", "Reuters", "https://www.reuters.com"),
            # A trade-press events page: marketing, not news.
            self._item("TOK_TICKETS", "Indonesia Nickel Conference 2027 Tickets &amp; Pricing", "Reuters", "https://www.reuters.com"),
        ]
        return "<?xml version='1.0'?><rss><channel><title>x</title>" + "".join(items) + "</channel></rss>"

    def _resolver(self, calls):
        answers = {
            "TOK_REUTERS": "https://www.reuters.com/markets/commodities/nickel-freeze-2026-10-20/",
            "TOK_BLOOMBERG": "https://www.bloomberg.com/news/articles/2026-10-20/nickel-freeze",
            "TOK_PRICES": "https://www.reuters.com/markets/commodities/nickel-prices-2026-10-20/",
            "TOK_FAKE": "https://clickbait.example/win-a-prize",
            "TOK_BLOG": "https://nickelinsider.example/profits",
        }

        def resolve(url):
            token = url.rsplit("/", 1)[-1]
            calls.append(token)
            return answers.get(token)

        return resolve

    def _build(self, tmp, calls, previous=None):
        import shutil
        fx = Path(tmp) / "fx"
        if not fx.exists():
            shutil.copytree(FIXTURES, fx)
            (fx / f"{self.SOURCE_ID}.xml").write_text(self._feed(), encoding="utf-8")
        kw = {}
        if previous is not None:
            prev = Path(tmp) / "previous.json"
            prev.write_text(json.dumps(previous), encoding="utf-8")
            kw["previous_path"] = prev
        return build_commodity_reports(fetch_live=False, fixture_dir=fx, now=self.NOW,
                                       news_resolver=self._resolver(calls), **kw)

    def _rows(self, doc):
        return [it for it in doc["items"] if it["source_id"] == self.SOURCE_ID]

    def test_every_dropped_headline_says_why(self):
        import shutil
        import tempfile
        log = []
        with tempfile.TemporaryDirectory() as tmp:
            fx = Path(tmp) / "fx"
            shutil.copytree(FIXTURES, fx)
            (fx / f"{self.SOURCE_ID}.xml").write_text(self._feed(), encoding="utf-8")
            doc = build_commodity_reports(fetch_live=False, fixture_dir=fx, now=self.NOW, news_resolver=self._resolver([]), drop_log=log)
        why = {r["title"].split(" - ")[0]: r["reason"] for r in log if r["source_id"] == self.SOURCE_ID}
        self.assertEqual(why["Jakarta football derby ends in a draw"], "no_commodity")
        self.assertIn("untrusted_outlet", why.values())
        self.assertIn("outlet_mismatch", why.values())
        row = next(s for s in doc["feed_status"] if s["source_id"] == self.SOURCE_ID)
        self.assertEqual(row["published"], len(self._rows(doc)))
        self.assertEqual(sum(row["dropped"].values()), len(why))

    def test_drop_log_rolls_over_two_weeks(self):
        import tempfile
        import build_reports
        row = {"id": "a", "date": "2026-12-01", "source_id": "x", "outlet": "y", "reason": "no_commodity", "title": "t"}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "logs" / "d.json"
            build_reports.write_drop_log([row], path, "2026-12-10")
            build_reports.write_drop_log([{**row, "id": "b", "date": "2026-12-20"}], path, "2026-12-24")
            self.assertEqual([r["id"] for r in json.loads(path.read_text(encoding="utf-8"))["rows"]], ["b"])

    def test_mine_wide_headline_reaches_every_mined_commodity_but_no_window(self):
        import tempfile
        feed = ("<?xml version='1.0'?><rss><channel><title>x</title>"
                + self._item("TOK_MINES", "Indonesia tightens mine safety checks after China coal mine disaster", "Reuters", "https://www.reuters.com")
                + "</channel></rss>")
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / f"{self.SOURCE_ID}.xml").write_text(feed, encoding="utf-8")
            doc = build_commodity_reports(fetch_live=False, fixture_dir=Path(tmp), now=self.NOW,
                                          news_resolver=lambda url: "https://www.reuters.com/world/mines-2026/")
        row, = self._rows(doc)
        self.assertTrue(row["mine_wide"])
        self.assertEqual(row["countries"], ["IDN"])
        self.assertTrue({"thermal_coal", "nickel", "tin"} <= set(row["commodities"]))
        self.assertFalse(any(row["id"] in ids for by in doc["index"].values() for ids in by.values()))

    def test_only_real_relevant_distinct_headlines_survive(self):
        import tempfile
        calls = []
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._build(tmp, calls)
        rows = self._rows(doc)
        urls = sorted(r["url"] for r in rows)
        # Two stories: the freeze (Reuters and Bloomberg folded) and the price move.
        self.assertEqual(len(rows), 2, urls)
        for r in rows:
            self.assertFalse(r["url"].startswith("https://news.google.com"), r["url"])
            self.assertEqual(r["publisher_type"], "news")
            self.assertIsNone(r["summary"])                  # a headline and a link, nothing else
            self.assertNotIn("reasons", r)
            self.assertIn("nickel", r["commodities"])
            self.assertNotIn("Google News", r["agency"])     # credited to the outlet alone
        freeze = next(r for r in rows if "freeze" in r["url"])
        self.assertEqual(freeze.get("also"), 1)              # "+1 outlet" on the survivor
        news = doc["news"]
        self.assertEqual(news["folded_same_story"], 1)
        self.assertEqual(news["dropped_untrusted_outlet"], 1)
        self.assertIn("nickelinsider.example", news["untrusted_outlets"])
        self.assertEqual(news["outlet_mismatch"], 1)
        self.assertEqual(news["unresolved"], 1)
        # The football item was never worth a request; the untrusted outlet neither.
        self.assertNotIn("TOK_FOOTBALL", calls)
        self.assertNotIn("TOK_TICKETS", calls)       # an events page is dropped before anything is spent on it
        self.assertNotIn("TOK_BLOG", calls)

    def test_a_link_is_asked_for_once_then_remembered(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            first_calls = []
            first = self._build(tmp, first_calls)
            self.assertIn("TOK_REUTERS", first_calls)
            second_calls = []
            second = self._build(tmp, second_calls, previous=first)
        # What was resolved is not asked again; neither is what was judged (folded into another
        # outlet's story, or pointing at the wrong site). Only a link Google could not answer is retried.
        self.assertEqual(second_calls, ["TOK_LOST"])
        self.assertEqual(sorted(r["url"] for r in self._rows(second)), sorted(r["url"] for r in self._rows(first)))
        self.assertGreaterEqual(second["news"]["resolved_cached"], 2)
        self.assertEqual(second["news"]["skipped_known"], 2)

    def test_without_a_resolver_an_aggregator_link_is_dropped_not_shown_as_is(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            doc = self._build(tmp, [])
            fx = Path(tmp) / "fx"
            doc = build_commodity_reports(fetch_live=False, fixture_dir=fx, now=self.NOW, news_resolver=None)
        # With no live fetch there is no resolver; nothing from Google News may reach the page.
        self.assertEqual(self._rows(doc), [])
        self.assertGreater(doc["news"]["unresolved"], 0)

    def test_the_folded_story_count_rides_along_with_a_carried_row(self):
        from commodity_reports import build as build_mod
        from commodity_reports.score import ScoredReport
        import dataclasses
        src = {"id": "mining", "agency": "MINING.COM", "agency_ko": "마이닝닷컴", "kind": "rss",
               "url": "https://m.example/feed", "publisher_type": "news"}
        previous = {"items": [{"source_id": "mining", "url": "https://www.mining.com/a", "title": {"original": "Nickel freeze"},
                               "summary": None, "published_at": "2026-10-20T00:00:00+00:00",
                               "agency": "MINING.COM", "also": 2, "src_ref": "abc123"}]}
        got = build_mod.previous_raws(previous, [src], self.NOW)["mining"][0]
        self.assertEqual((got.also, got.src_ref), (2, "abc123"))
        self.assertEqual(got.commodity_from, "title")   # a carried headline is read like a fresh one

        # Seen twice (the carried copy and a fresh one): the larger count survives.
        fields = {f.name for f in dataclasses.fields(ScoredReport)}

        def rep(also):
            base = dict.fromkeys(fields)
            base.update(id="x", source_id="mining", url="https://www.mining.com/a", title="Nickel freeze",
                        importance=1.0, also=also)
            return ScoredReport(**base)

        self.assertEqual([r.also for r in build_mod._dedupe([rep(0), rep(2)])], [2])

    def test_an_official_report_is_never_folded_into_a_headline(self):
        from commodity_reports.build import merge_stories
        from commodity_reports.score import ScoredReport
        import dataclasses
        fields = {f.name for f in dataclasses.fields(ScoredReport)}

        def rep(rid, src, title):
            base = dict.fromkeys(fields)
            base.update(id=rid, source_id=src, title=title, title_en=None, commodities=["nickel"],
                        published_at="2026-10-20T00:00:00+00:00", also=0)
            return ScoredReport(**base)

        official = rep("1", "id_esdm", "Indonesia nickel smelter freeze weighs on Chinese investors")
        news = rep("2", "gn", "Indonesia nickel smelter freeze weighs on Chinese investors")
        rows = [official, news]
        self.assertEqual(merge_stories(rows, {"gn"}), [])
        self.assertEqual([r.id for r in rows], ["1", "2"])


if __name__ == "__main__":
    unittest.main()


class StandingPagesTests(unittest.TestCase):
    """kind standing_pages: a fixed page's current issue becomes one report,
    filed on the windows its page config names (added 2026-12-09)."""

    NOW = datetime(2026, 12, 9, tzinfo=timezone.utc)

    def source(self, sid):
        return next(s for s in cfg("sources.json")["sources"] if s["id"] == sid)

    def run_pages(self, sid, pages, extract_pdf=None):
        from commodity_reports import feeds

        def fetch(url):
            return pages[url]

        return feeds.fetch_standing_pages(self.source(sid), fetch=fetch, now=self.NOW,
                                          extract_pdf=extract_pdf)

    def test_ers_outlook_dated_by_updated_stamp(self):
        src = self.source("us_ers_market_outlook")
        pages = {p["url"]: (b"<html><h1>Rice - Market Outlook</h1> Updated: 11/16/2026 Contact: X</html>", {})
                 for p in src["pages"]}
        res = self.run_pages("us_ers_market_outlook", pages)
        self.assertTrue(res["ok"])
        rice = next(it for it in res["items"] if it.fixed_commodities == ["rice"])
        self.assertEqual(rice.published_at[:10], "2026-11-16")
        self.assertTrue(rice.url.endswith("/rice/market-outlook#issue-2026-11-16"))
        self.assertIn("November 2026", rice.title)

    def test_wasde_takes_newest_link_and_month_from_its_name(self):
        url = self.source("us_usda_wasde")["pages"][0]["url"]
        html = (b'<a href="/sites/default/release-files/796142/wasde1126.pdf">pdf</a>'
                b'<a href="/sites/default/release-files/796099/wasde1026.pdf">pdf</a>')
        res = self.run_pages("us_usda_wasde", {url: (html, {})})
        (it,) = res["items"]
        self.assertEqual(it.url, "https://usda.library.cornell.edu/sites/default/release-files/796142/wasde1126.pdf")
        self.assertEqual(it.published_at[:7], "2026-11")
        self.assertEqual(it.date_precision, "month")

    def test_rice_price_update_uses_latest_passed_release_date(self):
        url = self.source("int_fao_rice_price_update")["pages"][0]["url"]
        html = (b"<p>Monthly release dates for 2026: 2 January, 6 February, 6 November, 4 December, "
                b"8 January 2027.</p>")
        (it,) = self.run_pages("int_fao_rice_price_update", {url: (html, {})})["items"]
        self.assertEqual(it.published_at[:10], "2026-12-04")

    def test_circular_pdf_dated_by_last_modified(self):
        src = self.source("us_fas_wmt_circulars")
        pages = {p["url"]: (b"%PDF-1.4 ...", {"last-modified": "Tue, 10 Nov 2026 16:38:45 GMT"})
                 for p in src["pages"]}
        pages[src["pages"][-1]["url"]] = (b"%PDF-1.4", {"last-modified": "Fri, 30 Jan 2025 19:42:41 GMT"})
        res = self.run_pages("us_fas_wmt_circulars", pages, extract_pdf=lambda b, max_pages=1:
                             "Grain: World Markets and Trade November 2026 U.S. Corn Exports Reach Another Record")
        grain = next(it for it in res["items"] if it.title.startswith("Grain"))
        self.assertEqual(grain.summary, "U.S. Corn Exports Reach Another Record")
        self.assertEqual(grain.published_at[:10], "2026-11-10")
        # A page nobody has refreshed in over 400 days is not this season's report.
        self.assertFalse(any(it.title.startswith("Citrus") for it in res["items"]))
        self.assertIn("no dated issue", res["note"])

    def test_country_brief_files_on_country_windows(self):
        from commodity_reports import build as build_mod

        src = self.source("int_fao_giews_country_briefs")
        page = (b"<p>Reference Date: 26-February-2026</p><h2>FOOD SECURITY SNAPSHOT</h2>"
                b"<p>Sowings of 2026 rice crops underway; prices of rice declined.</p>")
        live = self.run_pages("int_fao_giews_country_briefs", {p["url"]: (page, {}) for p in src["pages"]})
        self.assertEqual(len(live["items"]), len(src["pages"]))

        def fake_fetch(s, **kw):
            ok = s["id"] == src["id"]
            items = live["items"] if ok else []
            return {"source_id": s["id"], "ok": ok, "items": items, "count": len(items),
                    "error": None if ok else "skipped"}

        orig = build_mod.fetch_source
        build_mod.fetch_source = fake_fetch
        try:
            doc = build_commodity_reports(fetch_live=True, now=self.NOW)
        finally:
            build_mod.fetch_source = orig
        by_id = {it["id"]: it for it in doc["items"]}
        vnm = [by_id[i] for i in doc["index"]["rice"]["VNM"]]
        self.assertEqual(len(vnm), 1)
        self.assertEqual(vnm[0]["countries"], ["VNM"])
        self.assertIn("coffee", vnm[0]["commodities"])
        self.assertTrue(vnm[0]["url"].endswith("/country/VNM/pdf/VNM.pdf#issue-2026-02-26"))
        self.assertIn("Sowings of 2026 rice", vnm[0]["summary"])
        # Carried into the next build (the site blocked that run), it keeps its windows.
        carried = build_mod.previous_raws(doc, cfg("sources.json")["sources"], self.NOW)[src["id"]]
        vn = next(r for r in carried if "VNM" in r.url)
        self.assertEqual((vn.fixed_country, sorted(vn.fixed_commodities)), ("VNM", ["coffee", "rice"]))

    def test_new_trade_windows_have_commodity_keys(self):
        known = set(cfg("commodities.json")["commodities"])
        for key in ("soybean_meal", "canola", "orange", "orange_juice", "urea", "potash", "biomass"):
            self.assertIn(key, known)
        for src in cfg("sources.json")["sources"]:
            for page in src.get("pages") or []:
                for key in page["commodities"]:
                    self.assertIn(key, known, f"{src['id']} page names unknown commodity {key}")
        tagger = CommodityTagger.from_config(cfg("commodities.json"))
        self.assertIn("soybean_meal", tagger.tag("Argentine soybean meal exports climb"))
        self.assertIn("potash", tagger.tag("Belarus potash shipments rise"))


class SteelWindowTests(unittest.TestCase):
    """Steel trading desk (2026-12-10): product windows and the 철강 종합 hub."""

    def setUp(self):
        self.tagger = CommodityTagger.from_config(cfg("commodities.json"))

    def test_products_land_in_their_own_window(self):
        cases = {
            "Asian hot-rolled coil prices slip on weak demand": "steel_hrc",
            "China cold-rolled exports climb in November": "steel_crc",
            "Vietnam galvanized steel imports from China jump": "steel_coated",
            "Korean shipyards' heavy plate demand lifts prices": "steel_plate",
            "Turkey rebar export prices fall": "steel_long",
            "US OCTG imports rise as rig count holds": "steel_pipe",
            "Indonesia stainless steel exports hit record": "steel_stainless",
            "Brazil slab and billet exports to the US": "steel_semi",
            "Turkish ferrous scrap import prices firm": "steel_scrap",
            "포스코, 후판 가격 인상": "steel_plate",
            "중국산 열연 반덤핑 관세 부과": "steel_hrc",
        }
        for title, key in cases.items():
            self.assertIn(key, self.tagger.tag(title), title)

    def test_hub_needs_a_market_term_for_bare_steel(self):
        self.assertIn("steel", self.tagger.tag("World crude steel production fell 2% in October"))
        self.assertIn("steel", self.tagger.tag("EU steel imports quota cut under new safeguard"))
        self.assertNotIn("steel", self.tagger.tag("Nerves of steel: a profile of the new governor"))

    def test_ambiguous_words_stay_out(self):
        self.assertNotIn("steel_hrc", self.tagger.tag("UN HRC session opens in Geneva"))
        self.assertNotIn("steel_semi", self.tagger.tag("Aluminium billet premiums rise in Europe"))
        self.assertNotIn("steel_semi", self.tagger.tag("Chip semis rally on AI demand"))

    def test_existing_windows_keep_their_reports(self):
        # Steel keys sit after every existing key, so the three-window cap
        # never drops an existing window for a steel one.
        hits = self.tagger.cap(self.tagger.tag(
            "Iron ore and coking coal prices fall as China steel output slows"), 3)
        self.assertIn("iron_ore", hits)
        self.assertIn("met_coal", hits)
        self.assertNotIn("oil", self.tagger.tag("August 2026 crude steel production"))

    def test_steel_sources_scope_to_steel_windows(self):
        steel = {k for k in cfg("commodities.json")["commodities"] if k == "steel" or k.startswith("steel_")}
        self.assertEqual(len(steel), 10)
        ids = {s["id"]: s for s in cfg("sources.json")["sources"]}
        for sid in ("gn_steel_market", "gn_steel_products", "gn_steel_remedy", "gn_steel_korea"):
            self.assertEqual(set(ids[sid]["commodity_scope"]), steel, sid)
            self.assertEqual(ids[sid]["publisher_type"], "news", sid)


class SteelOfficialSourceTests(unittest.TestCase):
    """2026-12-10 (2/3): probe-checked steel associations and EU DG TRADE."""

    def test_sources_are_steel_scoped(self):
        steel = {k for k in cfg("commodities.json")["commodities"] if k == "steel" or k.startswith("steel_")}
        ids = {s["id"]: s for s in cfg("sources.json")["sources"]}
        for sid in ("us_aisi", "gb_tra", "eu_dg_trade_news", "eu_eurofer_press", "eu_eurofer_outlook"):
            self.assertTrue(ids[sid]["enabled"], sid)
            self.assertTrue(set(ids[sid]["commodity_scope"]) <= steel, sid)

    def test_eurofer_slug_titles(self):
        from commodity_reports.feeds import parse_html_list
        src = next(s for s in cfg("sources.json")["sources"] if s["id"] == "eu_eurofer_press")
        body = ('<a href="https://www.eurofer.eu/press-releases/european-steel-industry-cbam-agreement-closes-some-loopholes">Learn More</a>'
                '<a href="https://www.eurofer.eu/about-us">About</a>')
        rows = parse_html_list(body, src)
        self.assertEqual(len(rows), 1)
        self.assertIn("cbam", rows[0].title.lower())
        self.assertNotEqual(rows[0].title, "Learn More")

    def test_eu_cold_rolled_notice_lands_on_crc(self):
        tagger = CommodityTagger.from_config(cfg("commodities.json"))
        self.assertIn("steel_crc", tagger.tag("Commission imposes anti-dumping duties on certain cold-rolled flat steel products"))


class CisaPostListTests(unittest.TestCase):
    """CISA: POST list endpoint, JSON-wrapped HTML, title attribute, query-keyed links."""

    BODY = ("<li><a href='content.html?articleId=a23706cb7e39dd95835b2331ae8f0b6a5a016df3f24a9724e2ccd47973353e15&columnId=58af05dfb6b4300151760176d2aad0a04c275aaadbb1315039263f021f920dcd' "
            "target='_blank' title='2026年11月中旬重点统计钢铁企业粗钢日产'>2026年11月中旬重点统计钢...</a><span>2026-12-11</span></li>"
            "<li><a href='content.html?articleId=eae25ebe804645b4f8437a8bbd394985f416f135145fc9d44ffd9826ba2d5e7a&columnId=58af05dfb6b4300151760176d2aad0a04c275aaadbb1315039263f021f920dcd' "
            "target='_blank' title='2026年钢铁工业能源统计工作会暨碳排放统计工作会在厦门召开'>2026年钢铁工业能源统计工作会暨碳排放统计工作会在厦门召开</a><span>2026-12-09</span></li>")

    def test_parse(self):
        from commodity_reports.feeds import parse_html_list
        src = next(s for s in cfg("sources.json")["sources"] if s["id"] == "cn_cisa_news")
        self.assertTrue(src["post"].startswith("params=%257B"))
        rows = parse_html_list(self.BODY, src)
        self.assertEqual(len(rows), 2, "articles differ only by query string")
        self.assertEqual(rows[0].title, "2026年11月中旬重点统计钢铁企业粗钢日产")
        self.assertTrue(rows[0].url.startswith("https://www.chinaisa.org.cn/gxportal/xfgl/portal/content.html?articleId=a2370"))
        self.assertTrue(rows[0].published_at.startswith("2026-12-11"))

    def test_json_field_unwrap(self):
        from unittest import mock
        from commodity_reports import feeds
        src = next(s for s in cfg("sources.json")["sources"] if s["id"] == "cn_cisa_stats")
        payload = json.dumps({"articleListHtml": self.BODY})
        with mock.patch.object(feeds, "fetch_post_text", return_value=payload) as post:
            res = feeds.fetch_source(src, user_agent="t", timeout=5, max_items=10)
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["count"], 2)
        self.assertEqual(post.call_args.args[1], src["post"])

    def test_crude_steel_headline_tags_steel(self):
        tagger = CommodityTagger.from_config(cfg("commodities.json"))
        self.assertIn("steel", tagger.tag("2026年11月中旬重点统计钢铁企业粗钢日产"))
