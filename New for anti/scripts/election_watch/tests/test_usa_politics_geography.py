"""Foreign relations, market geography and official deputy handovers."""

import unittest
from datetime import datetime, timezone

from politics_office_terms import is_in_term, reconcile_terms
from refresh_usa_politics_news import with_foreign_policy_archive
from usa_politics_deputies import seat, state_seats, treasury_seats, ustr_seats
from usa_politics_geography import policy_geography, publish_geography, report_geography


class UsaPoliticsGeographyTest(unittest.TestCase):
    def test_diplomatic_counterpart_region_stays_distinct_from_export_market(self):
        result = policy_geography(
            "Deputy Secretary Landau visits Ashgabat to discuss trade and energy cooperation",
            "The proposal would export gas to Europe through Azerbaijan. China is an existing importer.",
            institutions=["state_department"],
        )
        codes = {row["code"]: row["role"] for row in result["countries"]}
        self.assertEqual(codes, {"TKM": "counterpart", "AZE": "route_or_market", "CHN": "mentioned"})
        self.assertIn("Central Asia", result["policy_regions"])
        self.assertNotIn("Europe", result["policy_regions"])
        self.assertEqual(result["related_regions"][0]["region"], "Europe")

    def test_country_targets_and_unclassified_domestic_headline(self):
        policy = policy_geography("US announces tariffs on imports from Cuba", institutions=["ustr"])
        self.assertIn("Caribbean", policy["policy_regions"])
        self.assertEqual(policy["countries"][0]["code"], "CUB")
        self.assertIsNone(policy_geography("Georgia election officials hold briefing"))

    def test_report_country_tags_use_the_verified_catalog(self):
        result = report_geography({"countries": ["USA", "FRA", "TKM"]})
        self.assertEqual({row["code"] for row in result["countries"]}, {"FRA", "TKM"})
        self.assertIn("Europe", result["policy_regions"])
        self.assertIn("Central Asia", result["policy_regions"])

    def test_country_membership_supports_overlapping_policy_regions(self):
        for target, expected in (
            ("Russia", {"Russia", "Eastern Europe", "Europe"}),
            ("Japan", {"Northeast Asia", "Asia"}),
            ("Morocco", {"Northern Africa", "Africa", "MENA"}),
            ("Qatar", {"Middle East", "MENA"}),
            ("Cuba", {"Caribbean", "Latin America"}),
        ):
            with self.subTest(target=target):
                regions = policy_geography(f"Secretary meets with {target} officials", institutions=["state_department"])
                self.assertTrue(expected.issubset(regions["policy_regions"]))

    def test_polar_regions_and_outer_space_require_policy_evidence(self):
        for title, region in (
            ("US and allies announce a joint Arctic strategy", "Arctic"),
            ("The Antarctic Treaty reaches its anniversary", "Antarctic"),
            ("Bilateral dialogue on outer space security", "Space"),
        ):
            with self.subTest(title=title):
                self.assertIn(region, policy_geography(title)["policy_regions"])
                self.assertIn(region, report_geography({"title": title})["policy_regions"])
        self.assertIsNone(policy_geography("Commerce opens new office space", institutions=["commerce"]))

    def test_catalog_controls_exist_without_items_and_preserve_related_regions(self):
        source = {"countries": [{"code": "JPN", "role": "counterpart", "basis": "source_summary", "term": "Japan"}],
                  "policy_regions": ["East Asia"],
                  "related_regions": [{"region": "Europe", "role": "route_or_market"}]}
        payload = publish_geography({"items": [{"foreign_policy": source}]})
        self.assertIn("Northeast Asia", payload["items"][0]["foreign_policy"]["policy_regions"])
        self.assertNotIn("Europe", payload["items"][0]["foreign_policy"]["policy_regions"])
        self.assertEqual(payload["items"][0]["foreign_policy"]["related_regions"], source["related_regions"])
        self.assertIn("Antarctic", payload["foreign_policy_labels"]["browse_regions"])
        members = payload["foreign_policy_labels"]["region_countries"]
        self.assertEqual(set(members["Central Asia"]), {"KAZ", "KGZ", "TJK", "TKM", "UZB"})
        self.assertIn("MEX", members["Northern America"])
        self.assertIn("MEX", members["Latin America"])
        self.assertIn("FIN", members["Arctic"])
        self.assertEqual(members["Antarctic"], [])

    def test_foreign_policy_history_survives_feed_caps_and_expires_after_sixty_days(self):
        geography = {"countries": [], "policy_regions": ["Arctic"], "related_regions": []}

        def row(key, day, source="feed"):
            return {"id": key, "published_at": f"2026-{day}T00:00:00+00:00", "stream": "policy",
                    "source_ids": [source], "foreign_policy": geography}

        now = datetime(2026, 12, 13, tzinfo=timezone.utc)
        current = row("current", "12-12")
        evicted = row("evicted", "12-11")
        archive = row("archive", "10-15")
        expired = row("expired", "10-13")
        removed_release = row("removed", "10-15", "verified-executive-releases")
        result = with_foreign_policy_archive({"items": [current, archive]}, {
            "items": [current, evicted],
            "foreign_policy_archive": [archive, expired, removed_release],
        }, now)
        self.assertEqual([entry["id"] for entry in result["items"]], ["current"])
        self.assertEqual([entry["id"] for entry in result["foreign_policy_archive"]], ["evicted", "archive"])

    def test_official_us_deputy_change_closes_prior_person(self):
        old = seat("state_department", "국무부 부장관", "Prior Officer", "https://example.gov/prior")
        rosters = {"deputy": {"offices": [old], "status": "ok"}}
        terms = reconcile_terms([], rosters, "2026-12-13")
        update = seat("state_department", "국무부 부장관", "Next Officer", "https://example.gov/next", since="2026-12-14")
        new = reconcile_terms(terms, {"deputy": {"offices": [update], "status": "ok"}}, "2026-12-15")
        self.assertTrue(is_in_term(new[0], "2026-12-13"))
        self.assertFalse(is_in_term(new[0], "2026-12-14"))
        self.assertTrue(is_in_term(new[1], "2026-12-14"))

    def test_authoritative_state_and_treasury_rosters(self):
        roster = '<h1>Deputy Secretaries of State</h1><ul><li><a href="/departmenthistory/people/prior-officer">Prior Officer</a> (2025)</li></ul>'
        profile = b"<p>Deputy Secretary of State</p><p>Entry on Duty: August 1, 2025</p><p>Termination of Appointment: December 12, 2026</p>"
        seats, end = state_seats(roster, lambda url: profile, "2026-12-15")
        self.assertEqual((seats[0]["person_id"], end), ("", "2026-12-12"))
        self.assertEqual(treasury_seats('<tr><td>Deputy Secretary of the Treasury</td><td>Current Officer</td></tr>')[0]["person_id"],
                         "current-officer")

    def test_ustr_portfolio_order_independent(self):
        parts = []
        for name, text in (("Wto Officer", "Chief of Mission at the World Trade Organization"),
                           ("Other Officer", "current"),
                           ("Western Officer", "serves Europe and the Western Hemisphere")):
            parts.append(f'<h3><a href="/bio/{name}">Ambassador {name}</a></h3>'
                         f'<p>Deputy United States Trade Representative {text}.</p>')
        found = ustr_seats("".join(parts))
        self.assertEqual({row["office_id"] for row in found}, {"deputy:ustr:wto", "deputy:ustr:western", "deputy:ustr:other"})
