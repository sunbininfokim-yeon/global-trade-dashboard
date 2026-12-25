import unittest

from election_watch.extract_usa_eop import (
    CABINET_OFFICIAL_URLS,
    CORE_OFFICIAL_URLS,
    apply_changes,
    apply_official,
    load_changes,
    parse_administration_html,
    parse_cabinet_html,
    parse_staff_pdf_text,
    payroll_name_to_display,
)

CABINET_HTML = """
<html><body>
<h2 class="wp-block-heading"><strong>Scott Bessent</strong></h2>
<h3 class="wp-block-heading"><strong>Secretary of the Treasury</strong></h3>
<h2><strong>Russ Vought</strong></h2>
<h3><strong>Director of the Office of Management and Budget</strong></h3>
<h2><strong>Keith E. Sonderling</strong></h2>
<h3><strong>Acting Secretary of Labor</strong></h3>
<h2>Initiatives</h2>
<h3>Subscribe to the WH Newsletter</h3>
</body></html>
"""

ADMIN_HTML = """
<html><body>
<h1>The Administration</h1>
<h2>President Donald J. Trump</h2>
<h2>Vice President JD Vance</h2>
<h2>The Cabinet</h2>
</body></html>
"""

STAFF_TEXT = """
EXECUTIVE OFFICE OF THE PRESIDENT
ANNUAL REPORT TO CONGRESS ON WHITE HOUSE OFFICE PERSONNEL
WHITE HOUSE OFFICE
As of Date: Wednesday, July 1, 2026
NAME STATUS SALARY PAY BASIS POSITION TITLE
AGEN, JARROD P. EMPLOYEE $195,200.00 Per Annum ASSISTANT TO THE PRESIDENT AND EXECUTIVE DIRECTOR OF THE NATIONAL ENERGY DOMINANCE COUNCIL
HASSETT, KEVIN A. EMPLOYEE $195,200.00 Per Annum ASSISTANT TO THE PRESIDENT FOR ECONOMIC POLICY AND DIRECTOR OF THE NATIONAL ECONOMIC COUNCIL
LEAVITT, KAROLINE C. EMPLOYEE $195,200.00 Per Annum ASSISTANT TO THE PRESIDENT AND PRESS SECRETARY
For Official Use Only Page 4 of 8
For Official Use Only
RUBIO, MARCO A. EMPLOYEE $0.00 Per Annum ASSISTANT TO THE PRESIDENT AND NATIONAL SECURITY ADVISOR
SCAVINO, JR., DANIEL J. EMPLOYEE $195,200.00 Per Annum ASSISTANT TO THE PRESIDENT AND DEPUTY CHIEF OF STAFF AND DIRECTOR OF THE OFFICE OF PRESIDENTIAL PERSONNEL
WILES, SUSAN S. EMPLOYEE $195,200.00 Per Annum ASSISTANT TO THE PRESIDENT AND CHIEF OF STAFF
ADKISSON, SAMUEL D. EMPLOYEE $121,500.00 Per Annum SPECIAL ASSISTANT TO THE PRESIDENT AND ASSOCIATE COUNSEL
WHITE, PAULA M. EMPLOYEE $150,000.00 Per Annum SENIOR ADVISOR TO THE WHITE HOUSE FAITH OFFICE
HOMAN, THOMAS D. EMPLOYEE $195,200.00 Per Annum ASSISTANT TO THE PRESIDENT AND BORDER CZAR
KORN, JENNIFER S. EMPLOYEE $195,200.00 Per Annum DEPUTY ASSISTANT TO THE PRESIDENT AND FAITH DIRECTOR
DENTON, JAKE J. EMPLOYEE $80,000.00 Per Annum POLICY ADVISOR
JOHNSON, TRACY L. EMPLOYEE $195,200.00 Per Annum SENIOR ADVISOR
KLOPP, JACALYNNE B. EMPLOYEE $195,200.00 Per Annum DEPUTY ASSISTANT TO THE PRESIDENT AND ADVISOR
WITT, PATRICK J. EMPLOYEE $195,200.00 Per Annum EXECUTIVE DIRECTOR OF THE PRESIDENTIAL COUNCIL OF ADVISORS FOR DIGITAL ASSETS
"""


class ExtractUsaEopTests(unittest.TestCase):
    def test_cabinet_pairs_skip_newsletter(self):
        rows = parse_cabinet_html(CABINET_HTML)
        self.assertEqual(
            [r["portfolio_ko"] for r in rows],
            ["재무장관", "관리예산처장", "노동장관 (직무대행)"],
        )
        self.assertEqual(rows[2]["status"], "acting")
        self.assertEqual(rows[1]["name_en"], "Russ Vought")

    def test_admin_president_vp(self):
        parsed = parse_administration_html(ADMIN_HTML)
        self.assertEqual(parsed["president"], "Donald J. Trump")
        self.assertEqual(parsed["vice_president"], "JD Vance")

    def test_payroll_name(self):
        self.assertEqual(payroll_name_to_display("RUBIO, MARCO A."), "Marco A. Rubio")
        self.assertEqual(payroll_name_to_display("SCAVINO, JR., DANIEL J."), "Daniel J. Scavino, Jr.")
        self.assertEqual(payroll_name_to_display("CHEUNG, STEVEN"), "Steven Cheung")

    def test_staff_pdf_assistants(self):
        parsed = parse_staff_pdf_text(STAFF_TEXT)
        self.assertEqual(parsed["as_of"], "2026-07-01")
        self.assertEqual(parsed["assistants"]["nsa"]["name_en"], "Marco A. Rubio")
        self.assertEqual(parsed["assistants"]["nsa"]["salary_usd"], 0.0)
        self.assertEqual(parsed["assistants"]["nec_director"]["name_en"], "Kevin A. Hassett")
        self.assertEqual(parsed["assistants"]["wh_chief_of_staff"]["name_en"], "Susan S. Wiles")
        self.assertEqual(parsed["assistants"]["press_secretary"]["name_en"], "Karoline C. Leavitt")
        self.assertNotIn("wh_counsel", parsed["assistants"])
        self.assertTrue("ASSOCIATE COUNSEL" not in parsed["assistants"].get("nsa", {}).get("title", ""))

    def test_staff_pdf_topical_advisors(self):
        parsed = parse_staff_pdf_text(STAFF_TEXT)
        names = {row["name_en"] for row in parsed["topical_advisors"]}
        self.assertIn("Paula M. White", names)
        self.assertIn("Thomas D. Homan", names)
        self.assertIn("Jennifer S. Korn", names)
        self.assertIn("Marco A. Rubio", names)
        self.assertIn("Patrick J. Witt", names)
        self.assertIn("David O. Sacks", names)
        self.assertNotIn("Jake J. Denton", names)
        self.assertNotIn("Samuel D. Adkisson", names)
        unscoped = {row["name_en"] for row in parsed["unscoped_senior_advisors"]}
        self.assertIn("Tracy L. Johnson", unscoped)
        self.assertIn("Jacalynne B. Klopp", unscoped)
        self.assertNotIn("Paula M. White", unscoped)

    def test_official_person_urls_are_https_gov(self):
        self.assertTrue(CORE_OFFICIAL_URLS["Donald J. Trump"].startswith("https://www.whitehouse.gov/"))
        self.assertEqual(
            CABINET_OFFICIAL_URLS["Marco Rubio"],
            "https://www.state.gov/biographies/marco-rubio/",
        )
        self.assertTrue(all(url.startswith("http") for url in CABINET_OFFICIAL_URLS.values()))

    def test_cabinet_url_survives_name_spelling_change(self):
        self.assertEqual(
            CABINET_OFFICIAL_URLS["Keith Sonderling"],
            CABINET_OFFICIAL_URLS["Keith E. Sonderling"],
        )

    def test_appointments_since_the_payroll_survive_a_refresh_and_yield_to_a_newer_payroll(self):
        eop = {"payroll_as_of": "2026-07-01", "core": [{"id": "wh_chief_of_staff", "name_en": "Susan S. Wiles", "official_url": "wh"}],
               "assistants_to_the_president": [{"id": "press_secretary", "name_en": "Karoline C. Leavitt"}]}
        rows = [{"match": {"id": "wh_chief_of_staff"}, "since": "2026-11-09", "source": "president", "set": {"name_en": "Stephen Miller", "official_url": "news"}},
                {"match": {"id": "press_secretary"}, "since": "2026-10-16", "source": "press", "set": {"name_en": None, "status": "공석"}},
                {"match": {"id": "press_secretary"}, "since": "2027-01-01", "source": "president", "set": {"name_en": "Mike Waltz"}}]
        chief, press = eop["core"][0], eop["assistants_to_the_president"][0]
        apply_changes(eop, rows, "2026-12-25")
        self.assertEqual((chief["name_en"], press["name_en"], press["status"]), ("Stephen Miller", None, "공석"))
        payroll = lambda as_of, name: {"as_of": as_of, "assistants": {"wh_chief_of_staff": {"name_en": name}, "press_secretary": {"name_en": "Karoline C. Leavitt"}}}
        apply_official(eop, cabinet=[], admin={}, staff=payroll("2026-07-01", "Susan S. Wiles"), cabinet_as_of="2027-01-01", staff_source_id=None)
        apply_changes(eop, rows, "2027-01-01")
        self.assertEqual((chief["name_en"], press["name_en"], press.get("status")), ("Stephen Miller", "Mike Waltz", None))
        apply_official(eop, cabinet=[], admin={}, staff=payroll("2027-07-01", "Someone New"), cabinet_as_of="2027-08-01", staff_source_id=None)
        apply_changes(eop, rows, "2027-08-01")
        self.assertEqual((chief["name_en"], chief["official_url"], "since" in chief), ("Someone New", "wh", False))

    def test_every_recorded_change_finds_its_seat(self):
        import json
        from pathlib import Path
        eop = json.loads((Path(__file__).parents[1] / "config/extracted/usa_eop.json").read_text(encoding="utf-8"))
        eop["payroll_as_of"] = "2026-07-01"
        self.assertEqual([line for line in apply_changes(eop, load_changes(), "2027-01-02") if "no such seat" in line], [])


if __name__ == "__main__":
    unittest.main()
