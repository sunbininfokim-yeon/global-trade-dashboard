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


    def test_control_friendly_and_other_holders_are_separate(self):
        # 고려아연: 영풍 측(지배) · 한국기업투자홀딩스(공동보유자 = 우호) · 최윤범 측(경쟁) · 국민연금(기타)
        g = group("영풍", ["영풍", "고려아연", "와이피씨"], {"k": "고려아연(주)"})
        k = snap("고려아연(주)", owners=[("영풍", 0.2521, "최대주주"), ("(유)와이피씨", 0.0104, "계열회사")])
        k["governance"]["major_holders"] = [{"reporter": "영풍", "date": "2026-05-20", "related": [
            {"name": "영풍", "ratio": 0.2521, "shares": 1, "joint": False},
            {"name": "한국기업투자홀딩스", "ratio": 0.0825, "shares": 1, "joint": True},
            {"name": "장형진", "ratio": 0.0346, "shares": 1, "joint": False, "relation": "계열회사 임원"}],
            "contracts": [{"type": "담보계약", "counterparty": "엔에이치투자증권 주식회사"},
                          {"type": "의결권공동행사 합의서", "counterparty": "(유)와이피씨, (주)한국기업투자홀딩스, 장형진"}]}]
        k["governance"]["blocs"] = [{"label": "영풍 · 한국기업투자홀딩스 측", "control": True, "ratio": 0.41},
                                    {"label": "최윤범", "control": False, "side": "contest", "ratio": 0.1776},
                                    {"label": "국민연금공단", "control": False, "side": "neutral", "ratio": 0.0548},
                                    {"label": "그 밖의 주주", "dispersed": True, "ratio": 0.25}]
        s = structure(g, {"k": k})
        h = s["nodes"]["고려아연"]["holders"]
        self.assertEqual([x["name"] for x in h["friendly"]], ["한국기업투자홀딩스"])      # not the 담보 lender
        self.assertEqual([(x["name"], x["side"]) for x in h["other"]], [("최윤범", "contest"), ("국민연금공단", "neutral")])

    def test_five_pct_table_and_unlisted_holders(self):
        from dart_kfa.ownership import five_pct_table
        doc = ('<TABLE-GROUP ACLASS="SH5_PRE_STT"><TABLE><TR><TD>(기준일 : </TD><TU>2025년 12월 31일</TU></TR></TABLE>'
               "<TABLE><THEAD><TR><TH>구분</TH><TH>주주명</TH><TH>소유주식수</TH><TH>지분율(%)</TH><TH>비고</TH></TR></THEAD><TBODY>"
               "<TR><TD>5% 이상 주주</TD><TE>신창재</TE><TE>34,628,997</TE><TE>33.78</TE><TD>-</TD></TR>"
               "<TR><TE>SBI HOLDINGS INC</TE><TE>17,140,750</TE><TE>16.72</TE><TD>-</TD></TR>"
               "<TR><TE>코세어코리아 주식회사</TE><TE>10,038,830</TE><TE>9.79</TE><TD>-</TD></TR>"
               "<TR><TD>우리사주조합</TD><TE>-</TE><TE>569,000</TE><TE>0.56</TE><TD>-</TD></TR>"
               "</TBODY></TABLE></TABLE-GROUP>")
        t = five_pct_table(doc)
        self.assertEqual(t["as_of"], "2025-12-31")
        self.assertEqual([(x["name"], x["kind"]) for x in t["holders"]],
                         [("신창재", "5pct"), ("SBI HOLDINGS INC", "5pct"), ("코세어코리아", "5pct"), ("우리사주조합", "esop")])
        g = group("교보생명보험", ["교보생명보험", "교보증권"], {"k": "교보생명보험(주)"})
        k = snap("교보생명보험(주)", owners=[("신창재", 0.3379, "본인")], subs=[("교보증권", 0.8472)])
        k["governance"]["five_pct"] = t
        h = structure(g, {"k": k})["nodes"]["교보생명보험"]["holders"]
        self.assertEqual([x["name"] for x in h["other"]][:2], ["SBI HOLDINGS INC", "코세어코리아"])   # 신창재 is 지배, not here
        self.assertEqual(h["friendly"], [])                                   # no disclosed alliance

    def test_shown_companies_follow_size_not_listing(self):
        names = ["모회사"] + [f"자회사{i:02d}" for i in range(30)]
        g = group("가나", names, {"p": "모회사(주)"})
        subs = [(n, 0.6) for n in names[1:]]
        s = structure(g, {"p": snap("모회사(주)", owners=[("홍길동", 0.4, "본인")], subs=subs)},
                      {n: (i + 1) * 1e11 for i, n in enumerate(names[1:])})
        g["members"][1]["listed"] = True                                       # a small listed one
        shown = {k for k, n in s["nodes"].items() if n.get("show")}
        self.assertIn("자회사29", shown)                                       # the largest
        self.assertNotIn("자회사00", shown)                                    # the smallest
        self.assertIn("모회사", shown)                                         # apex, even with no size


if __name__ == "__main__":
    unittest.main()
