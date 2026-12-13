"""Ukraine-specific source and office handover regressions."""

from datetime import datetime, timezone
import json
import unittest

from politics_office_terms import person_terms, reconcile_terms
from refresh_ukr_politics_news import ROOT, directory, item, parse_date, records, roster, seed_terms

CONFIG = json.loads((ROOT / "config/ukr_politics_sources.json").read_text())
PRESS = {"id": "press", "label": "Press", "stream": "news", "url": "https://media.example/"}
POLICY = {**PRESS, "id": "institution", "stream": "policy", "institution": "mod"}
DAY = "2026-12-13"
NOW = datetime.fromisoformat(DAY).replace(tzinfo=timezone.utc)


class UkraineBriefingTest(unittest.TestCase):
    def classify(self, title, terms=None, source=PRESS):
        return item((title, "https://media.example/story", NOW), source, CONFIG,
                    person_terms(terms if terms is not None else seed_terms(CONFIG)))

    def test_historical_general_stays_on_presidential_watch(self):
        row = self.classify("Former commander-in-chief of the Armed Forces of Ukraine Valerii Zaluzhnyi leads presidential election poll")
        self.assertIn("presidential", row["institutions"])
        self.assertNotIn("afu", row["institutions"])
        self.assertEqual([hit["id"] for hit in row["people"]], ["zaluzhnyi"])
        people = directory(CONFIG, seed_terms(CONFIG), DAY)
        self.assertEqual([role["group"] for role in people["zaluzhnyi"]["roles"]], ["presidential"])
        self.assertNotIn("syrskyi", people)

    def test_successful_official_change_replaces_only_that_seat(self):
        office = next(x for x in CONFIG["offices"] if x["id"] == "defence-minister")
        page = b'''<main><a href="/en/about-us/new-minister">
            <span title="New Minister">New Minister</span>
            <span title="Minister of Defence of Ukraine">Minister of Defence of Ukraine</span></a></main>'''
        fresh = roster(CONFIG, office, {}, DAY, lambda url: page)
        terms = reconcile_terms(seed_terms(CONFIG), {office["id"]: fresh}, DAY)
        old = next(row for row in terms if row["office_id"] == office["id"] and row["person_id"] == "khmara")
        self.assertEqual(old["until"], DAY)
        self.assertEqual(fresh["offices"][0]["name"], "New Minister")
        self.assertNotIn("khmara", directory(CONFIG, terms, DAY))
        history = self.classify("Former Ukrainian defence minister Evgeniy Khmara comments on NATO policy", terms)
        self.assertNotIn("mod", history["institutions"])
        active = self.classify("Ukrainian defence minister briefs NATO on procurement", terms)
        self.assertIn("mod", active["institutions"])
        self.assertEqual(active["people"][0]["id"], "New Minister")

    def test_past_president_stays_in_current_party(self):
        row = self.classify("Former Ukrainian President Petro Poroshenko comments on NATO's guarantees")
        self.assertIn("european_solidarity", row["institutions"])
        self.assertNotIn("presidency", row["institutions"])

    def test_failed_roster_does_not_end_term(self):
        office = next(x for x in CONFIG["offices"] if x["id"] == "defence-minister")
        fresh = roster(CONFIG, office, {}, DAY, lambda url: b"<h1>Access denied</h1>")
        self.assertEqual(fresh["status"], "stale")
        old = seed_terms(CONFIG)
        self.assertEqual(reconcile_terms(old, {office["id"]: fresh}, DAY), old)

    def test_scope_and_original_channel(self):
        title = "Ukraine and its NATO partners sign defence cooperation agreement"
        self.assertEqual(self.classify(title)["stream"], "news")
        self.assertEqual(self.classify(title, source=POLICY)["stream"], "policy")
        self.assertIsNone(self.classify("Ukraine frontline map and target coordinates update", source=POLICY))
        self.assertIsNone(self.classify("Ukraine announces veteran career day in the defense industry", source=POLICY))
        opposition = self.classify("Юлія Тимошенко розкритикувала бюджет і вимагала перегляду фінансування")
        self.assertIn("batkivshchyna", opposition["institutions"])
        self.assertIn("opposition", opposition["institutions"])

    def test_rada_native_timestamp_and_index_domain(self):
        moment = parse_date("10 Грудень  2026, Четвер    15:38")
        self.assertEqual(moment.isoformat(), "2026-12-10T13:38:00+00:00")
        raw = b"""<rss><channel><item><title>Press headline - Fake</title>
          <link>https://news.google.com/rss/articles/example</link>
          <pubDate>Fri, 11 Dec 2026 08:06:00 GMT</pubDate>
          <source url="https://unrelated.example/">Fake</source>
          </item></channel></rss>"""
        self.assertEqual(list(records({**PRESS, "index": "site:media.example"}, lambda url: raw)), [])
