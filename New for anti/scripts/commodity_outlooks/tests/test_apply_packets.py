import copy
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import apply_packets as ap  # noqa: E402

TODAY = date(2027, 2, 1)
DOC = {"as_of": "2026-12-26", "sectors": [{"commodities": ["zinc", "lead", "manganese"]}],
       "reports": [{"id": "ilzsg", "name": "x", "url": "https://www.ilzsg.org/", "cadence_ko": "반기 (4·10월)", "commodities": ["zinc"], "latest": None, "next_release": None},
                   {"id": "wb-cmo", "name": "y", "url": "https://worldbank.org/", "cadence_ko": "반기", "commodities": ["zinc"], "latest": None, "next_release": None}],
       "forecasts": [{"commodity": "zinc", "metric_ko": "아연 수요", "unit": "백만 톤", "report": "ilzsg", "edition": "10월", "published": "2026-10-19",
                      "values": [{"period": "2027", "value": 14.0}], "basis": "reported", "source_url": "https://news.example/", "note_ko": None}]}
PACKET = {"report": "ilzsg", "edition": "1월호", "published": "2027-01-20", "read_on": "2027-01-25", "source_url": "https://www.ilzsg.org/a.pdf", "next_release": "2027-04-20",
          "figures": [{"commodity": "zinc", "metric_ko": "아연 수요", "unit": "백만 톤", "page": 2, "quote": "Demand will rise to 14.2 million tonnes in 2027.",
                       "values": [{"period": "2027", "value": 14.2, "printed": "14.2"}]}]}


def changed(**figure):
    packet = copy.deepcopy(PACKET)
    packet["figures"][0].update(figure)
    return packet


class Packets(unittest.TestCase):
    def test_a_good_packet_replaces_the_row_and_is_stable(self):
        self.assertEqual(ap.problems(PACKET, DOC, TODAY), [])
        new = ap.lay_over(PACKET, DOC)
        self.assertEqual((new["forecasts"][0]["values"], new["forecasts"][0]["basis"]), ([{"period": "2027", "value": 14.2}], "official"))
        self.assertEqual((new["reports"][0]["latest"]["edition"], new["reports"][0]["next_release"], new["as_of"]), ("1월호", "2027-04-20", "2027-01-25"))
        self.assertEqual(ap.lay_over(PACKET, new), new)
        self.assertEqual(DOC["forecasts"][0]["values"][0]["value"], 14.0)

    def test_an_older_packet_changes_no_figure(self):
        old = {**PACKET, "published": "2026-04-20"}
        self.assertEqual(ap.lay_over(old, DOC)["forecasts"], DOC["forecasts"])

    def test_a_secondary_source_stays_reported(self):
        self.assertEqual(ap.lay_over({**PACKET, "source_url": "https://news.example/b"}, DOC)["forecasts"][0]["basis"], "reported")
        self.assertNotEqual(ap.site("https://www.industry.gov.au/a"), ap.site("https://www.agriculture.gov.au/a"))
        self.assertEqual(ap.site("https://publications.opec.org/momr"), ap.site("https://www.opec.org/"))

    def test_what_is_refused(self):
        value = [{"period": "2027", "value": 14.2, "printed": "14.2"}]
        for packet, word in (
            ({**PACKET, "report": "wb-cmo"}, "자동 수집"), ({**PACKET, "report": "nope"}, "목록에 없는"), ({**PACKET, "published": "2027-03-01"}, "published"),
            (changed(quote="Demand will rise to 114.2 million tonnes."), "원문 문장에"), (changed(quote=""), "quote"), (changed(unit="천 톤"), "단위가 다름"),
            (changed(metric_ko="아연 생산"), "지금 없는 지표"), (changed(values=[{**value[0], "value": 14200}]), "convert_ko"),
            (changed(values=[{"period": "2027", "value": 41.2, "printed": "41.2"}], quote="to 41.2 million"), "30%"),
        ):
            self.assertTrue(any(word in line for line in ap.problems(packet, DOC, TODAY)), word)

    def test_new_metric_and_conversion_are_allowed_when_declared(self):
        packet = changed(commodity="manganese", metric_ko="망간 수요", new=True, quote="21,500 kt in 2027", convert_ko="천 톤을 백만 톤으로",
                         values=[{"period": "2027", "value": 21.5, "printed": "21,500"}])
        self.assertEqual(ap.problems(packet, DOC, TODAY), [])
        new = ap.lay_over(packet, DOC)
        self.assertEqual(len(new["forecasts"]), 2)
        self.assertIn("manganese", new["reports"][0]["commodities"])

    def test_todo_lists_due_and_unverified(self):
        self.assertEqual([r["id"] for _, r, _ in ap.todo(DOC, TODAY)], ["ilzsg"])  # not due until April, but only reported
        done = ap.lay_over(PACKET, DOC)
        self.assertEqual(ap.todo(done, TODAY), [])
        self.assertEqual(len(ap.todo(done, date(2027, 4, 20))), 1)

    def test_a_month_is_enough_when_the_publisher_prints_no_day(self):
        self.assertEqual(ap.problems({**PACKET, "published": "2027-01"}, DOC, TODAY), [])
        for wrong in ("2027-03", "2027-13", "2027", None):
            self.assertTrue(ap.problems({**PACKET, "published": wrong}, DOC, TODAY), wrong)

    def test_circulars_with_their_own_calendars_are_due_one_by_one(self):
        zinc = {**DOC["forecasts"][0], "basis": "official", "published": "2027-01-10", "next_release": "2027-02-10"}
        lead = {**zinc, "commodity": "lead", "metric_ko": "납 수요", "published": "2026-01-30", "next_release": "2028-01-29"}
        doc = {**DOC, "forecasts": [zinc, lead]}
        self.assertEqual(ap.todo(doc, TODAY), [])
        self.assertEqual(ap.todo(doc, date(2027, 2, 10))[0][0], "2027-02-10")
        new = ap.lay_over(PACKET, doc)
        self.assertEqual([f["next_release"] for f in new["forecasts"]], ["2027-04-20", "2028-01-29"])
        self.assertEqual((new["reports"][0]["latest"], new["reports"][0]["next_release"]), (None, None))

    def test_an_archived_packet_is_not_compared_with_a_later_issue(self):
        later = ap.lay_over({**changed(values=[{"period": "2027", "value": 30.0, "printed": "30.0"}]), "published": "2027-01-28"}, DOC)
        self.assertEqual(ap.problems(PACKET, later, TODAY), [])


if __name__ == "__main__":
    unittest.main()
