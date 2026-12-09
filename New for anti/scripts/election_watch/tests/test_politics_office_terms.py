import unittest

from politics_office_terms import office_scopes, person_terms, reconcile_terms
from refresh_gbr_politics_news import apply_uk_offices
from refresh_usa_politics_news import dated_us_scopes, matcher_with_former_holders
from usa_politics_executive import executive_matcher, load_catalog
from usa_politics_people import build_directory
from usa_politics_live_offices import house_seats, senate_reference, senate_seats, staff_reference


def seat(office, person, name, scopes, since=None):
    return {"office_id": office, "person_id": person, "name": name, "institutions": scopes, "since": since}


class OfficeTurnoverTest(unittest.TestCase):
    def setUp(self):
        self.dod = ["defense", "white_house"]
        self.old = {**seat("cabinet:defense", "pete-hegseth", "Pete Hegseth", self.dod), "source": "cabinet"}
        self.next = seat("cabinet:defense", "alex-morgan", "Alex Morgan", self.dod, "2026-12-08")

    def test_replacement_stops_old_affiliation_and_preserves_prior_coverage(self):
        history = reconcile_terms([self.old], {"cabinet": {"status": "ok", "offices": [self.next]}}, "2026-12-09")
        people = person_terms(history)
        previous_holder = [{"id": "pete-hegseth", "match": "mention"}]
        successor = [{"id": "alex-morgan", "match": "mention"}]
        self.assertEqual(office_scopes(previous_holder, people, "2026-12-07"), self.dod)
        self.assertEqual(office_scopes(previous_holder, people, "2026-12-08"), [])
        self.assertEqual(office_scopes(successor, people, "2026-12-08"), self.dod)
        catalog = load_catalog()
        match = executive_matcher(catalog)
        tag = matcher_with_former_holders({}, history)
        ex_coverage = {"title": "Defense Secretary Pete Hegseth gives a private speech", "people": previous_holder}
        self.assertEqual(tag(ex_coverage["title"], ""), previous_holder)
        self.assertEqual(dated_us_scopes(ex_coverage, catalog, people, "2026-12-09", [], match), [])
        former_titles = [
            "Ex-Pentagon chief Pete Hegseth gives a private speech",
            "Pete Hegseth, former head of the Department of Defense, gives a private speech",
        ]
        for title in former_titles:
            self.assertEqual(dated_us_scopes({**ex_coverage, "title": title}, catalog, people, "2026-12-09", [], match), [])
        genuine_agency_coverage = {**ex_coverage, "title": "Department of Defense releases its report on Pete Hegseth"}
        self.assertIn("defense", dated_us_scopes(genuine_agency_coverage, catalog, people, "2026-12-09", [], match))

    def test_failing_roster_does_not_cause_vacancy_and_explicit_vacancy_does(self):
        self.assertEqual(reconcile_terms([self.old], {"cabinet": {"status": "unavailable", "offices": []}},
                                         "2026-12-08"), [self.old])
        vacant = seat("cabinet:defense", "", "", self.dod)
        history = reconcile_terms([self.old], {"cabinet": {"status": "ok", "offices": [vacant]}}, "2026-12-08")
        self.assertEqual(history, [{**self.old, "until": "2026-12-08"}])

    def test_another_current_role_survives_without_old_institution(self):
        old = {**seat("minister:1", "example", "Example Person", ["defence", "government"]), "source": "uk_government"}
        next_role = seat("minister:3", "example", "Example Person", ["treasury", "government"], "2026-12-08")
        history = reconcile_terms([old], {"uk_government": {"status": "ok", "complete": True, "offices": [next_role]}},
                                  "2026-12-08")
        item = {"stream": "news", "published_at": "2026-12-09T12:00:00Z",
                "title": "Former UK defence secretary Example Person gives a speech",
                "people": [{"id": "example", "match": "mention"}]}
        current = {"example": {"institutions": ["treasury", "government"]}}
        self.assertEqual(apply_uk_offices(item, current, person_terms(history))["institutions"], ["treasury", "government"])

    def test_house_parser_does_not_read_the_page_heading_as_the_speaker(self):
        source = ('<h1>Leadership</h1><section><p>Leadership details</p>'
                  '<h1>Rep. Example Speaker</h1><p class="title">Speaker of the House</p>'
                  '<a href="/members/E000111">Profile</a></section>')
        row, = house_seats(source)
        self.assertEqual(row["name"], "Example Speaker")
        self.assertEqual(row["office_id"], "house:speaker")

    def test_senate_reads_the_majority_party_from_its_current_leader(self):
        source = ('<p>Listed below are the current leadership and officers for the 120th Congress.</p>'
                  '<div><a>Senate Majority Leader</a><a>Schumer, Charles E.</a> (D-NY)</div>'
                  '<div><a>Republican Leader</a><a>Thune, John</a> (R-SD)</div>'
                  '<div><a>Republican Whip</a><a>Barrasso, John</a> (R-WY)</div>'
                  '<div><a>Chair of Steering &amp; Policy Committee</a><a>Klobuchar, Amy</a> (D-MN)</div>')
        seats = {row["office_id"]: row for row in senate_seats(source, "2027-01-03")}
        self.assertEqual(seats["senate:majority_leader"]["name"], "Charles E. Schumer")
        self.assertEqual(seats["senate:minority_leader"]["name"], "John Thune")
        self.assertEqual(seats["senate:minority_whip"]["party_abbr"], "GOP")
        with self.assertRaisesRegex(ValueError, "current Congress"):
            senate_seats(source, "2027-01-02")

    def test_senate_reference_expires_on_its_term_boundary(self):
        unavailable = {"status": "unavailable", "checked_at": None, "offices": []}
        congress = {"chambers": {"senate": {"current": {
            "checked_on": "2026-11-26", "ends_before": "2027-01-03", "leaders": [
                {"name": "Example Person", "title": "다수당 원내대표", "party_abbr": "GOP"},
            ],
        }, "incoming": {"leaders": [{"name": "Future Candidate", "title": "다수당 원내대표"}]}}}}
        current = senate_reference(unavailable, congress, "2026-12-08")
        self.assertEqual(current["status"], "reference")
        self.assertEqual([row["name"] for row in current["offices"]], ["Example Person"])
        terms = reconcile_terms([], {"senate": current}, "2026-12-08")
        ended = senate_reference({**current, "status": "stale"}, congress, "2027-01-04")
        self.assertEqual(ended["offices"], [])
        self.assertEqual(reconcile_terms(terms, {"senate": ended}, "2027-01-04")[0]["until"], "2027-01-03")

    def test_staff_roster_replaces_envoy_when_board_changes_by_role(self):
        def board(name, checked):
            rows = [
                {"name_en": "Example Person", "office_en": role}
                for role in ("Staff Secretary", "Border Czar", "Cabinet Secretary", "Director of Speechwriting")
            ]
            rows.append({"name_en": name, "office_en": "Special Envoy for Peace Missions"})
            return {"executive_live": {"generated_at": checked, "white_house": {
                "other_assistants_to_the_president": rows,
                "topical_advisors": {"members": [{
                    "id": "peace-steve-witkoff", "name_en": "Steve Witkoff", "domain_ko": "평화 특사",
                    "rank": "special_role", "office_en": "Assistant to the President and Special Envoy for Peace Missions",
                }]},
            }}}

        before = staff_reference(board("Steve Witkoff", "2026-12-07"), {}, "2026-12-07")
        after_board = board("Alex Morgan", "2026-12-08")
        after = staff_reference(after_board, before, "2026-12-08")
        history = reconcile_terms([], {"staff": before}, "2026-12-07")
        history = reconcile_terms(history, {"staff": after}, "2026-12-08")
        directory = build_directory(after_board, {}, {"aliases": {}}, "2026-12-08", official=after["offices"])
        self.assertIn("alex-morgan", directory)
        self.assertNotIn("steve-witkoff", directory)
        self.assertEqual(len([row for row in history if row["person_id"] == "steve-witkoff"]), 1)
        terms = person_terms(history)
        original = [{"id": "steve-witkoff", "match": "mention"}]
        self.assertIn("white_house", office_scopes(original, terms, "2026-12-07"))
        self.assertEqual(office_scopes(original, terms, "2026-12-08"), [])


if __name__ == "__main__":
    unittest.main()
