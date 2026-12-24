"""Reviewed status and fuel updates for the United States, Canada and Greenland."""
from collections import Counter
import json
import re
import unittest

from fetch_gem import DATA
from shards import load_shards

SCOPE = {"USA", "CAN", "GRL"}
POWER = DATA.parent / "power_plants/countries"


class NorthAmericaUpdates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads((DATA / "updates/north_america.json").read_bytes())
        shards = load_shards(DATA)
        cls.sites = {f["id"]: f for iso in SCOPE for f in shards[iso]}
        cls.plants = {p["id"]: iso for iso in SCOPE if (POWER / f"{iso}.json").exists()
                      for p in json.loads((POWER / f"{iso}.json").read_bytes())}

    def test_records_point_at_existing_sites_in_scope(self):
        self.assertEqual((self.doc["schema_version"], self.doc["region"]), ("region_updates_v1", "north_america"))
        for r in self.doc["facilities"]:
            self.assertEqual(self.sites[r["id"]]["country_iso3"], r["iso3"])
        for r in self.doc["power_plants"]:
            self.assertEqual(self.plants[r["id"]], r["iso3"])
        for r in self.doc["not_confirmed"]:
            self.assertTrue(r["reason"] and (r["id"] in self.sites or r["id"] in self.plants), r)

    def test_every_status_has_a_date_and_an_open_source(self):
        rows = self.doc["facilities"] + self.doc["power_plants"]
        self.assertEqual(max(Counter(r["id"] for r in rows).values()), 1)
        self.assertLessEqual(len(self.doc["facilities"]), 67)
        for r in rows + self.doc["power_fuel"]:
            source = r["source"]
            self.assertTrue(all(source[k] for k in ("title", "publisher", "url", "date", "license_note")))
            self.assertTrue(source["url"].startswith("https://"))
        for r in rows:
            self.assertIn(r["status"], {"operating", "development", "shut_in", "closed"})
            self.assertRegex(r["status_as_of"], r"^20\d\d-(0[1-9]|1[0-2])$")
        self.assertEqual({r["id"] for r in rows if r["status"] == "closed"}, {
            "gogpt:L100000409200", "gogpt:L100000401655", "gogpt:L100000402466", "gogpt:L100000401797"})

    def test_missing_output_is_said_and_never_zero(self):
        silent = {r["id"] for r in self.doc["not_confirmed"] if "생산량 미확인" in r["reason"]}
        for r in self.doc["facilities"]:
            self.assertTrue(r["production"] or r["id"] in silent, r["id"])
            self.assertTrue(all(m["value"] > 0 and m["year"] >= 2023 for m in r["production"]))
        self.assertFalse(any(r["production"] for r in self.doc["power_plants"]))
        self.assertEqual(sum(bool(r["production"]) for r in self.doc["facilities"]), 61)
        # Company shares must say so. They are not the output of the whole mine.
        for uid, word in (("ICMM02375", "72%"), ("ICMM04202", "61.5%"), ("ICMM04469", "61.5%")):
            rows = next(r["production"] for r in self.doc["facilities"] if r["id"] == "icmm:" + uid)
            self.assertTrue(rows and all(word in m["basis"] and "100%" in m["basis"] for m in rows))

        # Part-year, part-share, fiscal-year and combined figures must not pass for a full year of one mine.
        rows = {r["id"][5:]: r["production"] for r in self.doc["facilities"]}
        self.assertEqual([m["reporting_period"] for m in rows["ICMM03684"]], ["2025-02-28~2025-12-31"])
        self.assertTrue(all(m["reporting_period"] and "회계연도" in m["basis"] for m in rows["ICMM08662"]))
        self.assertEqual([m["year"] for m in rows["ICMM08060"] if "50%" in m["basis"]], [2023])
        self.assertTrue(rows["ICMM13775"] and all("70%" in m["basis"] for m in rows["ICMM13775"]))
        self.assertTrue(all("Zone 5" in m["basis"] for m in rows["ICMM05452"]))

    def test_reserves_keep_ore_metal_and_ownership_apart(self):
        rows = {r["id"][5:]: r.get("reserves") or [] for r in self.doc["facilities"]}
        self.assertGreaterEqual(sum(bool(v) for v in rows.values()), 52)
        for uid, items in rows.items():
            for m in items:
                self.assertEqual(m["quantity"] == "ore", bool(m["grade"]), (uid, m))
                self.assertTrue(m["source"]["url"].startswith("https://"))
                self.assertIn("100%", m["basis"], (uid, m))
        for uid in ("ICMM04202", "ICMM04469"):
            self.assertTrue(rows[uid] and all("61.5%" in m["basis"] for m in rows[uid]))
        # Resources that already contain the reserves must not be added to them, so the basis says which kind it is.
        for uid in ("ICMM02375", "ICMM04202", "ICMM08662", "ICMM08060", "ICMM13708", "ICMM05408"):
            found = [m for m in rows[uid] if m["kind"] == "resources"]
            self.assertTrue(found and all(re.search("매장량(을 뺀|이 포함된)", m["basis"]) for m in found), uid)
        for uid, word in (("ICMM13775", "70%"), ("ICMM08628", "90%"), ("ICMM08010", "90%"), ("iomt:P100000128691", "85.3%")):
            self.assertTrue(rows[uid] and all(word in m["basis"] for m in rows[uid]), uid)
        # Cleveland-Cliffs reports long tons, U.S. Steel and Taseko short tons. They are not metric tonnes.
        for uid, unit in (("iomt:P100000128699", "million long tons"), ("ICMM13474", "million short tons")):
            self.assertEqual({m["unit"] for m in rows[uid]}, {unit})
        # Sudbury reserves are one total for several mines, so no single mine carries them.
        self.assertFalse(any(rows[uid] for uid in ("ICMM05211", "ICMM05189", "ICMM05240", "ICMM22517")))
        # Recoverable metal is smaller than contained metal, so it has to say what it is.
        for uid in ("ICMM02375", "ICMM04268", "ICMM08721", "ICMM08310"):
            self.assertTrue(all("회수 가능" in m["basis"] for m in rows[uid]
                                if m["quantity"] == "contained_metal" and m["kind"] == "reserves"))

    def test_power_fuel_is_reported_consumption(self):
        fuel = {(r["iso3"], r["fuel"], r["period"]): (r["value"], r["unit"]) for r in self.doc["power_fuel"]}
        self.assertEqual(len(fuel), len(self.doc["power_fuel"]))
        self.assertEqual(fuel["CAN", "coal", "2025"], (8015007, "tonne"))
        self.assertEqual(fuel["CAN", "gas", "2025"], (29384350, "thousand_m3"))
        self.assertEqual(fuel["USA", "oil", "2025"], (35303.326, "thousand_barrels"))
        self.assertNotIn("MW", {r["unit"] for r in self.doc["power_fuel"]})
        self.assertTrue(all(re.fullmatch(r"20\d\d", r["period"]) and r["coverage"] for r in self.doc["power_fuel"]))


if __name__ == "__main__":
    unittest.main()
