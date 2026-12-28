"""미국 10-K 원본: 부문 표(XBRL 문맥), 운영 지표 표(HTML), 주당 배당금. 모양은 FCX·CAT·MSFT·KO·SCCO·BTU·OXY FY2025 를 따랐다."""
import unittest

from dart_kfa.sec_operating import sec_operating
from dart_kfa.sec_rows import annual_rows, us_dividends
from dart_kfa.sec_segments import labels_from_linkbase, sec_segments

CUR, PRI = ("2025-01-01", "2025-12-31"), ("2024-01-01", "2024-12-31")
SEG, CON, GEO, PRO = ("us-gaap:StatementBusinessSegmentsAxis", "srt:ConsolidationItemsAxis", "srt:StatementGeographicalAxis", "srt:ProductOrServiceAxis")
OP = {CON: "us-gaap:OperatingSegmentsMember"}


def build(rows):
    """rows: [(concept, (start, end), dims, value)]"""
    ctx, fx = [], []
    for i, (concept, (start, end), dims, value) in enumerate(rows):
        m = "".join(f'<xbrldi:explicitMember dimension="{a}">{v}</xbrldi:explicitMember>' for a, v in dims.items())
        ctx.append(f'<context id="c{i}"><entity><segment>{m}</segment></entity><period><startDate>{start}</startDate><endDate>{end}</endDate></period></context>')
        fx.append(f'<us-gaap:{concept} contextRef="c{i}" unitRef="usd" decimals="-6">{value}</us-gaap:{concept}>')
    return ('<xbrl xmlns="http://www.xbrl.org/2003/instance" xmlns:xbrldi="http://xbrl.org/2006/xbrldi" xmlns:us-gaap="http://fasb.org/us-gaap/2025">'
            + "".join(ctx + fx) + "</xbrl>").encode()


def run(rows, **kw):
    r = sec_segments(build(rows), fiscal_year_end="2025-12-31", **kw)
    return {b["kind"]: b for b in r["breakdowns"]} if r else None


M = 1_000_000


class Segments(unittest.TestCase):
    def test_gross_segments_match_the_segment_total_and_carry_profit_and_history(self):
        rows = [("Revenues", CUR, {}, 25915 * M), ("Revenues", CUR, OP, 26035 * M), ("Revenues", CUR, {CON: "us-gaap:IntersegmentEliminationMember"}, -120 * M)]
        for name, rev, op in (("Grasberg", 20000, 3840), ("Rod", 6035, 31)):
            rows += [("Revenues", CUR, {**OP, SEG: f"fcx:{name}Member"}, rev * M), ("OperatingIncomeLoss", CUR, {**OP, SEG: f"fcx:{name}Member"}, op * M),
                     ("Revenues", PRI, {**OP, SEG: f"fcx:{name}Member"}, rev * M // 2)]
        b = run(rows, labels={"RodMember": "Rod and Refining Segment"})["segment"]
        self.assertEqual((b["reconciles"], b["reconciled_against"], b["op_label"]), (True, "segment_total", "영업이익"))
        self.assertEqual([(r["label"], r["op"]) for r in b["rows"]], [("Grasberg", 3840 * M), ("Rod and Refining", 31 * M)])
        self.assertAlmostEqual(b["rows"][0]["revenue_yoy"], 1.0)

    def test_overlapping_cuts_on_one_axis_are_not_added_together(self):
        # 제품/서비스 두 줄과 제품군 네 줄이 같은 축에 있고, 각각 총매출이 된다
        rows = [("Revenues", CUR, {}, 100_000 * M)] + [("Revenues", CUR, {PRO: f"x:{n}Member"}, v * M) for n, v in
                (("Product", 37_013), ("ServiceOther", 62_987), ("Cloud", 41_120), ("Office", 30_703), ("Games", 18_902), ("Ads", 9_275))]
        b = run(rows)["product"]
        self.assertTrue(b["reconciles"])
        self.assertEqual({r["label"] for r in b["rows"]}, {"Cloud", "Office", "Games", "Ads"})

    def test_reconciling_subtotals_are_not_double_counted(self):
        # KO: 조정 항목 축에 부문 합계(4880)·본사(14)·제거(-100)가 함께 있다
        rows = [("Revenues", CUR, {}, 4794 * M)] + [("Revenues", CUR, {CON: f"us-gaap:{n}Member"}, v * M) for n, v in
                (("MaterialReconcilingItems", 4880), ("CorporateNonSegment", 14), ("ConsolidationEliminations", -100))]
        rows += [("Revenues", CUR, {**OP, SEG: f"ko:{n}Member"}, v * M) for n, v in (("NorthAmerica", 3100), ("Bottling", 1780))]
        self.assertTrue(run(rows)["segment"]["reconciles"])

    def test_incomplete_table_is_flagged_not_scaled(self):
        rows = [("Revenues", CUR, {}, 1000 * M), ("Revenues", CUR, {GEO: "country:US"}, 400 * M), ("Revenues", CUR, {GEO: "country:KR"}, 100 * M)]
        b = run(rows)["geography"]
        self.assertFalse(b["reconciles"])
        self.assertEqual((b["sum_revenue"], b["rows"][0]["country"]), (500 * M, "US"))

    def test_conflicting_values_are_left_out_but_a_rounded_repeat_is_not(self):
        rows = [("Revenues", CUR, {}, 1000 * M), ("Revenues", CUR, {SEG: "x:AMember"}, 600 * M), ("Revenues", CUR, {SEG: "x:BMember"}, 400 * M),
                ("OperatingIncomeLoss", CUR, {SEG: "x:AMember"}, 61 * M), ("OperatingIncomeLoss", CUR, {SEG: "x:AMember"}, 60_800_000),
                ("OperatingIncomeLoss", CUR, {SEG: "x:BMember"}, 40 * M), ("OperatingIncomeLoss", CUR, {SEG: "x:CMember"}, 1 * M)]
        self.assertEqual([r["op"] for r in run(rows)["segment"]["rows"]], [60_800_000, 40 * M])
        rows[4] = ("OperatingIncomeLoss", CUR, {SEG: "x:AMember"}, 90 * M)
        self.assertFalse(run(rows)["segment"]["has_operating_income"])      # 남는 손익이 한 부문뿐이면 표에 붙이지 않는다

    def test_customer_share_needs_a_revenue_benchmark(self):
        ax = lambda bench, who, **k: {"us-gaap:ConcentrationRiskByBenchmarkAxis": f"us-gaap:{bench}Member", "srt:MajorCustomersAxis": f"x:{who}Member",  # noqa: E731
                                      "us-gaap:ConcentrationRiskByTypeAxis": "us-gaap:CustomerConcentrationRiskMember", **k}
        rows = [("Revenues", CUR, {}, 1000 * M), ("ConcentrationRiskPercentage1", CUR, ax("SalesRevenueNet", "CustomerTwo", **{SEG: "x:AMember"}), "0.14"),
                ("ConcentrationRiskPercentage1", CUR, ax("AccountsReceivable", "CustomerThree"), "0.30"), ("ConcentrationRiskPercentage1", PRI, ax("SalesRevenueNet", "CustomerOld"), "0.20"),
                ("Revenues", CUR, {SEG: "us-gaap:ReportableSegmentAggregationBeforeOtherOperatingSegmentMember"}, 990 * M), ("Revenues", CUR, {SEG: "us-gaap:AllOtherSegmentsMember"}, 10 * M)]
        r = sec_segments(build(rows), fiscal_year_end="2025-12-31")
        self.assertEqual([(c["name"], c["share"]) for c in r["major_customers"]], [("Customer Two", 0.14)])
        self.assertEqual(r["breakdowns"], [])           # 소계 멤버만 있는 부문 표는 표로 보지 않는다

    def test_labels_read_from_linkbase(self):
        text = ('<link:label id="l1" xlink:label="lab_fcx_CerroVerdeMember" xlink:role="http://www.xbrl.org/2003/role/label" xml:lang="en-US">Cerro Verde &amp;amp; Co [Member]</link:label>'
                '<link:label xlink:label="lab_fcx_CerroVerdeMember" xlink:role="http://www.xbrl.org/2003/role/documentation">long text</link:label>')
        self.assertEqual(labels_from_linkbase(text), {"CerroVerdeMember": "Cerro Verde & Co"})


def table(*rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"


class Operating(unittest.TestCase):
    def test_year_table_keeps_section_unit_and_skips_footnote_marks(self):
        html = table(["Years Ended December 31,"], ["", "2025", "", "2024"], ["Copper (millions of recoverable pounds)"], ["Production", "3,383", "", "4,214"],
                     ["Average realized price per pound", "$", "4.75", "$", "4.21"], ["Unit net cash (credits) costs per pound<sup>a</sup>", "(0.55)", "b", "1.56"])
        r = {x["category"]: x for x in sec_operating(html, "us_mining", 2025)["rows"]}
        self.assertEqual(r["volume"]["values"], {"2025": 3383.0, "2024": 4214.0})
        self.assertEqual((r["price"]["unit"], r["price"]["section"]), ("per pound", "Copper (millions of recoverable pounds)"))
        self.assertEqual(r["unit_cost"]["values"], {"2025": -0.55, "2024": 1.56})

    def test_sales_without_a_unit_is_not_a_volume(self):
        self.assertIsNone(sec_operating(table(["2025", "2024"], ["Sales", "100", "90"], ["Production", "5", "4"]), "us_mining", 2025))

    def test_other_years_and_repeated_year_runs_are_skipped(self):
        rows = [["Tons sold (millions)", "1", "2", "3", "4"], ["Tons produced (millions)", "1", "2", "3", "4"]]
        self.assertIsNone(sec_operating(table(["2025", "2024", "2025", "2024"], *rows), "us_mining", 2025))
        self.assertIsNone(sec_operating(table(["2023", "2022"], *rows), "us_mining", 2025))

    def test_segment_columns(self):
        html = table(["Year Ended December 31, 2025"], ["Seaborne Thermal", "Powder River Basin"], ["Tons sold", "15.4", "84.5"],
                     ["Revenue per Ton", "$", "58.97", "$", "13.64"], ["Costs per Ton", "44.55", "11.56"])
        s = sec_operating(html, "us_mining", 2025)["by_segment"]
        self.assertEqual((s["columns"][1], s["rows"][1]["values"]), ("Powder River Basin", [58.97, 13.64]))

    def test_industries_without_a_checked_pattern_return_nothing(self):
        self.assertIsNone(sec_operating(table(["2025", "2024"], ["Average realized price", "1", "2"]), "us_energy", 2025))


def fact(val, start, end, form="10-K", filed="2026-02-13"):
    return {"val": val, "start": start, "end": end, "form": form, "filed": filed}


class Dividends(unittest.TestCase):
    ENDS = ["2023-12-31", "2024-12-31", "2025-12-31"]

    def facts(self, dps=(), paid=(), shares=()):
        g = {}
        if dps:
            g["CommonStockDividendsPerShareDeclared"] = {"units": {"USD/shares": list(dps)}}
        if paid:
            g["PaymentsOfDividends"] = {"units": {"USD": list(paid)}}
        return {"facts": {"us-gaap": g, "dei": {"EntityCommonStockSharesOutstanding": {"units": {"shares": list(shares)}}}}}

    def test_quarter_is_not_a_year_and_newest_restatement_wins(self):
        d = us_dividends(self.facts([fact(0.15, "2025-10-01", "2025-12-31"), fact(0.6, *CUR), fact(0.3, *PRI, filed="2025-02-20"), fact(0.225, *PRI)]), self.ENDS)
        self.assertEqual((d["dps_common"], d["status"], d["none_paid"]), ({"2024": 0.225, "2025": 0.6}, "reported", False))

    def test_none_paid_and_paid_without_a_per_share_tag(self):
        self.assertTrue(us_dividends(self.facts(), self.ENDS)["none_paid"])
        d = us_dividends(self.facts(paid=[fact(5e9, *CUR)]), self.ENDS)
        self.assertEqual((d["status"], d["none_paid"]), ("dps_not_tagged", False))

    def test_share_count_jump_after_the_report_is_flagged(self):
        sh = [{"val": 100, "end": "2026-01-31", "form": "10-K", "filed": "2026-02-13"}, {"val": 1000, "end": "2026-10-31", "form": "10-Q", "filed": "2026-11-05"}]
        self.assertEqual(us_dividends(self.facts([fact(1, *CUR)], shares=sh), self.ENDS)["split_after_fy"], {"ratio": 10.0, "as_of": "2026-10-31"})


class ParentIncome(unittest.TestCase):
    def rows(self, **tags):
        g = {"Revenues": {"units": {"USD": [fact(100, *CUR)]}}, **{k: {"units": {"USD": [fact(v, *CUR)]}} for k, v in tags.items()}}
        r = annual_rows({"facts": {"us-gaap": g}}, ["2025-12-31"])[2025]
        return next((x["thstrm_amount"] for x in r if x["account_id"] == "ifrs-full_ProfitLossAttributableToOwnersOfParent"), None)

    def test_minority_share_is_taken_out_when_net_income_is_not_tagged(self):
        self.assertEqual(self.rows(ProfitLoss=4152, NetIncomeLossAttributableToNoncontrollingInterest=1948), "2204")
        self.assertEqual(self.rows(NetIncomeLossAvailableToCommonStockholdersBasic=984), "984")
        self.assertEqual(self.rows(NetIncomeLoss=50, ProfitLoss=60, NetIncomeLossAttributableToNoncontrollingInterest=9), "50")


if __name__ == "__main__":
    unittest.main()
