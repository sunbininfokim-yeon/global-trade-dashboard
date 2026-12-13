"""Foreign relations, market geography and official deputy handovers."""

import unittest

from politics_office_terms import is_in_term, reconcile_terms
from usa_politics_deputies import seat, state_seats, treasury_seats, ustr_seats
from usa_politics_geography import policy_geography, report_geography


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
