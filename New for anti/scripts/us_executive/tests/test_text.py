import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from us_exec import korean, legislation, reports, rules, text  # noqa: E402


def roles(value):
    return {r["dept"]: r["role"] for r in text.affected_departments(value)}


class Departments(unittest.TestCase):
    def test_roles(self):
        got = roles("Within 90 days, the Secretary of War, in consultation with the Attorney General, shall submit a plan. "
                    "The Secretary of Commerce and the Secretary of the Treasury shall amend the schedule.")
        self.assertEqual(got, {"defense": "directed", "justice": "consulted", "commerce": "directed", "treasury": "directed"})

    def test_consultation_aside_does_not_hide_the_subject(self):
        got = roles("The Secretary of Commerce and the United States Trade Representative, in consultation with the Secretary of State, the "
                    "Secretary of the Treasury, the Secretary of Homeland Security, the Assistant to the President for Economic Policy, the Senior "
                    "Counselor for Trade and Manufacturing, and the Assistant to the President for National Security Affairs, shall recommend action.")
        self.assertEqual(got, {"commerce": "directed", "ustr": "directed", "state": "consulted", "treasury": "consulted", "homeland": "consulted"})

    def test_register_masthead_is_dropped(self):
        raw = "Federal Register, Volume 90 [Presidential Documents] From the Federal Register Online via the Government Publishing Office [<a href='x'>www.gpo.gov</a>] The Secretary of Labor shall act."
        self.assertEqual(text.fr_text(raw), "The Secretary of Labor shall act.")

    def test_memorandum_addressee(self):
        raw = "Memorandum of May 1, 2026 Delegation Memorandum for the Secretary of State[,] the Secretary of Energy By the authority vested in me I act."
        self.assertEqual(roles(text.fr_text(raw)), {"state": "directed", "energy": "directed"})

    def test_crs_summary(self):
        self.assertEqual(roles("This bill requires the Department of Veterans Affairs (VA) to report annually."), {"veterans": "directed"})
        self.assertEqual(roles("The Department of Energy must study U.S. reserves."), {"energy": "directed"})

    def test_not_the_cabinet_office(self):
        self.assertEqual(roles("The Texas Department of Transportation shall act. State Attorney General offices must comply."), {})

    def test_publication_boilerplate_is_not_impact(self):
        self.assertEqual(roles("(d) The costs for publication of this order shall be borne by the Department of State."), {})

    def test_evidence_is_the_sentence(self):
        row = text.affected_departments("Nothing here. The Secretary of State shall revoke visas under 8 U.S.C. 1182. Later text.")[0]
        self.assertEqual(row["evidence"], "The Secretary of State shall revoke visas under 8 U.S.C. 1182.")

    def test_every_department_resolves_itself(self):
        for dept in text.DEPARTMENTS:
            self.assertEqual(text.department_of(dept["names"][0]), dept["id"])
        self.assertIsNone(text.department_of("Tennessee Valley Authority"))


class Titles(unittest.TestCase):
    def test_reversed_agency_names(self):
        self.assertEqual(text.department_of("Veterans Affairs Department"), "veterans")
        self.assertEqual(text.department_of("Housing and Urban Development Department"), "housing")
        self.assertEqual(text.department_of("Treasury Department"), "treasury")

    def test_tidy(self):
        self.assertEqual(reports.tidy("Auction Schedule: PDF Format"), "Auction Schedule")
        self.assertEqual(reports.tidy("2024_Data_Mining_Report"), "2024 Data Mining Report")
        self.assertEqual(reports.tidy("March 12, 2026 Measles Outbreak Read More"), "Measles Outbreak")
        self.assertEqual(reports.tidy("Financial Agent Report for FY 2026 PDF document"), "Financial Agent Report for FY 2026")

    def test_retitle(self):
        source = {"id": "x", "adapter": "list", "retitle": [{"url": r".*TBACCharge(\d)(Q\d)(20\d\d).*", "title": r"Charge \1, \3 \2"}]}
        self.assertEqual(reports.item(source, "whatever", "https://a.gov/TBACCharge2Q42026.pdf")["title"], "Charge 2, 2026 Q4")


class Money(unittest.TestCase):
    def test_trade_deficit_is_not_a_budget(self):
        self.assertEqual(text.budget_clauses("We face a projected $49 billion annual agricultural trade deficit."), [])

    def test_appropriate_action_is_not_a_budget(self):
        self.assertEqual(text.budget_clauses("The Secretary shall take all appropriate action. The order is rescinded."), [])
        self.assertEqual(len(text.budget_clauses("Agencies shall terminate federal funding to the program.")), 1)

    def test_amounts_and_noise(self):
        got = text.budget_clauses("This order shall be implemented subject to the availability of appropriations. "
                                  "The Secretary of Energy shall obligate $1.2 billion for reactors. Unrelated sentence here.")
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]["amounts"], got[0]["depts"]), (["$1.2 billion"], ["energy"]))


class Rules(unittest.TestCase):
    def test_only_known_orders(self):
        known = {14257, 14346, 14219}
        self.assertEqual(rules.cited_orders("under Executive Order 14257, as amended, and E.O. 12866", known), [14257])
        self.assertEqual(rules.cited_orders("Executive Orders 14219 and 14346", known), [14219, 14346])

    def test_windows_cover_without_overlap(self):
        spans = list(rules.windows("2026-01-01"))
        self.assertTrue(all(a[1] < b[0] for a, b in zip(spans, spans[1:])))


class Reports(unittest.TestCase):
    SRC = {"id": "x", "adapter": "list", "series": [{"match": "Refunding Statement", "name_ko": "QRA", "type": "fiscal"}]}

    def test_series_marks_flagship(self):
        row = reports.item(self.SRC, "Quarterly Refunding Statement (PDF)", "https://e.gov/a")
        self.assertEqual((row["title"], row["type"], row["flagship"]), ("Quarterly Refunding Statement", "fiscal", True))
        self.assertFalse(reports.item(self.SRC, "Other", "https://e.gov/b")["flagship"])

    def test_dates(self):
        self.assertEqual(reports.parse_date("Posted November 4, 2026 by"), "2026-11-04")
        self.assertEqual(reports.parse_date("12/22/2026"), "2026-12-22")
        self.assertEqual(reports.parse_date("Wed, 23 Dec 2026 10:00:00 GMT"), "2026-12-23")
        self.assertIsNone(reports.parse_date("soon"))

    def test_pdf_prose_skips_contents(self):
        raw = ("CONTENTS\nIntroduction .......... 1\nExecutive Summary\nThe committee reviewed the borrowing outlook for the coming "
               "quarter in detail. Members agreed that auction sizes should remain steady through the period.\n")
        self.assertTrue(reports.prose_from(raw).startswith("The committee reviewed"))


class Bills(unittest.TestCase):
    def test_summary_beats_title(self):
        row = legislation.normalise({"bill_id": "1", "title": "Department of State Act", "current_stage": "enacted",
                                     "summary": "<p>This act directs the Department of Labor to pay $5 million.</p>"})
        self.assertEqual([d["dept"] for d in row["depts"]], ["labor"])
        self.assertEqual(row["budget"][0]["amounts"], ["$5 million"])


class Korean(unittest.TestCase):
    def test_ignores_unknown_keys_and_missing_key(self):
        reply = {"candidates": [{"content": {"parts": [{"text": '[{"key":"a","title":"제목","body":""},{"key":"z","title":"x","body":""}]'}]}}]}
        got = korean.translate([{"key": "a", "title": "t", "body": ""}], key="k", post=lambda *a: reply)
        self.assertEqual(got["done"], {"a": {"title": "제목", "body": None}})
        self.assertEqual(korean.translate([{"key": "a", "title": "t", "body": ""}], key="")["done"], {})


if __name__ == "__main__":
    unittest.main()
