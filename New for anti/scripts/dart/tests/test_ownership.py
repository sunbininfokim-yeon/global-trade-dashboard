"""지분·이사 엔진(ownership).

Fixtures copy real filing shapes: 한진칼 조원태 대량보유 보고 (한국산업은행 as
공동보유자), 영풍 (장씨·최씨 both on the 사업보고서 특수관계인 list but filing
separate 5% reports), 대한항공 2026 Q3 임원 현황 ('독립이사' label from the
2026 상법 개정), 소집공고 후보 table with 추천인."""
import datetime as dt
import unittest

from dart_kfa.ownership import blocs, bulk_report, directors, governance, nominations


def table(rows, head):
    h = "<TR>" + "".join(f"<TH>{c}</TH>" for c in head) + "</TR>"
    b = "".join(f"<TR>{''.join(f'<TD>{c}</TD>' for c in r)}</TR>" for r in rows)
    return f"<TABLE><THEAD>{h}</THEAD><TBODY>{b}</TBODY></TABLE>"


HANJIN = (
    "<P>보유목적 경영권 영향</P>"
    "<P>특별관계자 개요</P>"
    + table([["보고자", "조원태", "본인"], ["특별관계자", "한국산업은행", "공동보유자"], ["특별관계자", "조현민", "친족"]],
            ["구분", "성명(명칭)", "보고자와의구체적 관계"])
    + "<P>제2부 1. 보고자 및 특별관계자의 주식등의 종류별 보유내역</P>"
    + table([["보고자", "조원태", "19760101", "3,866,745", "5.79"],
             ["특별관계자", "한국산업은행", "-", "7,064,000", "10.58"],
             ["특별관계자", "조현민", "19830825", "3,839,470", "5.75"]],
            ["관계", "성명(명칭)", "생년월일", "주식등의 수", "비율"])
    + "<P>보유주식등에 관한 계약</P>"
    + table([["조원태", "1,000,000", "OO은행", "담보계약", "1.50"]], ["성명(명칭)", "주식등의 수", "계약상대방", "계약의 종류", "비율"])
)


def report(reporter, rcp, ratio, purpose, holders):
    """A 대량보유 보고 body with the given holders [(name, shares, pct, relation)]."""
    return (f"<P>보유목적 {purpose}</P><P>특별관계자 개요</P>"
            + table([["", n, rel] for n, _, _, rel in holders], ["구분", "성명(명칭)", "보고자와의구체적 관계"])
            + "<P>제2부 1. 주식등의 종류별 보유내역</P>"
            + table([["보고자" if i == 0 else "특별관계자", n, "-", f"{s:,}", f"{p:.2f}"] for i, (n, s, p, _) in enumerate(holders)],
                    ["관계", "성명(명칭)", "생년월일", "주식등의 수", "비율"]))


class BulkReport(unittest.TestCase):
    def test_joint_holder_and_pledge(self):
        r = bulk_report(HANJIN)
        self.assertEqual(r["purpose"], "경영권 영향")
        by = {h["name"]: h for h in r["holders"]}
        self.assertTrue(by["한국산업은행"]["joint"])                 # '공동보유자' is how a 우군 is filed
        self.assertFalse(by["조현민"]["joint"])
        self.assertAlmostEqual(by["한국산업은행"]["ratio"], 0.1058)
        self.assertEqual(r["contracts"][0]["type"], "담보계약")


class Blocs(unittest.TestCase):
    def test_family_split_is_two_blocs(self):
        # 영풍: 최씨 측 KZ정밀 is a 특수관계인 in the 사업보고서 but files its own 5% report
        hyslr_control = {"largest": "장세준", "total": 0.72, "members": [
            {"name": "장세준", "relation": "최대주주", "ratio": 0.18}, {"name": "영풍개발", "relation": "계열회사", "ratio": 0.17},
            {"name": "KZ정밀", "relation": "계열회사", "ratio": 0.15}]}
        docs = {
            "r1": report("영풍개발", "r1", 56.42, "경영권 영향", [("영풍개발", 3063467, 16.64, "본인"), ("장세준", 3333492, 18.11, "특수관계인")]),
            "r2": report("KZ정밀", "r2", 15.21, "경영권 영향", [("KZ정밀", 2799959, 15.21, "본인")]),
            "r3": report("국민연금공단", "r3", 5.01, "단순투자", [("국민연금공단", 905579, 5.01, "본인")]),
        }
        holders = [{"reporter": "영풍개발", "ratio": 0.5642, "receipt": "r1", "date": "2026-12-03", "form": "일반"},
                   {"reporter": "KZ정밀", "ratio": 0.1521, "receipt": "r2", "date": "2026-07-03", "form": "일반"},
                   {"reporter": "국민연금공단", "ratio": 0.0501, "receipt": "r3", "date": "2026-04-01", "form": "약식"}]
        bulk = {k: bulk_report(v) for k, v in docs.items()}
        out = blocs(hyslr_control, holders, bulk, None, None, [{"name": "장세준", "type": "사내이사"}])
        by = {b["label"]: b for b in out}
        self.assertTrue(by["영풍개발 측"]["control"])
        self.assertEqual(by["영풍개발 측"]["insiders"], ["장세준"])
        self.assertEqual(by["KZ정밀"]["side"], "contest")         # not folded into the 최대주주 bloc
        self.assertEqual(by["국민연금공단"]["side"], "neutral")
        self.assertAlmostEqual(out[-1]["ratio"], 1 - 0.5642 - 0.1521 - 0.0501)
        self.assertEqual(len(by["영풍개발 측"]["parts"]), 2)            # per-holder stakes for the 3% rule

    def test_reports_naming_each_other_merge(self):
        # 고려아연: 영풍 and 한국기업투자홀딩스 each file the joint position
        docs = {
            "a": report("영풍", "a", 41.13, "경영권 영향", [("영풍", 5000000, 25.0, "본인"), ("한국기업투자홀딩스", 3000000, 16.13, "공동보유자")]),
            "b": report("한국기업투자홀딩스", "b", 36.92, "경영권 영향", [("한국기업투자홀딩스", 3000000, 16.13, "본인"), ("영풍", 4200000, 20.79, "공동보유자")]),
        }
        holders = [{"reporter": "영풍", "ratio": 0.4113, "receipt": "a", "date": "2026-05-20", "form": "일반"},
                   {"reporter": "한국기업투자홀딩스", "ratio": 0.3692, "receipt": "b", "date": "2026-05-20", "form": "일반"}]
        out = blocs({"largest": "영풍", "total": 0.33, "members": [{"name": "영풍", "ratio": 0.25}]}, holders,
                    {k: bulk_report(v) for k, v in docs.items()}, None, None)
        self.assertEqual(len(out), 2)                                  # one bloc + the rest
        self.assertAlmostEqual(out[0]["ratio"], 0.4113)               # overlapping reports: the larger, not the sum


class Board(unittest.TestCase):
    def test_independent_director_label(self):
        rows = [{"nm": "조원태", "rgist_exctv_at": "사내이사", "tenure_end_on": "2027년 03월 20일"},
                {"nm": "김석동", "rgist_exctv_at": "독립이사", "tenure_end_on": "2029년 03월 25일"},
                {"nm": "홍길동", "rgist_exctv_at": "미등기", "tenure_end_on": "-"}]
        out = directors(rows, dt.date(2026, 12, 4))
        self.assertEqual([d["name"] for d in out], ["조원태", "김석동"])
        self.assertEqual(out[0]["tenure_end"], "2027-03-20")
        self.assertEqual(out[0]["months_left"], 3.5)        # 106 days

    def test_nominations_and_recommender(self):
        doc = ("<P>제2-1호 의안 : 사내이사 우기홍 선임의 건</P>"
               + table([["우기홍", "1962.01", "사내이사", "해당없음", "계열회사 임원", "이사회"],
                        ["조현욱", "1960.05", "독립이사", "분리선출", "-", "사외이사후보추천위원회 및 이사회"],
                        ["김주주", "1970.01", "독립이사", "해당없음", "-", "주주제안(○○자산운용)"]],
                       ["후보자성명", "생년월일", "사외이사후보자여부", "감사위원회 위원인 이사 분리선출 여부", "최대주주와의 관계", "추천인"]))
        by = {n["name"]: n for n in nominations(doc)}
        self.assertEqual(by["우기홍"]["recommender_kind"], "board")
        self.assertEqual(by["조현욱"]["separate_audit"], "분리선출")
        self.assertEqual(by["김주주"]["recommender_kind"], "shareholder")

    def test_governance_merges_recommender(self):
        g = governance(majorstock=[], bulk_docs={}, hyslr=[], agm=None, voting_shares=None, treasury=None,
                       exctv=[{"nm": "우기홍", "rgist_exctv_at": "사내이사", "tenure_end_on": "2029년 03월 25일"}],
                       agm_doc=table([["우기홍", "이사회"]], ["후보자성명", "추천인"]), total_assets=3e12,
                       today=dt.date(2026, 12, 4))
        self.assertEqual(g["directors"][0]["recommender"], "이사회")
        self.assertTrue(g["large_listed"])


if __name__ == "__main__":
    unittest.main()
