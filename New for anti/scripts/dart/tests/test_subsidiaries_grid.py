"""자회사 요약재무 · 기업집단 · 분기 격자 · 종류×만기 · 빈 카드 계산 · F&B 키트.

Fixtures copy the shapes of real filings: 한일홀딩스 FY2025 (companies as rows,
'(1) 당기말 / (2) 전기말'), 삼립 FY2025 (companies as columns, separate
재무상태 / 경영성과 tables, unit row inside the table, no <당기말> label in
document.xml), and the IX. 계열회사 summary/detail tables."""
import unittest

from dart_kfa.card_fill import card_fill
from dart_kfa.investor_metrics import industry_metrics
from dart_kfa.liquidity import debt_matrix
from dart_kfa.quarterly import quarter_grid
from dart_kfa.subsidiaries import group_from_report, subsidiaries


def table(rows, head=None):
    h = "".join(f"<TR>{''.join(f'<TH>{c}</TH>' for c in r)}</TR>" for r in (head or []))
    b = "".join(f"<TR>{''.join(f'<TD>{c}</TD>' for c in r)}</TR>" for r in rows)
    return f"<TABLE><THEAD>{h}</THEAD><TBODY>{b}</TBODY></TABLE>"


HANIL = (
    "<P>나. 종속기업 현황 당기말 및 전기말 현재 회사의 연결대상 종속기업의 현황은 다음과 같습니다.</P>"
    + table([["한일시멘트㈜ (주1)", "59.8", "59.8", "63.5", "63.5", "대한민국", "12월", "시멘트, 레미콘, 레미탈 제조 및 판매"],
             ["㈜서울랜드 (주2)", "65.8", "65.8", "85.7", "85.7", "대한민국", "12월", "위탁서비스업"]],
            head=[["회사명", "당기말", "전기말", "소재지", "결산월", "업종"],
                  ["소유지분율 (%)", "유효지분율 (%)", "소유지분율 (%)", "유효지분율 (%)"]])
    + "<P>다. 주요 종속기업의 요약 재무정보</P><P>당기말 및 전기말 현재 연결대상 종속기업의 요약재무현황은 다음과 같습니다 (단위:천원).</P>"
    + "<P>(1) 당기말</P>"
    + table([["한일시멘트㈜", "3,000,727,597", "1,112,079,739", "1,888,647,858", "1,011,095,774", "85,745,811", "108,269,821"],
             ["㈜서울랜드", "68,767,936", "32,809,679", "35,958,257", "42,641,089", "(11,118,765)", "(10,376,900)"],
             ["㈜)크래머리", "1", "1", "1", "2,188,573", "(578,213)", "(578,213)"]],
            head=[["기업명", "당기말", "당기"], ["자산", "부채", "자본", "매출", "당기순손익", "총포괄손익"]])
    + "<P>(2) 전기말</P>"
    + table([["한일시멘트㈜", "2,148,279,541", "600,114,473", "1,548,165,068", "1,150,103,613", "133,401,560", "131,925,135"],
             ["㈜서울랜드", "88,084,202", "41,655,714", "46,428,488", "59,155,480", "(7,049,737)", "(7,782,645)"]],
            head=[["기업명", "전기말", "전기"], ["자산", "부채", "자본", "매출", "당기순손익", "총포괄손익"]])
)

SAMLIP = (
    "<P>(3) 종속기업의 요약 재무정보 1) 당기말 및 전기말 현재 연결대상 종속기업의 요약 재무상태는 다음과 같습니다.</P>"
    + table([["(단위: 천원)"], ["구 분", "㈜SPC GFS", "SAMLIP SINGAPORE"], ["자산 계", "408,900,800", "690,569"],
             ["부채 계", "349,288,620", "807,245"], ["자본 계", "59,612,180", "(116,676)"]])
    + table([["(단위: 천원)"], ["구 분", "㈜SPC GFS", "SAMLIP SINGAPORE"], ["자산 계", "358,667,529", "1,290,599"]])
    + "<P>2) 당기 및 전기 중 연결대상 종속기업의 요약 경영성과는 다음과 같습니다.</P>"
    + table([["(단위: 천원)"], ["구 분", "㈜SPC GFS", "SAMLIP SINGAPORE"], ["매출액", "2,024,951,097", "182,308"],
             ["당기순이익(손실)", "3,147,023", "(477,779)"]])
    + table([["(단위: 천원)"], ["구 분", "㈜SPC GFS", "SAMLIP SINGAPORE"], ["매출액", "1,965,592,429", "2,139,452"],
             ["당기순이익(손실)", "8,828,060", "(1,966,857)"]])
)

GROUP = (
    "<P>IX. 계열회사 등에 관한 사항 계열회사 현황(요약) (단위 : 사)</P>"
    + table([["상장", "비상장", "계"], ["SPC그룹", "1", "71", "72"]], head=[["기업집단의 명칭", "계열회사의 수"]])
    + "<P>상세표-2. 계열회사 현황(상세)</P>"
    + table([["상장", "1", "(주)SPC삼립", "110111-0090516"], ["-", "-"], ["비상장", "71", "비알코리아(주)", "131111-0005693"],
             ["(주)파리크라상", "110111-0508311"], ["Paris Baguette USA", "-"]],
            head=[["상장여부", "회사수", "기업명", "법인등록번호"]])
)


class Subsidiaries(unittest.TestCase):
    def test_companies_as_rows_with_prior_and_ownership(self):
        res = subsidiaries(HANIL, period_end="2025-12-31", consolidated_revenue=2_317e9)
        by = {r["name"]: r for r in res["rows"]}
        self.assertEqual(by["한일시멘트"]["revenue"], 1_011_095_774e3)
        self.assertEqual(by["한일시멘트"]["revenue_prior"], 1_150_103_613e3)
        self.assertAlmostEqual(by["서울랜드"]["ownership"], 0.658)
        self.assertEqual(by["서울랜드"]["business"], "위탁서비스업")
        self.assertEqual(by["서울랜드"]["net_income"], -11_118_765e3)
        self.assertIn("크래머리", by)                       # filer typo "㈜)크래머리"
        self.assertEqual(res["rows"][0]["name"], "한일시멘트")  # sorted by revenue

    def test_companies_as_columns_unlabelled_prior_tables(self):
        res = subsidiaries(SAMLIP, period_end="2025-12-31")
        gfs = next(r for r in res["rows"] if r["name"] == "SPC GFS")
        self.assertEqual(gfs["assets"], 408_900_800e3)        # 당기말, not the following 전기말 table
        self.assertEqual(gfs["revenue"], 2_024_951_097e3)
        self.assertEqual(gfs["revenue_prior"], 1_965_592_429e3)

    def test_group(self):
        g = group_from_report(GROUP)
        self.assertEqual((g["name"], g["listed"], g["unlisted"]), ("SPC그룹", 1, 71))
        self.assertEqual([m["name"] for m in g["members"]], ["SPC삼립", "비알코리아", "파리크라상", "Paris Baguette USA"])
        self.assertTrue(g["members"][0]["listed"])
        self.assertFalse(g["members"][2]["listed"])


def r(sj, aid, th, fr=None, nm="", add=None, fq=None, fadd=None):
    return {"sj_div": sj, "account_id": aid, "account_nm": nm, "thstrm_amount": th, "frmtrm_amount": fr,
            "thstrm_add_amount": add, "frmtrm_q_amount": fq, "frmtrm_add_amount": fadd}


class Grid(unittest.TestCase):
    def test_q4_is_fy_minus_q3_ytd_and_prior_year_from_comparatives(self):
        rev = "ifrs-full_Revenue"
        reports = {
            2025: {"Q1": [r("IS", rev, "100", fq="90")], "H1": [r("IS", rev, "110", fq="95")],
                   "Q3": [r("IS", rev, "120", add="330", fq="99")], "FY": [r("IS", rev, "460")]},
        }
        g = quarter_grid(reports)
        self.assertEqual(g["quarters"]["revenue"]["2025"], [100, 110, 120, 130])
        self.assertEqual(g["quarters"]["revenue"]["2024"], [90, 95, 99, None])   # no 2024 FY -> no Q4
        self.assertEqual(g["years"][-1], "2025")


class Matrix(unittest.TestCase):
    def test_type_by_maturity(self):
        rows = [r("BS", "ifrs-full_ShorttermBorrowings", "100", nm="단기차입금"),
                r("BS", "ifrs-full_LongtermBorrowings", "300", nm="장기차입금"),
                r("BS", "ifrs-full_CurrentLeaseLiabilities", "10", nm="유동리스부채"),
                r("BS", "ifrs-full_NoncurrentLeaseLiabilities", "30", nm="비유동리스부채")]
        m = debt_matrix(rows, {"borrowings": {"buckets": [{"bucket": "~3개월", "value": 60}], "partial": False}})
        by = {x["class"]: x for x in m["rows"]}
        self.assertEqual((by["borrowings"]["within_1y"], by["borrowings"]["beyond_1y"]), (100, 300))
        self.assertEqual(by["lease"]["within_1y"], 10)
        self.assertEqual(by["borrowings"]["buckets"][0]["value"], 60)
        self.assertEqual((m["within_1y"], m["total"]), (110, 440))


class Fill(unittest.TestCase):
    def test_fills_only_empty_cards(self):
        rows = [r("BS", "ifrs-full_ShorttermBorrowings", "100", nm="단기차입금"),
                r("BS", "ifrs-full_CashAndCashEquivalents", "50", nm="현금및현금성자산"),
                r("CF", "ifrs-full_InterestPaidClassifiedAsOperatingActivities", "-10", nm="이자의 지급"),
                r("IS", "ifrs-full_Revenue", "1000", nm="매출액")]
        cards = {"operating_income": {"value": 80}, "cfo": {"value": 120}, "ebitda": {"value": 130},
                 "debt_due_within_1y": {"value": None}, "dscr": {"value": None}, "ebit": {"value": 75}}
        out = card_fill(cards, rows)
        self.assertEqual(out["debt_due_within_1y"]["value"], 100)
        self.assertAlmostEqual(out["dscr"]["value"], (120 + 10) / (10 + 100))
        self.assertNotIn("ebit", out)                       # the engine's value stands
        self.assertEqual(out["maintenance_capex"]["value"], 50)   # D&A = EBITDA − 영업이익
        self.assertTrue(all(v["basis"] == "computed" for v in out.values()))


class FoodKit(unittest.TestCase):
    def test_food_beverage_metrics(self):
        series = {"years": [2025], "values": {2025: {"revenue": 1000, "op": 50, "gross_profit": 300, "sga": -250,
                                                     "inventory": 80, "cf_dep_amort_total": 40, "capex_ppe": -30}}}
        ind = industry_metrics(series, 2025, "food_beverage")
        h = ind["history"]["2025"]
        self.assertAlmostEqual(h["gross_margin"], 0.3)
        self.assertAlmostEqual(h["sga_ratio"], 0.25)
        self.assertAlmostEqual(h["ebitda_margin"], 0.09)
        self.assertAlmostEqual(h["dio"], 80 / 700 * 365)


if __name__ == "__main__":
    unittest.main()
