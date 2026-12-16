import unittest

from politics_office_terms import person_terms, reconcile_terms
from refresh_jpn_politics_news import affiliations, directory, domestic_first, faction_index, key, parse_cas, html, seat, stamp


class JapanPoliticsTests(unittest.TestCase):
    def test_roster_change_does_not_attribute_former_minister_to_successor(self):
        old = seat("山田 太郎", "재무대신", "mof", "cabinet", "mof", "https://www.kantei.go.jp/", role_ja="財務大臣")
        new = seat("山本 花子", "재무대신", "mof", "cabinet", "mof", "https://www.kantei.go.jp/", role_ja="財務大臣")
        previous = reconcile_terms([], {"cabinet":{"status":"ok","offices":[old],"complete":True}}, "2026-11-01")
        terms = reconcile_terms(previous, {"cabinet":{"status":"ok","offices":[new],"complete":True}}, "2026-12-01")
        people = directory(terms, {}, {})
        memberships = person_terms(terms)
        people_found, scopes = affiliations("前財務相 山田太郎の発言", "2026-12-02", people, memberships)
        self.assertEqual([row["id"] for row in people_found], ["山田太郎"])
        self.assertNotIn("mof", scopes)
        people_found, scopes = affiliations("財務相が記者会見", "2026-12-02", people, memberships)
        self.assertEqual([row["id"] for row in people_found], ["山本花子"])
        self.assertIn("mof", scopes)

    def test_faction_evidence_distinguishes_active_former_and_unknown(self):
        factions = {"by_status":{"a":{"factions":[{"id":"aso","name_ko":"아소파"},{"id":"ex_abe","name_ko":"옛 아베파"}]}}}
        config = {"faction_sources":[("2026-09-17","https://example.org/evidence",{"鈴木 俊一":"aso","関芳弘":"ex_abe","高市早苗":"none"})]}
        index = faction_index(config, factions)
        self.assertEqual(index[key("鈴木　俊一")]["status"], "active")
        self.assertEqual(index["関芳弘"]["status"], "former")
        self.assertEqual(index["高市早苗"]["status"], "none")
        self.assertNotIn("田中太郎", index)

    def test_partial_cabinet_secretariat_response_is_rejected(self):
        page = html('<table><tr><td data-label="職名">国家安全保障局長</td><td data-label="氏名">田中太郎</td></tr></table>'.encode())
        with self.assertRaises(ValueError):
            parse_cas(page)

    def test_official_date_validation(self):
        self.assertEqual(stamp("令和８年１２月１１日").isoformat(), "2026-12-10T15:00:00+00:00")
        self.assertIsNone(stamp("令和8年2月30日"))


    def test_domestic_reports_win_and_foreign_gaps_are_limited(self):
        def article(key_, title, country, date, institution):
            return {"id": key_, "title": title, "press_country": country, "published_at": f"{date}T09:00:00+00:00",
                    "stream": "news", "institutions": [institution], "people": [], "topics": []}

        rows = [
            article("jp", "日銀の金利発表", "JPN", "2026-12-11", "boj"),
            article("ap", "Bank of Japan announces rate decision", "USA", "2026-12-11", "boj"),
            article("caixin", "日本財政政策", "CHN", "2026-12-11", "mof"),
            article("russia-duplicate", "Япония обсуждает бюджет", "RUS", "2026-12-10", "mof"),
            article("russia", "Такая позиция: Япония и стратегические отношения", "RUS", "2026-12-10", "mofa"),
            article("off-topic", "US military spending", "USA", "2026-12-11", "mod"),
            article("outside-list", "Japan's defence policy", "GBR", "2026-12-11", "mod"),
        ]
        self.assertEqual({row["id"] for row in domestic_first(rows)}, {"jp", "caixin", "russia"})


if __name__ == "__main__":
    unittest.main()
