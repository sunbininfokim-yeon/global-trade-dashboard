from datetime import datetime, timezone
from html import escape
import json
import unittest

from gbr_politics_roster import NATIONAL_SECURITY_OFFICE, national_security_offices, parse_offices
from politics_article_crawl import ArticleCrawler, article_paragraphs, robots_allows, robots_rules
from refresh_gbr_politics_news import CONFIG, DATA, apply_uk_offices, build_directory, people_matcher, refresh, source_plan, uk_office_terms
from politics_office_terms import person_terms


NOW = datetime(2026, 12, 7, 12, tzinfo=timezone.utc)


class BritishBriefingTest(unittest.TestCase):
    def setUp(self):
        self.config = json.loads(CONFIG.read_text(encoding="utf-8"))
        board = json.loads((DATA / "elections_board_v1.json").read_text(encoding="utf-8"))
        self.country = next(row for row in board["countries"] if row["iso3"] == "GBR")
        self.directory = build_directory(self.country, self.config)
        self.match = people_matcher(self.directory)

    def test_iran_headline_matches_british_security_adviser_by_title(self):
        date = "2026-12-05"
        self.assertEqual(
            self.match("Iran asks Britain’s national security adviser to mediate", "", date),
            [{"id": "jonathan-powell", "match": "role", "basis": "headline", "term": "britain s national security adviser"}],
        )
        for title in (
            "Iran meets the US national security adviser",
            "Iran speaks to the UK deputy national security adviser",
            "A former UK national security adviser commented on Iran",
        ):
            self.assertEqual(self.match(title, "", date), [], title)

    def test_direct_publisher_description_and_verified_articles_belong_to_powell(self):
        media = {"id": "direct-media", "label": "Example", "url": "https://example.org/rss", "media": True}
        direct = (
            '<rss><channel><item><title>Iran seeks help mediating with Washington</title>'
            '<link>https://example.org/news</link><pubDate>Sun, 06 Dec 2026 12:00:00 GMT</pubDate>'
            f'<description>{escape("The UK national security adviser spoke to Tehran.")}</description>'
            '</item></channel></rss>'
        )
        data = refresh({**self.config, "sources": [media]}, self.directory, {}, NOW, lambda _: direct)
        powell = [row for row in data["items"] if any(p["id"] == "jonathan-powell" for p in row["people"])]
        self.assertEqual(len(powell), 4)
        self.assertTrue(all(row["stream"] == "news" for row in powell))
        self.assertTrue(all(row["topics"][0]["topic"] == "security" for row in powell))
        self.assertIn("national_security", powell[0]["institutions"])
        self.assertTrue(any("denies" in row["title"] for row in powell))

    def test_gov_uk_adviser_replacement_updates_search_and_uses_article_date(self):
        offices = national_security_offices(b"<p>The current National Security Adviser is <a>Alex Morgan</a>, "
                                           b"who advises the Prime Minister.</p>")
        self.assertEqual(offices[0]["id"], NATIONAL_SECURITY_OFFICE)
        rosters = {"security_adviser": {"status": "ok", "checked_at": NOW.isoformat(), "offices": offices}}
        directory = build_directory(self.country, self.config, rosters)
        self.assertNotIn("jonathan-powell", directory)
        self.assertTrue(any("Alex+Morgan" in source["request_url"] for source in source_plan(self.config, directory)))
        self.assertTrue(all("Jonathan+Powell" not in source["request_url"] for source in source_plan(self.config, directory)))
        terms = uk_office_terms([], rosters, directory, "2026-12-07", self.config["people"])
        match = people_matcher({**directory, "jonathan-powell": {"names": ["Jonathan Powell"]}}, terms)
        title = "Iran asks the UK national security adviser to mediate"
        self.assertEqual([person["id"] for person in match(title, "", "2026-12-06")], ["jonathan-powell"])
        self.assertEqual([person["id"] for person in match(title, "", "2026-12-08")], ["alex-morgan"])
        headline = "UK national security adviser Jonathan Powell spoke privately"
        published = "2026-12-08T12:00:00Z"
        tags = match(headline, "", published)
        self.assertEqual([person["id"] for person in tags], ["jonathan-powell"])
        article = {"title": headline, "stream": "news", "published_at": published, "people": tags}
        self.assertEqual(apply_uk_offices(article, directory, person_terms(terms))["institutions"], [])

    def test_bank_members_have_distinct_roles_and_ambiguous_names_require_context(self):
        self.assertEqual(sum(row["institutions"] == ["bank_of_england"] for row in self.directory.values()), 9)
        self.assertEqual(self.match("The director Alan Taylor discussed the show", "", "2026-12-05"), [])
        self.assertEqual(
            self.match("MPC member Alan Taylor speaks about inflation", "", "2026-12-05"),
            [{"id": "alan-taylor", "match": "mention", "basis": "headline", "term": "alan taylor"}],
        )
        self.assertEqual(
            self.match("Bank of England governor warns about inflation", "", "2026-12-05"),
            [{"id": "andrew-bailey", "match": "role", "basis": "headline", "term": "bank of england governor"}],
        )

    def test_current_shadow_posts_match_titles_without_linking_government_ministers(self):
        def holder(name, person_id, *, start="2026-08-01", end=None):
            return {
                "startDate": start, "endDate": end,
                "member": {"value": {"id": person_id, "nameDisplayAs": name, "latestHouseMembership": {
                    "house": 1, "membershipStatus": {"statusIsActive": True},
                }}},
            }

        def post(office_id, role, holders):
            return json.dumps([{"value": {
                "id": office_id, "name": role, "governmentDepartments": [{"id": 50}], "postHolders": holders,
            }}])

        government = post(34, "Chancellor of the Exchequer", [holder("John Healey", 400)])
        new_role = post(9999, "Minister for Regional Delivery", [holder("Example Minister", 7777)])
        government = json.dumps([*json.loads(government), *json.loads(new_role)])
        opposition = post(12, "Shadow Chancellor of the Exchequer", [
            holder("Mr Andrew Griffith", 401), holder("Previous Candidate", 402, end="2026-11-30"),
            holder("Future Candidate", 403, start="2027-01-01"),
        ])
        offices = {scope: {"status": "ok", "checked_at": NOW.isoformat(), "offices": parse_offices(raw, scope, "2026-12-07")}
                   for scope, raw in (("government", government), ("shadow", opposition))}
        directory = build_directory(self.country, self.config, offices)
        match = people_matcher(directory)
        self.assertIn("example-minister", directory)
        self.assertEqual(match("UK minister for regional delivery announces a plan", "", "2026-12-07")[0]["id"],
                         "example-minister")
        self.assertEqual([row["name"] for row in parse_offices(opposition, "shadow", "2026-12-07")], ["Andrew Griffith"])
        self.assertEqual(match("The Shadow Chancellor of the Exchequer responds", "", "2026-12-06"),
                         [{"id": "andrew-griffith", "match": "role", "basis": "headline",
                           "term": "shadow chancellor of the exchequer"}])
        self.assertEqual(match("The Chancellor of the Exchequer speaks", "", "2026-12-06"),
                         [{"id": "john-healey", "match": "role", "basis": "headline",
                           "term": "chancellor of the exchequer"}])
        self.assertIn("shadow_cabinet", directory["andrew-griffith"]["institutions"])

    def test_crawl_matches_article_without_a_name_in_the_feed(self):
        url = "https://example.org/iran-story"
        media = {
            "id": "direct-media", "label": "Example", "url": "https://example.org/rss",
            "media": True, "require_match": True,
        }
        feed = (
            f'<rss><channel><item><title>Iran seeks mediation</title><link>{url}</link>'
            '<pubDate>Sun, 06 Dec 2026 12:00:00 GMT</pubDate></item></channel></rss>'
        )
        public = {
            "https://example.org/robots.txt": ("User-agent: *", {"Content-Type": "text/plain"}),
            url: (
                "<main><ul><li>The UK national security adviser met Iranian representatives."
                " Another detail only in the body.</li></ul>"
                "<aside><p>Read our earlier coverage of Andy Burnham.</p></aside></main>",
                {"Content-Type": "text/html"},
            ),
        }
        crawler = ArticleCrawler(["example.org"], reader=public.__getitem__)
        config = {**self.config, "sources": [media], "verified_news": []}
        snapshot = refresh(config, self.directory, {}, NOW, lambda _: feed, crawler=crawler)
        item, = snapshot["items"]
        self.assertEqual(item["people"], [{
            "id": "jonathan-powell", "match": "role", "basis": "article", "term": "uk national security adviser",
        }])
        self.assertIn("national_security", item["institutions"])
        self.assertNotIn("Another detail only in the body", json.dumps(snapshot))
        self.assertEqual(snapshot["article_crawl"]["read"], 1)
        following = refresh(config, self.directory, snapshot, NOW, lambda _: feed)
        self.assertEqual(following["items"][0]["people"], item["people"])

    def test_shared_post_without_a_name_is_left_unresolved(self):
        directory = {key: {"names": [name], "title_rules": [("uk shadow equality minister", None)]}
                     for key, name in (("a", "Person A"), ("b", "Person B"))}
        match = people_matcher(directory)
        self.assertEqual(match("UK shadow equality minister speaks", "", "2026-12-07"), [])
        self.assertEqual([p["id"] for p in match("UK shadow equality minister Person B speaks", "", "2026-12-07")], ["b"])

    def test_crawler_honors_robots_and_excludes_hidden_and_paywalled_content(self):
        policy = robots_rules("User-agent: *\nDisallow: /\n"
                              "User-agent: GlobalTradeDashboard\nDisallow: /reports/\n"
                              "\nAllow: /reports/public$\nDisallow: /*?print=1$")
        self.assertTrue(robots_allows(policy, "https://example.org/reports/public"))
        self.assertFalse(robots_allows(policy, "https://example.org/reports/public?print=1"))
        self.assertFalse(robots_allows(policy, "https://example.org/reports/private"))
        self.assertFalse(article_paragraphs('<main><p>Paywalled</p></main><script>{"isAccessibleForFree":false}</script>'))
        self.assertEqual(article_paragraphs(
            '<article><p><a href="/a">One</a> account.</p><nav><li>Related link</li></nav>'
            '<ul><li>Bulletin.</li></ul><p hidden>Hidden.</p></article>'
        ), ["One account.", "Bulletin."])


if __name__ == "__main__":
    unittest.main()
