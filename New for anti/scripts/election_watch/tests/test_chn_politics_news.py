import unittest
from datetime import datetime, timezone

from refresh_chn_politics_news import (
    appointment_events, department_party_scopes, directory, item, match_people, office_history, person_terms, seat,
)


class ChinaPoliticsTests(unittest.TestCase):
    def setUp(self):
        self.old = seat({"name_zh": "李乐成", "name_ko": "리러청", "since": "2025-04-30"},
                        "miit", "공업정보화부장", "ministers", "miit", "工业和信息化部部长")
        self.title = self.old["title_pattern"]
        self.templates = {self.title: {"office_id": "miit", "role": self.old["role"], "title": self.title,
                                       "group": "ministers", "institution": "miit"}}
        self.day = datetime(2026, 12, 7, 0, tzinfo=timezone.utc)
        self.url = "http://www.npc.gov.cn/npc/c2/c30834/202612/t20261207_12.html"

    def test_only_explicit_primary_document_changes_office(self):
        records = [(title, self.url, self.day, "전인대", "") for title in
                   ("中华人民共和国主席令（第九十三号）", "媒体猜测")]
        content = "<div>一、免去李乐成的工业和信息化部部长职务；任命王大为工业和信息化部部长。</div>"
        events, errors = appointment_events(records, self.templates, lambda _: content.encode())
        self.assertEqual(errors, [])
        self.assertEqual([e["action"] for e in events], ["remove", "appoint"])
        terms = office_history([self.old], self.templates, "2026-12-02", events)
        self.assertEqual({row["name"]: row["until"] for row in terms}, {"李乐成": "2026-12-07", "王大": None})
        people, affiliations = directory(terms), person_terms(terms)
        self.assertEqual([row["id"] for row in match_people("工業和信息化部部長出席", "2026-12-09", people, affiliations)], ["王大"])
        self.assertEqual([row["id"] for row in match_people("前工業和信息化部部長李樂成受訪", "2026-12-09", people, affiliations)], ["李乐成"])
        source = {"id": "press-test", "domain": "udn.com"}
        row = item(("前工業和信息化部部長李樂成受訪", self.url, self.day, "聯合報", "udn.com"),
                   source, people, affiliations, {"udn.com": {"perspective": "taiwan_pan_blue"}},
                   [{"id": "miit", "title_zh": "工业和信息化部"}])
        self.assertEqual(row["institutions"], [])
        self.assertEqual(row["press_perspective"], "taiwan_pan_blue")
        self.assertTrue(row["press_source_url"])

    def test_investigation_and_deputy_do_not_remove_minister(self):
        docs = [("全国人民代表大会常务委员会任免名单", self.url, self.day, "전인대", "")]
        content = "<p>决定接受调查。任命李某为工业和信息化部副部长。</p>"
        self.assertEqual(appointment_events(docs, self.templates, lambda _: content.encode()), ([], []))


    def test_department_party_secretary_is_separate_from_minister(self):
        dept = {"id": "miit", "title_zh": "工业和信息化部", "title_ko": "공업정보화부"}
        scopes = department_party_scopes([dept])
        key = "miit-secretary"
        term = seat({"name_zh": "王某甲", "since": "2026-12-01"}, key,
                    "당조서기", "party_secretaries", key, scopes[key]["title"])
        history = office_history([self.old, term], self.templates, "2026-12-02", [])
        people, affiliations = directory(history), person_terms(history)
        source = {"id": "press-test", "domain": "udn.com"}
        ratings = {"udn.com": {"perspective": "taiwan_pan_blue"}}

        def classify(title):
            return item((title, self.url, self.day, "聯合報", "udn.com"), source,
                        people, affiliations, ratings, [dept], scopes)

        row = classify("工業和信息化部黨組書記主持會議")
        self.assertIn(key, row["institutions"])
        self.assertIn("ccp-party-groups", row["institutions"])
        self.assertEqual([person["id"] for person in row["people"]], ["王某甲"])
        self.assertNotIn(key, classify("工業和信息化部部長李樂成出席會議")["institutions"])
        self.assertNotIn(key, classify("王某甲出席會議")["institutions"])


if __name__ == "__main__":
    unittest.main()
