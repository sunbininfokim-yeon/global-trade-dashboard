"""Checks for updates/europe.json, the hand-verified Europe/Türkiye overlay."""
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "public" / "data"
MONITOR = ROOT / "resource_monitor"
STATUSES = {"operating", "development", "shut_in", "closed"}
SCOPES = {"mine", "operator", "project"}
# Eurostat data for these two may only be reused non-commercially.
NON_COMMERCIAL = {"GBR", "XKX"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


class EuropeUpdatesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from regional import EUROPE

        cls.europe = set(EUROPE)
        cls.data = read(MONITOR / "updates" / "europe.json")
        cls.facilities, cls.plants = {}, {}
        for iso in cls.europe:
            path = MONITOR / "countries" / f"{iso}.json"
            if path.exists():
                for row in read(path):
                    cls.facilities[row["id"]] = iso
            path = ROOT / "power_plants" / "countries" / f"{iso}.json"
            if path.exists():
                for row in read(path):
                    cls.plants[row["id"]] = iso

    def check_source(self, source):
        self.assertEqual({"title", "publisher", "url", "date", "license_note"}, set(source))
        self.assertTrue(source["url"].startswith("https://"))
        self.assertTrue(source["title"] and source["publisher"] and source["license_note"])
        if source["date"] is None:
            self.assertIn("날짜가 없는 페이지", source["license_note"])
        else:
            self.assertRegex(source["date"], r"^20\d\d(-\d\d){0,2}$")

    def test_header(self):
        self.assertEqual("region_updates_v1", self.data["schema_version"])
        self.assertEqual("europe", self.data["region"])
        self.assertLessEqual(len(self.data["facilities"]), 50)

    def test_file_uses_the_build_encoding(self):
        """The stage tools compare bytes with every JSON file in this folder."""
        from build import encode

        name = "updates/europe.json"
        self.assertEqual(encode(name, self.data), (MONITOR / name).read_bytes())

    def test_rows_point_at_existing_european_sites(self):
        for key, known in (("facilities", self.facilities), ("power_plants", self.plants)):
            ids = [row["id"] for row in self.data[key]]
            self.assertEqual(len(ids), len(set(ids)))
            for row in self.data[key]:
                with self.subTest(row["id"]):
                    self.assertEqual(known.get(row["id"]), row["iso3"])
                    self.assertIn(row["status"], STATUSES)
                    self.assertRegex(row["status_as_of"], r"^20\d\d-(0[1-9]|1[0-2])$")
                    self.check_source(row["source"])
                    if "status_source" in row:
                        self.check_source(row["status_source"])

    def test_production_is_reported_output(self):
        for key in ("facilities", "power_plants"):
            for row in self.data[key]:
                seen = set()
                for item in row["production"]:
                    with self.subTest(row["id"], item=item):
                        self.assertGreater(item["value"], 0)
                        self.assertIn(item["year"], (2023, 2024, 2025, 2026))
                        # 2026 is unfinished, so only a fiscal year may carry it.
                        if item["year"] == 2026:
                            self.assertEqual("July-June", item["reporting_period"])
                        self.assertIn(item["scope"], SCOPES)
                        self.assertTrue(item["basis"])
                        self.assertNotIn("capacity", item["basis"].lower())
                        self.assertNotIn(item["unit"], ("MW", "GW"))
                        if "source" in item:
                            self.check_source(item["source"])
                        mark = (item["commodity"], item["year"], item["basis"])
                        self.assertNotIn(mark, seen)
                        seen.add(mark)

    def test_reserves_keep_their_date_standard_and_kind(self):
        rows = [(f["id"], m) for f in self.data["facilities"] for m in f.get("reserves", [])]
        self.assertGreater(len({uid for uid, _ in rows}), 20)
        seen = set()
        for uid, m in rows:
            with self.subTest(uid, row=m):
                self.assertIn(m["kind"], ("reserves", "resources"))
                # Reserves are proven/probable; the rest are resources.
                self.assertEqual(m["kind"] == "reserves", m["category"] in ("proven", "probable", "proven_probable"))
                self.assertIn(m["standard"], ("PERC", "JORC", "NI 43-101", "GB/T 17766-2020"))
                self.assertRegex(m["as_of"], r"^202[4-6]-(0[1-9]|1[0-2])$")
                self.assertIn("100%", m["basis"])
                self.assertEqual("mine", m["scope"])
                if m["quantity"] == "ore":
                    self.assertIn(m["unit"], ("kt", "Mt"))
                if "source" in m:
                    self.check_source(m["source"])
                mark = (uid, m["kind"], m["commodity"], m["quantity"], m["category"], m["basis"])
                self.assertNotIn(mark, seen)
                seen.add(mark)

    def test_power_fuel(self):
        summary = {}
        seen = set()
        for row in self.data["power_fuel"]:
            self.assertIn(row["iso3"], self.europe - NON_COMMERCIAL)
            self.assertIn(row["fuel"], ("coal", "gas", "oil"))
            self.assertRegex(row["period"], r"^20\d\d(-(0[1-9]|1[0-2]))?$")
            self.assertGreaterEqual(row["value"], 0)
            self.assertTrue(row["unit"] and row["coverage"])
            self.check_source(row["source"])
            mark = (row["iso3"], row["fuel"], row["period"], re.sub(r" · (출처 추정치|잠정치).*", "", row["coverage"]))
            self.assertNotIn(mark, seen)
            seen.add(mark)
            summary.setdefault(row["iso3"], []).append(row)
        # Every published Serbian coal month carries Eurostat's estimate flag.
        for row in summary["SRB"]:
            if row["fuel"] == "coal":
                self.assertIn("출처 추정치(e)", row["coverage"])
        # The EU countries already have monthly series; Greece gets annual rows only.
        self.assertTrue(all(len(row["period"]) == 4 for row in summary["GRC"]))

    def test_unconfirmed_sites_are_kept_apart(self):
        listed = {row["id"] for key in ("facilities", "power_plants") for row in self.data[key]}
        ids = [row["id"] for row in self.data["not_confirmed"]]
        self.assertEqual(len(ids), len(set(ids)))
        for row in self.data["not_confirmed"]:
            self.assertTrue(row["reason"])
            self.assertNotIn(row["id"], listed)
            self.assertIn(row["id"], self.facilities.keys() | self.plants.keys())


if __name__ == "__main__":
    unittest.main()
