import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import measures as M  # noqa: E402


def item(title, iso="IDN", id_="x", commodity="thermal_coal"):
    return {"id": id_, "title": {"original": title}, "commodities": [commodity], "countries": [iso],
            "source_id": "s", "url": "https://example.org/a", "published_at": "2026-12-01T00:00:00+00:00"}


class Catalogue(unittest.TestCase):
    def setUp(self):
        self.doc = M.load("thermal_coal")

    def reviewed(self):
        doc = copy.deepcopy(self.doc)
        doc["measures"][0].update(status="in_force", last_verified="2026-12-23",
                                  sources=[{"label": "a", "url": "https://example.org", "basis": "official"}])
        return doc, doc["measures"][0]

    def test_catalogue_is_valid(self):
        self.assertEqual(M.check(self.doc, "thermal_coal"), [])

    def test_reviewed_measure_needs_source_and_date(self):
        doc, m = self.reviewed()
        self.assertEqual(M.check(doc, "thermal_coal"), [])
        m["sources"], m["last_verified"] = [], None
        text = "\n".join(M.check(doc, "thermal_coal"))
        self.assertIn("needs an official source", text)
        self.assertIn("needs last_verified", text)

    def test_press_report_alone_cannot_publish(self):
        doc, m = self.reviewed()
        m["sources"][0]["basis"] = "reported"
        self.assertIn("needs an official source", "\n".join(M.check(doc, "thermal_coal")))
        m["sources"].append({"label": "b", "url": "https://example.org/b", "basis": "official"})
        self.assertEqual(M.check(doc, "thermal_coal"), [])

    def test_event_without_url_or_real_date_fails(self):
        doc, m = self.reviewed()
        m["events"] = [{"date": "2026-02-30", "issuer": "a", "title_original": "t", "action": "issued", "basis": "official"}]
        text = "\n".join(M.check(doc, "thermal_coal"))
        self.assertIn("no url", text)
        self.assertIn("YYYY-MM-DD", text)

    def test_unknown_value_and_extra_field_fail(self):
        doc, m = self.reviewed()
        m["supply_effect"] = "up"
        self.assertIn("supply_effect", "\n".join(M.check(doc, "thermal_coal")))
        m["guess"] = 1
        self.assertIn("fields differ", "\n".join(M.check(doc, "thermal_coal")))

    def test_public_output_hides_unreviewed_and_patterns(self):
        self.assertEqual(M.public(self.doc)["measures"], [])
        doc, m = self.reviewed()
        out = M.public(doc)["measures"]
        self.assertEqual([x["id"] for x in out], [m["id"]])
        self.assertNotIn("match", out[0])

    def test_build_writes_no_unreviewed_measure(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(M.main(["build", "--out", tmp]), 0)
            self.assertEqual(json.loads((Path(tmp) / "thermal_coal.json").read_text())["measures"], [])


class Candidates(unittest.TestCase):
    def setUp(self):
        self.doc = M.load("thermal_coal")

    def run_one(self, *args, board=(), **kw):
        return M.candidates(self.doc, {"items": [item(*args, **kw)], "boards": {"export_controls": list(board)}})

    def test_measure_headlines(self):
        for title, iso, want in (
            ("Tunggu RKAB 2027, Penambang Batu Bara Minta Transparansi Kuota", "IDN", "idn-coal-rkab"),
            ("Harga Batubara Acuan (HBA) Tertinggi dalam 3 Tahun", "IDN", "idn-coal-hba"),
            ("Australia approves NSW’s largest coal mine extension", "AUS", "aus-coal-mine-approval"),
            ("国家能源局等部门部署煤炭安全稳产保供工作", "CHN", "chn-coal-supply-assurance"),
            ("关于组织开展煤矿生产情况核查促进煤炭供应平稳有序的通知", "CHN", "chn-coal-overproduction-check"),
        ):
            with self.subTest(title):
                rows = self.run_one(title, iso)
                self.assertEqual((rows[0]["route"], rows[0]["measures"]), ("measure", [want]))

    def test_export_rules_go_to_the_monitor(self):
        for title in ("Trade Ministry introduces new rules for coal, CPO, ferroalloy exports",
                      "Indonesia imposes 0.5% additional fee on coal, CPO, nickel exports",
                      "Pembatasan ekspor batubara karena DMO tidak terpenuhi"):
            with self.subTest(title):
                self.assertEqual(self.run_one(title)[0]["route"], "export_controls")

    def test_board_item_goes_to_the_monitor(self):
        self.assertEqual(self.run_one("RKAB 2027", board=["x"])[0]["route"], "export_controls")

    def test_wrong_country_commodity_or_plain_news_is_ignored(self):
        self.assertEqual(self.run_one("RKAB 2027", "AUS"), [])
        self.assertEqual(self.run_one("RKAB nikel 2027", commodity="nickel"), [])
        self.assertEqual(self.run_one("China’s coal output recovers in November", "CHN"), [])
        self.assertEqual(self.run_one("China’s coal imports and exports fall", "CHN"), [])


if __name__ == "__main__":
    unittest.main()
