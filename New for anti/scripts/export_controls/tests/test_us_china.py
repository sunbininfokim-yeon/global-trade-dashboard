"""The 미국 vs 중국 card: every entry has a government original, dates hold."""

from __future__ import annotations

import copy
import json
import unittest

from export_controls.catalogue import DIRECTORY, load as load_catalogue
from export_controls.validate import validate_us_china


class UsChinaTest(unittest.TestCase):
    def setUp(self):
        self.body = json.loads((DIRECTORY / "us_china.json").read_text(encoding="utf-8"))
        self.ids = {row["id"] for row in load_catalogue()["controls"]}

    def test_committed_file_is_valid(self):
        self.assertEqual(validate_us_china(self.body, self.ids), [])

    def test_current_suspensions_carry_their_end_dates(self):
        until = {t["id"]: t["until"] for t in self.body["truces"]}
        # From the originals read on 2026-12-26: 2026年第58号 and 第59号.
        self.assertEqual(until["cn-expansion-suspended"], "2027-01-10")
        self.assertEqual(until["cn-46-para2-suspended"], "2027-01-27")

    def test_news_host_is_refused(self):
        body = copy.deepcopy(self.body)
        body["events"][0]["sources"] = [{"label": "보도", "url": "https://www.reuters.com/x"}]
        self.assertTrue(any("not a government host" in e for e in validate_us_china(body, self.ids)))

    def test_answer_cannot_precede_the_measure(self):
        body = copy.deepcopy(self.body)
        first, last = body["events"][0], body["events"][-1]
        first["responds_to"] = [last["id"]]
        self.assertTrue(any("later event" in e for e in validate_us_china(body, self.ids)))

    def test_open_ended_truce_needs_its_wording(self):
        body = copy.deepcopy(self.body)
        t = next(t for t in body["truces"] if t["until"] is None)
        t.pop("until_ko")
        self.assertTrue(any("until_ko" in e for e in validate_us_china(body, self.ids)))

    def test_checked_entry_needs_a_date(self):
        body = copy.deepcopy(self.body)
        e = next(e for e in body["events"] if e["verification"] == "primary_text_checked")
        e.pop("checked_on")
        self.assertTrue(any("checked_on" in x for x in validate_us_china(body, self.ids)))


if __name__ == "__main__":
    unittest.main()
