import json
import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import freight  # noqa: E402
import open_rates  # noqa: E402
import rights  # noqa: E402

SOURCES = {s["id"]: s for s in json.loads(freight.SOURCES.read_text(encoding="utf-8"))["sources"]}


def item(title, url="https://splash247.com/a", source="gn_freight_coal", commodities=("thermal_coal",), countries=(), **kw):
    return {"id": title[:20], "title": {"original": title, "ko": None}, "url": url, "agency": "Outlet", "source_id": source,
            "published_at": "2026-12-29T00:00:00+00:00", "publisher_type": "news", "commodities": list(commodities), "countries": list(countries), **kw}


def built(*items, board=True):
    return freight.build({"items": list(items), "boards": {"freight": [i["id"] for i in items] if board else []}}, SOURCES, {}, date(2026, 12, 30), None)


class Reading(unittest.TestCase):
    def test_kind_and_direction_in_four_languages(self):
        for title, kind, direction in [
            ("Baltic index falls to two-week low on weaker rates across vessels", "sea", "down"),
            ("Panamax freight rates jump on Indonesian coal demand", "sea", "up"),
            ("Barito river bottleneck hits Indonesian coal flows", "barge", "disrupted"),
            ("Tarif tongkang batubara naik", "barge", "up"),
            ("Transnet raises coal rail tariffs", "rail", "unclear"),
            ("Ставки на полувагоны выросли на 16%", "rail", "up"),
            ("Минэнерго предложило не повышать тарифы на железнодорожные грузоперевозки", "rail", "unclear"),
            ("Стоимость перевалки угля снизилась", "port", "down"),
            ("발틱운임지수 급등", "sea", "up"),
            ("Harga batu bara naik versi Argus", "price", "up"),
            ("Tanker and bulk carrier rates ease as year-end approaches", "sea", "down"),
            ("Стоимость перевозки угля из портов Дальнего Востока обновила рекорд", "sea", "up"),
            ("USG Supramax freight holding up strong", "sea", "unclear"),
            ("What could lower grain freight costs for Ukraine?", "sea", "unclear"),
        ]:
            note = freight.read(title)
            self.assertIsNotNone(note, title)
            self.assertEqual((note["kind"], note["direction"]), (kind, direction), title)

    def test_boxes_shares_and_parcels_are_not_ours(self):
        for title in ("Container freight rates surge", "벌크선 운임 관련주 급등", "Air cargo rates climb", "Coal output rises", '"Аэрофлот" сдаст под фрахт туроператорам 14,1 млн кресел', "Intake TSM Tertabrak Tongkang Batu Bara"):
            self.assertIsNone(freight.read(title), title)

    def test_quoted_publisher_in_headline_or_only_in_the_search(self):
        rows = built(item("Harga batu bara naik versi Argus", source="gn_cited_coal_id"), item("Coal prices rise again", source="gn_cited_coal_en", url="https://splash247.com/b"))["articles"]
        by = {r["title"]: r for r in rows}
        self.assertEqual(by["Harga batu bara naik versi Argus"]["cites"], ["Argus"])
        self.assertNotIn("Argus", by["Harga batu bara naik versi Argus"]["cites_by_search"])
        self.assertEqual(by["Coal prices rise again"]["cites"], [])
        self.assertIn("McCloskey", by["Coal prices rise again"]["cites_by_search"])

    def test_vessel_news_is_wide_and_a_tanker_is_not_dry_bulk(self):
        rows = built(item("Capesize rates slump", commodities=()), item("Tanker freight rates slump", commodities=(), url="https://splash247.com/t"))["articles"]
        self.assertEqual([r["title"] for r in rows], ["Capesize rates slump"])
        self.assertTrue(rows[0]["wide"])
        self.assertIn("iron_ore", rows[0]["commodities"])

    def test_coal_named_in_the_headline_is_coal(self):
        row = built(item("Российский уголь в порту Восточный подорожал на 1,6%", source="gn_cited_coal_ru", commodities=()))["articles"][0]
        self.assertEqual((row["kind"], row["direction"], row["commodities"], row["wide"]), ("price", "up", ["thermal_coal"], False))

    def test_other_feeds_add_freight_but_not_price_stories(self):
        rows = built(item("Coal prices rise, McCloskey says"), item("Coal barge rates rise", url="https://splash247.com/c"), board=False)["articles"]
        self.assertEqual([r["kind"] for r in rows], ["barge"])


class Rights(unittest.TestCase):
    def test_price_publishers_and_reposters_are_refused(self):
        for url in ("https://www.argusmedia.com/en/news/1", "https://www.spglobal.com/energy/x", "https://www.hellenicshippingnews.com/a", "https://news.google.com/rss/articles/x"):
            self.assertEqual(built(item("Coal freight rates rise", url=url))["articles"], [], url)
        self.assertIsNone(rights.refusal("https://notargusmedia.com/a"))

    def test_nothing_but_the_headline_leaves_the_engine(self):
        doc = built(item("Coal freight rates rise to $11.90/t", summary="long teaser", image="x"))
        self.assertLessEqual(set(doc["articles"][0]), set(rights.RULES["headline_fields"]))
        self.assertNotIn("long teaser", json.dumps(doc))

    def test_a_breach_stops_the_build(self):
        good = built(item("Coal freight rates rise"))
        for change in ({"summary": "text"}, {"title": "x" * 300}, {"outlet": ""}, {"kind": 11.9}, {"url": "https://argusmedia.com/a"}):
            with self.assertRaises(ValueError, msg=str(change)):
                rights.check({**good, "articles": [{**good["articles"][0], **change}]})
        with self.assertRaises(ValueError):
            rights.check({**good, "open_rates": [{"id": "argus_panamax"}]})

    def test_old_articles_leave(self):
        self.assertEqual(built(item("Coal freight rates rise", published_at="2026-12-01T00:00:00+00:00"))["articles"], [])


class OpenRates(unittest.TestCase):
    @staticmethod
    def fetch(url):
        if "bls.gov" in url:
            return {"status": "REQUEST_SUCCEEDED", "Results": {"series": [{"data": [{"year": "2026", "period": "M11", "value": "101.2"}, {"year": "2026", "period": "M10", "value": "100.0"}, {"year": "2026", "period": "M13", "value": "9"}]}]}}
        raise OSError("down")

    def test_a_failed_publisher_keeps_its_last_good_copy(self):
        old = [{"id": "usda_barge", "points": [["2026-12-01", 20.0], ["2026-12-08", 21.0]], "status": "ok"}]
        got = {s["id"]: s for s in open_rates.collect(old, "2026-12-30", self.fetch)}
        self.assertEqual(got["usda_barge"]["status"], "failed")
        self.assertEqual(got["bls_coal_rail"]["points"], [["2026-10", 100.0], ["2026-11", 101.2]])

    def test_an_unstated_unit_is_refused(self):
        with self.assertRaises(ValueError):
            open_rates._barge_unit("rate")
        with self.assertRaises(ValueError):
            open_rates._barge_unit("percent of tariff, or dollars per ton")
        self.assertEqual(open_rates._barge_unit("Rate, percent of tariff"), "기준요율 대비 %")
        self.assertEqual(open_rates._barge_unit("barge freight rate, quoted as a percent-of-tariff. To calculate the barge rate in dollars per ton, multiply"), "기준요율 대비 %")

    def test_barge_series_is_read_by_the_published_wording(self):
        def fetch(url):
            if "/api/views/" in url:
                return {"name": "Downbound Grain Barge Rates", "description": "Rates in dollars per ton", "columns": [{"fieldName": "date"}, {"fieldName": "location"}, {"fieldName": "rate"}]}
            return [{"date": "2026-12-22T00:00:00.000", "location": "St. Louis", "rate": "21.5"}, {"date": "2026-12-22T00:00:00.000", "location": "Twin Cities", "rate": "40"}, {"date": "2026-12-15T00:00:00.000", "location": "St. Louis", "rate": "20"}]
        got = open_rates.barge(fetch)
        self.assertEqual((got["unit_ko"], got["points"]), ("달러/톤", [("2026-12-15", 20.0), ("2026-12-22", 21.5)]))


class Sources(unittest.TestCase):
    def test_freight_sources_stay_off_the_commodity_windows(self):
        mine = [s for s in SOURCES.values() if s.get("board") == "freight"]
        self.assertGreaterEqual(len(mine), 9)
        for s in mine:
            self.assertTrue(s["board_only"] and s["item_publisher"] and s["publisher_type"] == "news", s["id"])
            self.assertTrue(s["title_re"], "every kept headline costs a request to Google")
            self.assertLessEqual(s["retention_days"], rights.RULES["retention_days"])


if __name__ == "__main__":
    unittest.main()
