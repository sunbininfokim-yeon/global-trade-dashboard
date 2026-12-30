import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

import refresh_usa_politics_news as news
from gdelt_headlines import SEARCH, Headlines, canonical, compile_query, parse
from politics_media import press_config

NOW = datetime(2026, 12, 30, tzinfo=timezone.utc)
CONFIG = Path(__file__).resolve().parents[1] / "config"


def row(title, domain="cnn.com", days=1, lang="en", text=""):
    return {"title": title, "text": f"{title} {text}", "domain": domain, "lang": lang,
            "url": f"https://{domain}/{abs(hash(title))}", "published": NOW - timedelta(days=days)}


class GdeltHeadlinesTest(unittest.TestCase):
    def found(self, query, *rows, lang=None):
        return [item["title"] for item in Headlines(rows, NOW).search(query, lang)]

    def test_query_syntax(self):
        rows = [row("Senate votes on budget"), row("Fed holds rates", "foxnews.com"), row("Old Senate story", days=20)]
        self.assertEqual(self.found("(Senate OR Fed) when:14d", *rows), ["Senate votes on budget", "Fed holds rates"])
        self.assertEqual(self.found("(Senate OR Fed) (site:foxnews.com OR site:wsj.com)", *rows), ["Fed holds rates"])
        self.assertEqual(self.found('"votes on" budget', *rows), ["Senate votes on budget"])
        self.assertEqual(self.found('"holds on"', *rows), [])

    def test_words_accents_and_summary(self):
        self.assertEqual(self.found("Fed", row("Federal workers fed up")), ["Federal workers fed up"])
        self.assertEqual(self.found("Fed", row("Federal workers return")), [])
        self.assertEqual(self.found('"conseil de defense"', row("Un conseil de défense réuni")), ["Un conseil de défense réuni"])
        self.assertEqual(self.found("緊急閣議 OR 国家安全保障会議", row("政府が国家安全保障会議を開催")), ["政府が国家安全保障会議を開催"])
        self.assertEqual(self.found("Witkoff", row("Peace talks", text="Steve Witkoff said")), ["Peace talks"])
        self.assertEqual(self.found("intitle:Witkoff", row("Peace talks", text="Steve Witkoff said")), [])
        self.assertEqual(self.found("Trump", row("Trump habla", lang="es"), lang="en"), [])

    def test_broken_queries_stop_instead_of_matching_everything(self):
        for query in ("(Senate", "Senate)", "()", "OR Fed", ""):
            with self.assertRaises(ValueError):
                compile_query(query)

    def test_every_configured_search_compiles(self):
        config = json.loads((CONFIG / "usa_politics_news_sources.json").read_text(encoding="utf-8"))
        meetings = json.loads((CONFIG / "usa_foreign_government_meetings.json").read_text(encoding="utf-8"))
        for source in [*press_config(config, "USA", "media_publishers")["sources"], *meetings["searches"]]:
            if "query" in source:
                compile_query(source["query"])

    def test_rss_has_links_but_no_summary_and_other_urls_pass_through(self):
        reader = Headlines([row("Senate votes", text="secret summary")], NOW).reader(lambda url: b"direct " + url.encode())
        data = reader(SEARCH + urlencode({"q": "Senate", "lang": "en"}))
        self.assertNotIn(b"secret", data)
        self.assertEqual(ET.fromstring(data).find("channel/item/source").get("url"), "https://cnn.com")
        self.assertEqual(reader("https://a.example/feed"), b"direct https://a.example/feed")

    def test_gdelt_outage_keeps_official_feeds_running(self):
        with patch.object(news.Headlines, "load", side_effect=RuntimeError("down")), patch.object(news, "fetch", return_value=b"official"):
            reader, through = news.search_reader({"media_publishers": {}}, {"search_through": "2026-12-29T00:00:00+00:00"}, NOW)
            self.assertEqual(reader("https://www.whitehouse.gov/feed"), b"official")
            with self.assertRaises(OSError):
                reader(SEARCH + "q=Senate")
        self.assertEqual(through, "2026-12-29T00:00:00+00:00")

    def test_only_registered_publishers_are_parsed(self):
        self.assertEqual(canonical("edition.cnn.com", {"cnn.com"}), "cnn.com")
        self.assertIsNone(canonical("notcnn.com", {"cnn.com"}))
        line = json.dumps({"url": "http://www.cnn.com/a", "title": "A &amp; B", "date": "2026-12-29T01:00:00Z", "lang": "en"})
        self.assertEqual((parse(line, {"cnn.com"})["title"], parse(line, {"cnn.com"})["url"]), ("A & B", "https://www.cnn.com/a"))
        self.assertIsNone(parse(line, {"foxnews.com"}))


if __name__ == "__main__":
    unittest.main()
