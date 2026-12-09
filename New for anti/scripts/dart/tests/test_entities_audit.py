"""종속·관계기업 표 내용 인식 엔진(entities) · 감사보고서 재무제표(audit_fs).

Fixtures copy real filing shapes: ㈜LG FY2025 (요약재무현황 inside the
종속기업투자 table, '(당기) (단위: 백만원)' 관계기업 손익 table), 하이트진로홀딩스
('당기매출액 / 전기매출액' headers), 동원산업 (비지배지분율 table listing the
outside share), 아모레퍼시픽홀딩스 ('투자회사 | 피투자회사'), 효성 (지분율 as a
fraction), 하이트진로 영업부문 table, 에스피씨㈜ / 하이트진로음료 감사보고서."""
import unittest

from dart_kfa.audit_fs import statements
from dart_kfa.entities import entities


def table(rows, head=None):
    h = "".join(f"<TR>{''.join(f'<TH>{c}</TH>' for c in r)}</TR>" for r in (head or []))
    b = "".join(f"<TR>{''.join(f'<TD>{c}</TD>' for c in r)}</TR>" for r in rows)
    return f"<TABLE><THEAD>{h}</THEAD><TBODY>{b}</TBODY></TABLE>"


LG = (
    "<P>연결실체가 보유한 종속기업투자의 내역은 다음과 같습니다. (단위: 백만원)</P>"
    + table([["(주)디앤오", "대한민국", "부동산 임대업 등", "12월 31일", "100.00%", "100.00%", "1,603,884", "176,840", "227,023", "102,002"],
             ["(주)엘지씨엔에스", "대한민국", "IT서비스", "12월 31일", "45.00%", "45.00%", "5,000,000", "2,500,000", "5,449,300", "400,000"]],
            head=[["종속기업명", "소재지", "주요영업활동", "결산일", "연결실체가 보유한지분율(%)", "요약재무현황(*1)"],
                  ["당기말", "전기말", "자산총계", "부채총계", "매출", "당기순손익"]])
    + "<P>13. 관계기업투자 (1) 관계기업투자의 현황 (단위: 백만원)</P>"
    + table([["(주)엘지화학", "대한민국", "30.06", "31.50", "9,000,000"], ["엘지전자(주)", "대한민국", "33.67", "31.90", "7,000,000"]],
            head=[["회사명", "소재지", "지분율(%)", "유효지분율(%)", "장부금액"]])
    + "<P>관계기업의 손익항목은 다음과 같습니다. (당기) (단위: 백만원)</P>"
    + table([["(주)엘지화학", "45,932,167", "1,180,900", "15,998", "(700,819)"],
             ["엘지전자(주)", "89,200,882", "2,478,392", "608,466", "2,062,280"]],
            head=[["법인명", "매출", "영업손익", "법인세비용", "총포괄손익"]])
    + "<P>(전기) (단위: 백만원)</P>"
    + table([["(주)엘지화학", "48,699,754", "874,927", "52,755", "3,949,180"],
             ["엘지전자(주)", "87,728,182", "3,419,675", "462,520", "2,067,679"]],
            head=[["법인명", "매출", "영업손익", "법인세비용", "총포괄손익"]])
)


class Entities(unittest.TestCase):
    def test_lg_combined_table_and_associates(self):
        res = entities(LG, period_end="2025-12-31")
        by = {r["name"]: r for r in res["rows"]}
        self.assertEqual(by["디앤오"]["kind"], "subsidiary")
        self.assertEqual(by["디앤오"]["revenue"], 227_023e6)          # right-aligned 요약재무 columns
        self.assertAlmostEqual(by["엘지씨엔에스"]["ownership"], 0.45)
        self.assertEqual(by["엘지전자"]["kind"], "associate")
        self.assertEqual(by["엘지전자"]["revenue"], 89_200_882e6)
        self.assertEqual(by["엘지전자"]["revenue_prior"], 87_728_182e6)  # '(전기) (단위: ...)' label
        self.assertAlmostEqual(by["엘지전자"]["revenue_look_through"], 89_200_882e6 * 0.3367)
        self.assertIsNone(by["엘지전자"]["to_consolidated_revenue"])     # 관계기업 is not in 연결 매출

    def test_prefixed_headers_name_the_period(self):
        doc = (
            "<P>1-1 종속기업 현황</P>" + table([["하이트진로(주)", "48.10", "주류"]], head=[["종속기업명", "지분율", "업종"]])
            + "<P>1-4 종속기업의 별도재무제표에 의한 재무현황 (단위: 원)</P>"
            + table([["하이트진로(주)", "3,033", "1,924", "1,108", "2,240", "48", "50"]],
                    head=[["종속기업명", "자산", "부채", "자본", "당기매출액", "당기손익", "총포괄손익"]])
            + "<P>(단위: 원)</P>"
            + table([["하이트진로(주)", "3,188", "2,081", "1,106", "2,329", "95", "84"]],
                    head=[["종속기업명", "자산", "부채", "자본", "전기매출액", "전기손익", "총포괄손익"]]))
        row = entities(doc, period_end="2025-12-31")["rows"][0]
        self.assertEqual((row["revenue"], row["net_income"], row["revenue_prior"]), (2240, 48, 2329))

    def test_outside_share_and_investor_column_and_fraction(self):
        doc = (
            "<P>종속기업 현황</P>"
            + table([["아모레퍼시픽홀딩스", "아모레퍼시픽", "화장품", "38.1", "12월"], ["코스알엑스", "화장품", "90.3", "12월"]],
                    head=[["투자회사", "피투자회사", "업 종", "지분율(%)", "결산일"]])
            + "<P>비지배지분이 중요한 종속기업</P>"
            + table([["아모레퍼시픽", "61.9", "1,000"]], head=[["종속기업", "비지배지분율", "비지배지분"]])
            + "<P>종속기업 현황</P>"
            + table([["효성굿스프링스 주식회사", "1.0000", "한국"], ["효성티앤에스 주식회사", "0.5402", "한국"]],
                    head=[["회사명", "지분율", "설립국가"]])
            + "<P>주요 종속기업의 요약재무정보 (단위: 백만원)</P>"
            + table([["아모레퍼시픽", "5,000", "1,000", "4,000", "2,653", "100"],
                     ["효성굿스프링스", "300", "100", "200", "230", "10"]],
                    head=[["회사명", "자산", "부채", "자본", "매출액", "당기순이익"]]))
        by = {r["name"]: r for r in entities(doc, period_end="2025-12-31")["rows"]}
        self.assertAlmostEqual(by["아모레퍼시픽"]["ownership"], 0.381)     # not the 61.9% outside share
        self.assertAlmostEqual(by["효성굿스프링스"]["ownership"], 1.0)

    def test_segment_table_is_not_an_investee_table(self):
        doc = ("<P>연결기업의 영업부문은 맥주사업, 소주사업으로 구성되어 있으며 종속기업 포함 부문별 주요 재무정보는 다음과 같습니다. (단위 : 천원)</P>"
               + table([["매출", "1,522", "758", "2,280"], ["영업이익", "100", "50", "150"], ["자산", "9", "8", "17"]],
                       head=[["구분", "소주", "맥주", "합계"]]))
        self.assertIsNone(entities(doc, period_end="2025-12-31"))


KGAAP = (
    "<P>제 29(당) 기 2025년 12월 31일 현재 제 28(전) 기 2024년 12월 31일 현재 일반기업회계기준</P>"
    "<P>재 무 상 태 표 (단위 : 원)</P>"
    + table([["유동자산", "8,059", "", "6,990", ""], ["자산총계", "", "40,240", "", "51,830"],
             ["부채총계", "", "42,050", "", "42,470"], ["자본총계", "", "(1,810)", "", "9,360"]],
            head=[["과 목", "제 29(당) 기", "제 28(전) 기"]])
    + "<P>손 익 계 산 서 (단위 : 원)</P>"
    + table([["Ⅰ. 매출액(주석15)", "67,690", "68,183"], ["Ⅴ. 영업이익", "898", "512"],
             ["Ⅹ. 당기순손실", "11,253", "12,382"]], head=[["과 목", "제 29(당) 기", "제 28(전) 기"]])
)

IFRS_NOTES = (
    "<P>한국채택국제회계기준 2025년 12월 31일로 종료하는 보고기간</P><P>포괄손익계산서 (단위: 원)</P>"
    + table([["I.매출액", "21,27,32", "153,756", "153,889"], ["영업이익", "", "5,490", "6,000"],
             ["당기순이익", "", "5,970", "5,000"]], head=[["과 목", "주 석", "제 20(당) 기", "제 19(전) 기"]])
    + "<P>재무상태표 (단위: 원)</P>"
    + table([["유동자산", "4", "40,000", "35,000"], ["자산총계", "5", "90,000", "80,000"],
             ["부채총계", "", "30,000", "25,000"], ["자본총계", "", "60,000", "55,000"]],
            head=[["과 목", "주석", "당기말", "전기말"]])
)


class AuditStatements(unittest.TestCase):
    def test_kgaap_loss_label_and_split_columns(self):
        r = statements(KGAAP)
        self.assertEqual(r["gaap"], "K-GAAP")
        self.assertEqual(r["period_end"], "2025-12-31")
        self.assertEqual(r["current"]["net_income"], -11_253)        # '당기순손실' printed positive
        self.assertEqual(r["current"]["assets"], 40_240)             # total sits in the right sub-column
        self.assertEqual(r["prior"]["equity"], 9_360)
        self.assertEqual(r["current"]["revenue"], 67_690)

    def test_note_column_is_not_an_amount(self):
        r = statements(IFRS_NOTES)
        self.assertEqual(r["current"]["revenue"], 153_756)           # not 212,732 from '21,27,32'
        self.assertEqual(r["prior"]["revenue"], 153_889)
        self.assertEqual(r["current"]["assets"], 90_000)
        self.assertEqual(r["gaap"], "K-IFRS")

    def test_cover_date_wins_over_a_note_and_costs_are_magnitudes(self):
        # 신송산업 FY2025: K-IFRS costs in parentheses, and an IFRS 18 note naming
        # '2026년 12월 31일로 종료되는 회계연도의 비교정보'
        doc = ("<P>제 19(당) 기 2025년 12월 31일 현재 제 18(전) 기 2024년 12월 31일 현재 한국채택국제회계기준</P>"
               "<P>재무상태표 (단위: 원)</P>"
               + table([["자산총계", "63,165", "65,115"], ["부채총계", "26,708", "29,154"], ["자본총계", "36,456", "35,961"]],
                       head=[["과 목", "당기말", "전기말"]])
               + "<P>제 19(당) 기 2025년 01월 01일부터 2025년 12월 31일까지</P><P>포괄손익계산서 (단위: 원)</P>"
               + table([["매출액", "23,135", "23,257"], ["매출원가", "(14,578)", "(16,933)"], ["매출총이익", "8,557", "6,323"],
                        ["판매비와관리비", "(2,721)", "(2,443)"], ["영업이익", "5,835", "3,880"], ["당기순이익", "561", "2,651"]],
                       head=[["과 목", "당기", "전기"]])
               + "<P>기준서의 소급작성 요구에 따라, 2026년 12월 31일로 종료되는 회계연도의 비교정보는 재작성됩니다.</P>")
        r = statements(doc)
        self.assertEqual(r["period_end"], "2025-12-31")
        self.assertEqual((r["current"]["cogs"], r["current"]["sga"]), (14_578, 2_721))
        self.assertEqual(r["current"]["revenue"] - r["current"]["cogs"], r["current"]["gross_profit"])


if __name__ == "__main__":
    unittest.main()
