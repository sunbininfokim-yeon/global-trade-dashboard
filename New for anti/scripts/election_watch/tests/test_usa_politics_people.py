import json
import unittest

from refresh_usa_politics_news import reindex_people
from usa_politics_people import CONFIG, build_directory, build_matcher, watch_sources


class UsaPoliticsPeopleTest(unittest.TestCase):
    def setUp(self):
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        usa = {
            "executive_live": {
                "core": [{"name_en": "Donald J. Trump", "office_ko": "대통령"}],
                "cabinet": [
                    {"name_en": "Marco Rubio", "portfolio_ko": "국무장관"},
                    {"name_en": "Scott Bessent", "portfolio_ko": "재무장관"},
                ],
                "white_house": {
                    "assistants_to_the_president": [{
                        "name_en": "Marco A. Rubio", "office_ko": "국가안보보좌관",
                    }],
                    "topical_advisors": {"members": [
                        {"name_en": "Steve Witkoff", "office_en": "Special Envoy", "rank": "assistant_to_the_president"},
                        {"name_en": "Anita Smith", "office_en": "Special Assistant", "rank": "special_assistant"},
                        {"name_en": "Junior Staff", "office_en": "Deputy Director", "rank": "deputy_director"},
                    ]},
                },
            },
            "ui_ready": {"congress": {"floor_leadership": [
                {"chamber": "house", "office": "speaker", "name": "Rep. Mike Johnson"},
                {"chamber": "senate", "office": "senate_majority_leader", "name": "Sen. John Thune"},
            ]}},
        }
        congress = {"chambers": {"senate": {"current": {
            "checked_on": "2026-11-01", "ends_before": "2027-01-03",
            "leaders": [{"name": "John Thune", "title": "다수당 원내대표"}],
        }}}}
        self.directory = build_directory(usa, congress, config, "2026-12-06")

    def test_posts_are_joined_by_identity_and_group(self):
        rubio = self.directory["rubio"]
        self.assertEqual({role["group"] for role in rubio["roles"]}, {"cabinet", "advisors"})
        self.assertIn("Marco A. Rubio", rubio["names"])
        self.assertIn("anita-smith", self.directory)
        self.assertNotIn("junior-staff", self.directory)
        self.assertEqual(self.directory["john-thune"]["roles"][0]["as_of"], "2026-11-01")
        self.assertIn("ken-martin", self.directory)
        self.assertEqual(self.directory["dmitriev"]["roles"][0]["group"], "counterparts")

    def test_name_variants_match_and_do_not_treat_surnames_as_fixed_roles(self):
        match = build_matcher(self.directory)
        self.assertEqual({row["id"] for row in match(
            "Secretary Rubio speaks with Bessent and Kiril Dmitriev", ""
        )}, {"rubio", "bessent", "dmitriev"})
        self.assertEqual(match("Johnson's campaign committee meets", ""), [])
        self.assertEqual(match("Former Speaker Johnson gives interview", ""),
                         [{"id": "mike-johnson", "match": "mention"}])

    def test_search_and_reindex_cover_roster_without_changing_the_collection_date(self):
        rows = list(watch_sources(self.directory, [{"track": "trump"}, {"tracks": ["joe-gruters"]}]))
        targets = {key for row in rows for key in row["tracks"]}
        self.assertIn("bessent", targets)
        self.assertIn("kc-crosbie", targets)
        self.assertNotIn("trump", targets)
        self.assertNotIn("joe-gruters", targets)

        snapshot = {"updated_at": "2026-12-06T00:00:00+00:00", "items": [
            {"title": "Scott Bessent comments on Russian sanctions", "people": []},
        ]}
        indexed = reindex_people(snapshot, self.directory)
        self.assertEqual(indexed["updated_at"], snapshot["updated_at"])
        self.assertEqual(indexed["items"][0]["people"], [{"id": "bessent", "match": "mention"}])
