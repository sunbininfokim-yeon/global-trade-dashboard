import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build as B  # noqa: E402
import lists as L  # noqa: E402


class Names(unittest.TestCase):
    def test_legal_forms_do_not_matter(self):
        for a, b in [("JSC SUEK", "SUEK"), ("PUBLIC JOINT STOCK COMPANY SEVERSTAL", "Severstal PJSC"), ("South Zagros Oil & Gas Production Company", "South Zagros Oil and Gas Production"), ("PETROLEOS DE VENEZUELA, S.A.", "Petróleos de Venezuela SA")]:
            self.assertEqual(B.norm(a), B.norm(b))
        self.assertNotEqual(B.norm("Rosneft Trading S.A."), B.norm("Rosneft PJSC"))

    def test_shares(self):
        self.assertEqual(B.parties("Rosneft PJSC [51%]; Other [49%]"), [("Rosneft PJSC", 51.0), ("Other", 49.0)])


class Lists(unittest.TestCase):
    def test_us(self):
        xml = b'''<sdnList xmlns="u"><publshInformation><Publish_Date>12/18/2026</Publish_Date></publshInformation>
        <sdnEntry><uid>1</uid><lastName>JSC SUEK</lastName><sdnType>Entity</sdnType><programList><program>RUSSIA-EO14024</program></programList>
        <akaList><aka><category>strong</category><lastName>SIBCO</lastName></aka><aka><category>weak</category><lastName>SK</lastName></aka></akaList><addressList><address><country>Russia</country></address></addressList></sdnEntry>
        <sdnEntry><uid>2</uid><lastName>IVANOV</lastName><sdnType>Individual</sdnType></sdnEntry></sdnList>'''
        rows, as_of = L.read_us(xml)
        self.assertEqual((as_of, len(rows), rows[0]["names"], rows[0]["countries"]), ("2026-12-18", 1, ["JSC SUEK", "SIBCO"], ["Russia"]))

    def test_gb_keeps_strong_names(self):
        head = "Unique ID,Name 6,Name 1,Name 2,Name 3,Name 4,Name 5,Alias strength,Designation Type,Regime Name,Sanctions Imposed,Address Country,Date Designated"
        text = f"Report Date: 23-Dec-2026\n{head}\nR1,ALROSA,,,,,,,Entity,Russia,Asset freeze,Russia,24/03/2022\nR1,AL,,,,,,Low quality a.k.a,Entity,Russia,Asset freeze,Russia,24/03/2022\n"
        rows, as_of = L.read_gb(text.encode())
        self.assertEqual((as_of, rows[0]["names"], rows[0]["date"]), ("2026-12-23", ["ALROSA"], "2022-03-24"))


class Matching(unittest.TestCase):
    def run_with(self, sites, **listed):
        old = B.facilities
        B.facilities = lambda: iter(sites)
        try:
            return B.build({k: ([L.entry(str(i), n, programme=p, countries=c) for i, (n, p, c) in enumerate(v)], "2026-01-01") for k, v in listed.items()})[0]
        finally:
            B.facilities = old

    def test_country_decides(self):
        doc = self.run_with([("a", "IRN", "A", [("Ministry of Petroleum", "owner", 100.0)]), ("b", "ROU", "B", [("Ministry of Petroleum Ltd", "owner", 100.0)])],
                            EU=[(["Ministry of Petroleum"], "IRN", ["IRAN (ISLAMIC REPUBLIC OF)"])])
        self.assertEqual(list(doc["sites"]), ["a"])

    def test_same_written_name_counts_abroad(self):
        doc = self.run_with([("a", "RUS", "A", [("LUKOIL PJSC", "owner", 100.0)]), ("b", "ROU", "B", [("LUKOIL PJSC", "owner", 99.0)])], US=[(["LUKOIL OAO"], "RUSSIA", ["Russia"])])
        self.assertEqual(sorted(doc["sites"]), ["a", "b"])

    def test_everyday_words_never_match(self):
        self.assertEqual(self.run_with([("a", "RUS", "A", [("Carbon LLC", "owner", 100.0)])], US=[(["CARBON"], "RUSSIA", ["Russia"])])["sites"], {})

    def test_alias_joins_lists(self):
        doc = self.run_with([("a", "RUS", "A", [("SUEK", "owner", None)])], US=[(["JSC SUEK", "Siberian Coal Energy Company"], "R", ["Russia"])], GB=[(["Siberian Coal Energy Company"], "R", ["Russia"])])
        self.assertEqual(sorted(doc["companies"][0]["on"]), ["GB", "US"])


    def test_shared_abbreviation_is_not_the_same_company(self):
        doc = self.run_with([("a", "RUS", "A", [("Ural Mining and Metallurgical Company", "owner", None)])], US=[(["Ural Mining and Metallurgical Company", "UGMK"], "R", ["Russia"])],
                            EU=[(["LLC Southern Mining and Metallurgical Complex", "LLC UGMK"], "UKR", ["RUSSIAN FEDERATION"])])
        self.assertEqual(list(doc["companies"][0]["on"]), ["US"])


class Published(unittest.TestCase):
    def test_file(self):
        doc = json.loads(B.OUT.read_text(encoding="utf-8"))
        self.assertTrue(all(x["read"] for x in doc["lists"].values()))
        ids = {f for f, _, _, _ in B.facilities()}
        self.assertTrue(set(doc["sites"]) <= ids)
        self.assertTrue(all(c["on"] for c in doc["companies"]))
        self.assertFalse([c["name"] for c in doc["companies"] if "Romania" in c["name"] or "Poland" in c["name"]])


class WholeRecords(unittest.TestCase):
    def test_owners_kept_in_facility_details_are_read(self):
        """The US and China list rows carry no owners; 26 refineries and fields went unmarked because of it."""
        rows = [got for _, iso, _, got in build.facilities() if iso == "CHN"]
        self.assertGreater(sum(any(role == "owner" for _, role, _ in got) for got in rows), len(rows) / 2)

if __name__ == "__main__":
    unittest.main()
