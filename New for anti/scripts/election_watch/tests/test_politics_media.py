import unittest

from politics_media import press_config, press_snapshot, references_fed


class PressPolicyTest(unittest.TestCase):
    def test_three_country_profiles_search_both_sides_and_ultimately_scope_fed(self):
        for country in ("USA", "GBR", "FRA"):
            config = press_config({"sources": [], "publishers": {}}, country, "publishers")
            sources = {row["id"]: row for row in config["sources"]}
            for side in ("left", "right"):
                self.assertTrue(sources[f"press-politics-{side}"]["allowed_publishers"])
                self.assertTrue(sources[f"press-fed-{side}"]["requires_fed"])
            if country != "USA":
                self.assertEqual(sources["fed-speeches"]["kind"], "remarks")
                self.assertEqual(sources["fed-speeches"]["institution"], "federal_reserve")
        usa = press_config({"sources": [], "publishers": {}}, "USA", "publishers")["sources"]
        broadcast = next(row for row in usa if row["id"] == "press-fed-broadcast")
        self.assertIn("cbsnews.com", broadcast["allowed_publishers"])
        self.assertTrue(broadcast["requires_fed"])
        self.assertTrue(references_fed("La Réserve fédérale et la BCE"))
        self.assertTrue(references_fed("Fed to cut rates"))
        self.assertFalse(references_fed("Fed up with parliamentary delays"))
        self.assertFalse(references_fed("He fed the dog"))

    def test_disclosure_is_for_media_and_honors_separate_editorial_ratings(self):
        common = {"title": "Fed chair speaks", "publisher": "The Wall Street Journal",
                  "publisher_domain": "wsj.com", "institutions": []}
        rows = press_snapshot({"country": "USA", "items": [
            {**common, "stream": "policy", "kind": "remarks"},
            {**common, "stream": "news", "kind": "news"},
            {**common, "stream": "news", "kind": "opinion"},
            {**common, "stream": "news", "kind": "opinion", "publisher_domain": "cnn.com"},
        ]})["items"]
        self.assertNotIn("press_perspective", rows[0])
        self.assertEqual([row["press_perspective"] for row in rows[1:]], ["center", "center_right", "unrated"])
        self.assertTrue(all("federal_reserve" in row["institutions"] for row in rows[1:]))
        self.assertTrue(rows[2]["press_source_url"].endswith("wall-street-journal-opinion-media-bias"))
