"""기업집단 출자 관계도(group_structure). Shapes copy the 2026 filings: 영풍
(영풍 -> 와이피씨 -> 고려아연 -> Sun Metals Holdings(호주) -> 영풍), 삼성 (삼성화재's
최대주주 table says '삼성생명'; 삼성생명 특별계정 in 삼성물산's 5% report), 한진
(대한항공 사우회 is not 대한항공), LG (지주회사 KSIC 64992)."""
import unittest

from dart_kfa.group_structure import structure


def snap(entity, owners=(), subs=(), assoc=(), induty="", holders=()):
    return {"entity": entity, "induty_code": induty,
            "governance": {"control": {"members": [{"name": n, "ratio": r, "relation": rel} for n, r, rel in owners]},
                           "major_holders": [{"date": "2026-07-03", "related": [{"name": n, "ratio": r, "shares": 1}
                                                                                 for n, r in holders]}] if holders else []},
            "subsidiaries": {"rows": [{"name": n, "ownership": o} for n, o in subs]},
            "associates": {"rows": [{"name": n, "ownership": o} for n, o in assoc]}}


def group(name, members, filers):
    return {"name": name, "members": [{"name": m, "listed": m in filers} for m in members],
            "filers": [{"corp_code": c, "entity": filers[c]} for c in filers]}


class Structure(unittest.TestCase):
    def test_loop_through_an_overseas_subsidiary(self):
        g = group("영풍", ["영풍", "고려아연", "와이피씨"], {"y": "(주)영풍", "k": "고려아연(주)"})
        snaps = {
            "y": snap("(주)영풍", owners=[("영풍개발", 0.1664, "계열회사"), ("Sun Metals Holdings Limited", 0.1072, "기타")],
                      subs=[("(유)와이피씨", 1.0)], assoc=[("고려아연", 0.2706)]),
            "k": snap("고려아연(주)", owners=[("(유)와이피씨", 0.2521, "본인")], subs=[("Sun Metals Holdings Ltd", 1.0)]),
        }
        s = structure(g, snaps)
        self.assertEqual(s["kind"], "circular")
        c = s["cycles"][0]
        self.assertEqual(c["via_overseas"], ["Sun Metals Holdings Limited"])
        self.assertEqual(len(c["path"]), 4)                         # 영풍 -> 와이피씨 -> 고려아연 -> SMH -> 영풍

    def test_holding_company_apex(self):
        g = group("LG", ["엘지", "엘지전자", "엘지화학"], {"l": "(주)LG", "e": "엘지전자(주)"})
        snaps = {"l": snap("(주)LG", induty="64992", owners=[("구광모", 0.1564, "본인")],
                           assoc=[("엘지전자", 0.3367), ("엘지화학", 0.3006)]),
                 "e": snap("엘지전자(주)", owners=[("(주)LG", 0.3367, "최대주주")])}
        s = structure(g, snaps)
        self.assertEqual((s["kind"], s["apex"]["name"], s["apex"]["reach"]), ("holding", "엘지", 2))
        self.assertEqual(s["apex_owners"][0]["name"], "구광모")

    def test_short_name_special_account_and_association(self):
        g = group("삼성", ["삼성물산", "삼성생명보험", "삼성화재해상보험", "삼성생명서비스손해사정"],
                  {"c": "삼성물산(주)", "l": "삼성생명보험(주)", "f": "삼성화재해상보험(주)"})
        snaps = {
            "c": snap("삼성물산(주)", owners=[("이재용", 0.2181, "본인"), ("삼성생명보험(특별계정)", 0.0004, "계열회사")],
                      holders=[("삼성생명보험", 0.0005)]),
            "l": snap("삼성생명보험(주)", owners=[("삼성물산", 0.1934, "최대주주"), ("이재용", 0.1044, "특수관계인")]),
            "f": snap("삼성화재해상보험(주)", owners=[("삼성생명", 0.159, "최대주주 본인")]),
        }
        s = structure(g, snaps)
        self.assertEqual(s["cycles"], [])                            # 특별계정 is not 삼성생명's own holding
        self.assertEqual((s["kind"], s["apex"]["name"]), ("cross", "삼성물산"))
        into_fire = [e for e in s["edges"] if e["to"] == "삼성화재해상보험"]
        self.assertEqual(into_fire[0]["from"], "삼성생명보험")         # '삼성생명' resolved to the member

        g2 = group("한진", ["한진칼", "대한항공"], {"h": "(주)한진칼"})
        s2 = structure(g2, {"h": snap("(주)한진칼", owners=[("조원태", 0.0579, "본인"), ("대한항공 사우회", 0.0109, "기타")],
                                     subs=[("대한항공", 0.2613)])})
        self.assertEqual(s2["cycles"], [])                            # 사우회 is the employees' association

    def test_foundation_officer_is_a_person(self):
        # 교보생명: 박진호 '특수관계인(비영리법인 임원)' is a person; 교보교육재단 is the foundation
        g = group("교보생명보험", ["교보생명보험", "교보증권"], {"k": "교보생명보험(주)"})
        s = structure(g, {"k": snap("교보생명보험(주)", owners=[("신창재", 0.3379, "본인"),
                                                              ("박진호", 0.0001, "특수관계인(비영리법인 임원)"),
                                                              ("교보교육재단", 0.0074, "특수관계인(비영리법인)")],
                                   subs=[("교보증권", 0.8472)])})
        kinds = {n["name"]: n["kind"] for n in s["nodes"].values()}
        self.assertEqual((kinds["박진호"], kinds["교보교육재단"]), ("person", "foundation"))

    def test_operating_company_holding_every_affiliate_directly(self):
        # 교보생명: no 지주회사 code, but it holds 교보증권·교보문고·라이프플래닛 itself
        g = group("교보생명보험", ["교보생명보험", "교보증권", "교보문고", "교보라이프플래닛생명보험"], {"k": "교보생명보험(주)"})
        s = structure(g, {"k": snap("교보생명보험(주)", owners=[("신창재", 0.3379, "본인")],
                                   subs=[("교보증권", 0.8472), ("교보문고", 1.0), ("교보라이프플래닛생명보험", 1.0)])})
        self.assertEqual((s["kind"], s["apex"]["direct"], s["apex"]["reach"]), ("operating_holding", 3, 3))

    def test_no_owner_table_no_verdict_and_holding_by_name(self):
        # 기아 is the highest filer until 현대자동차's 최대주주 table arrives: not a de-facto 지주
        g = group("현대자동차", ["기아", "현대모비스", "현대위아", "현대오토에버"], {"k": "기아(주)"})
        s = structure(g, {"k": snap("기아(주)", subs=[("현대위아", 0.5), ("현대오토에버", 0.6), ("현대모비스", 0.6)])})
        self.assertEqual(s["kind"], "cross")
        # 포스코홀딩스 files under its old steel 업종코드
        g2 = group("포스코", ["포스코홀딩스", "포스코", "포스코퓨처엠"], {"p": "포스코홀딩스(주)"})
        s2 = structure(g2, {"p": snap("포스코홀딩스(주)", induty="241", subs=[("포스코", 1.0)], assoc=[("포스코퓨처엠", 0.59)])})
        self.assertEqual(s2["kind"], "holding")


if __name__ == "__main__":
    unittest.main()
