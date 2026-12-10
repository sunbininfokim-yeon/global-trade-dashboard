from datetime import datetime, timezone
from io import BytesIO
import tarfile
import unittest

from fra_politics_roster import group_title, minister_title, parse_government, seat
from politics_office_terms import person_terms, reconcile_terms
from refresh_fra_politics_news import FORMER_FRENCH, PARIS, normalize, official_gazette
from refresh_gbr_politics_news import people_matcher


class FrenchBriefingTest(unittest.TestCase):
    def test_successor_uses_the_same_ministry_and_preserves_historical_news(self):
        before = seat("minister:finance", {"name": "Example Prevost", "role": "Ministre"}, "ministers",
                      ["finance", "government"], title_pattern=minister_title("finance"))
        after = seat("minister:finance", {"name": "Alex Morgan", "role": "Ministre"}, "ministers",
                     ["finance", "government"], title_pattern=minister_title("finance"))
        terms = reconcile_terms([], {"government": {"status": "ok", "offices": [before]}}, "2026-12-07")
        terms = reconcile_terms(terms, {"government": {"status": "ok", "offices": [after]}}, "2026-12-08")
        directory = {row["person_id"]: {"names": [row["name"]]} for row in terms}
        match = people_matcher(directory, terms, local_timezone=PARIS, former_role=FORMER_FRENCH)
        source = {"id": "media", "label": "France", "query": "budget"}
        def article(title, hour, day=8):
            return normalize((title, "https://example.com/", datetime(2026, 12, day, hour, tzinfo=timezone.utc),
                              "", "Tests", "news"), source, match, person_terms(terms))
        incumbent = article("Le ministre des finances présente le budget", 10)
        self.assertEqual([p["id"] for p in incumbent["people"]], ["alex-morgan"])
        self.assertIn("finance", incumbent["institutions"])
        self.assertEqual(incumbent["topics"][0]["topic"], "finance")
        former = article("L'ancien ministre des finances Example Prevost intervient dans le débat", 10)
        self.assertIsNone(former)
        historical = article("Example Prevost présente le budget", 10, 7)
        self.assertEqual([p["id"] for p in historical["people"]], ["example-prevost"])
        self.assertIn("finance", historical["institutions"])

    def test_government_page_adds_new_portfolios_and_keeps_the_finance_office_id(self):
        roles = [("Alex Morgan", "Ministre de l’économie et des finances"),
                 ("New Official", "Ministre de la Recherche")]
        roles.extend((f"Example Minister{number}", f"Ministre de la Politique {number}") for number in range(10))
        roles.append(("Example Premier", "Premier ministre, chargé de la planification écologique"))
        html = "".join(f"<h3>{name}</h3><p>{title}</p>" for name, title in roles)
        ministers, premiers = parse_government(html.encode(), [])
        self.assertEqual(premiers[0]["office_id"], "prime_minister")
        self.assertIn("minister:finance", [office["office_id"] for office in ministers])
        self.assertIn("minister:ministre-de-la-recherche", [office["office_id"] for office in ministers])

    def test_group_title_uses_an_incumbent_only_when_group_is_named(self):
        position = seat("assembly:example", {"name": "Example Leader", "role": "그룹 원내대표"}, "assembly",
                        ["assembly"], title_pattern=group_title("Example Group", "EG"))
        terms = reconcile_terms([], {"assembly": {"status": "ok", "offices": [position]}}, "2026-12-08")
        match = people_matcher({"example-leader": {"names": ["Example Leader"]}}, terms,
                              local_timezone=PARIS, former_role=FORMER_FRENCH)
        self.assertEqual(match("Le président du groupe EG a présenté sa position", "", "2026-12-08")[0]["id"],
                         "example-leader")
        self.assertEqual(match("Le président de groupe a présenté sa position", "", "2026-12-08"), [])

    def test_gazette_keeps_good_increments_if_one_download_fails(self):
        xml = b"""<TEXTE><META><ID>JORFTEXT000000123456</ID><NATURE>LOI</NATURE>
            <TITREFULL>Loi de finances</TITREFULL><DATE_PUBLI>2026-12-07</DATE_PUBLI></META></TEXTE>"""
        raw = BytesIO()
        with tarfile.open(fileobj=raw, mode="w:gz") as archive:
            member = tarfile.TarInfo("jorf/JORFTEXT000000123456.xml")
            member.size = len(xml)
            archive.addfile(member, BytesIO(xml))
        url = "https://echanges.dila.gouv.fr/OPENDATA/JORFSIMPLE/"
        def reader(link):
            if link == url:
                return b'<a href="JORFSIMPLE_20261208-000001.tar.gz">latest</a><a href="JORFSIMPLE_20261207-000001.tar.gz">previous</a>'
            if "20261208" in link:
                raise OSError("archive unavailable")
            return raw.getvalue()
        row, = official_gazette(reader, url, datetime(2026, 12, 8, 12, tzinfo=timezone.utc))
        self.assertEqual(row[1], "https://www.legifrance.gouv.fr/jorf/id/JORFTEXT000000123456")


if __name__ == "__main__":
    unittest.main()
