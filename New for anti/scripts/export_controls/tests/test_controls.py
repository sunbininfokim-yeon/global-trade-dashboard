"""The universe is three country lists, and the catalogue survives validation."""

from __future__ import annotations

import json
import unittest
from datetime import date
from pathlib import Path

from export_controls.universe import (
    AGRI, ENERGY, EXCLUDED_ENTREPOTS, MINERALS, document, load,
)
from export_controls.catalogue import DIRECTORY, load as load_catalogue
from export_controls.validate import validate_document, validate_trade_scope

ROOT = Path(__file__).resolve().parents[1]


class UniverseTest(unittest.TestCase):
    def test_each_group_has_distinct_countries(self):
        for name, rows in (("agri", AGRI), ("minerals", MINERALS), ("energy", ENERGY)):
            isos = [row["iso"] for row in rows]
            self.assertGreaterEqual(len(isos), 30, name)
            self.assertEqual(len(set(isos)), len(isos), name)
            for row in rows:
                self.assertTrue(row["commodities"], row["iso"])
        self.assertIn("MAR", [row["iso"] for row in AGRI])
        self.assertIn("ETH", [row["iso"] for row in AGRI])
        self.assertIn("RWA", [row["iso"] for row in MINERALS])
        self.assertIn("GAB", [row["iso"] for row in MINERALS])
        self.assertIn("AGO", [row["iso"] for row in MINERALS])
        self.assertIn("NER", [row["iso"] for row in ENERGY])

    def test_entrepots_stay_out_of_the_lists(self):
        watched = {row["iso"] for row in AGRI + MINERALS + ENERGY}
        for hub in EXCLUDED_ENTREPOTS:
            self.assertNotIn(hub["iso"], watched)

    def test_committed_json_matches_the_generator(self):
        self.assertEqual(load(ROOT / "universe.json"), document())

    def test_catalogue_passes(self):
        doc = load_catalogue()
        errors = validate_document(doc, load(ROOT / "universe.json"), today=date(2026, 9, 24))
        self.assertEqual(errors, [])

    def test_sugar_and_fuel_are_the_rows_read_this_week(self):
        doc = load_catalogue()
        by_id = {row["id"]: row for row in doc["controls"]}
        sugar = by_id["ind-sugar"]
        self.assertEqual(sugar["level"], "restricted")   # ban ended 2026-09-30, back to licensing
        self.assertNotIn("until", sugar)
        self.assertIn("17011490", sugar["hs_prefixes"])
        fuel = by_id["rus-fuel-products"]
        self.assertEqual(fuel["until"], "2027-01-31")
        self.assertEqual(fuel["category"], "energy")
        self.assertNotIn("ind-rice", by_id)
        coal = by_id["idn-coal-single-gate"]
        self.assertNotIn("ferroalloys", coal["commodities"])
        self.assertEqual(by_id["idn-ferroalloys-single-gate"]["category"], "minerals")

    def test_rows_sit_in_their_category_module(self):
        doc = load_catalogue()
        for row in doc["controls"]:
            self.assertEqual(doc["module_of"][row["id"]], row["category"], row["id"])

    def test_trade_scope_matches_the_export_catalogue(self):
        doc = load_catalogue()
        scope = json.loads((DIRECTORY / doc["trade_scope_file"]).read_text())
        export_ids = {row["id"] for row in doc["controls"]}
        self.assertEqual(validate_trade_scope(scope, export_ids), [])
        self.assertEqual(len(scope["countries"]), 92)
        self.assertTrue(any(row["iso"] == "KOR" for row in scope["imports"]))
        scope["processing"][0]["export_control_id"] = "missing"
        self.assertIn("trade scope processing/m01: unknown linked export control",
                      validate_trade_scope(scope, export_ids))
        scope["processing"][0]["commodities"] = ["nickel", "nickel"]
        scope["processing"][0]["products"][0]["rule_ko"] = ""
        self.assertIn("trade scope processing/m01: invalid commodity IDs", validate_trade_scope(scope, export_ids))
        self.assertIn("trade scope processing/m01: invalid processing products", validate_trade_scope(scope, export_ids))

    def test_misfiled_row_is_reported(self):
        doc = load_catalogue()
        doc["module_of"] = {**doc["module_of"], "ind-sugar": "energy"}
        errors = validate_document(doc, load(ROOT / "universe.json"), today=date(2026, 9, 24))
        self.assertIn("ind-sugar: category agri filed in energy.json", errors)


class PendingUpdateTest(unittest.TestCase):
    def errors_for(self, **change):
        doc = load_catalogue(DIRECTORY)
        row = next(c for c in doc["controls"] if c["id"] == "idn-coal-single-gate")
        row["pending_update"] = {"date": "2026-12-16", "note_ko": "x", "checked_at": "2026-12-23",
                                 "sources": [{"label": "a", "url": "https://example.org/a"}]}
        row["needs_reconfirm"] = change.pop("needs_reconfirm", True)
        row["pending_update"].update(change)
        errors = validate_document(doc, load(ROOT / "universe.json"), today=date(2026, 12, 23))
        return [e for e in errors if "pending_update" in e]

    def test_pending_update_contract(self):
        self.assertEqual(self.errors_for(), [])
        self.assertTrue(self.errors_for(sources=[]))
        self.assertTrue(self.errors_for(date="2026-12"))
        self.assertTrue(self.errors_for(note_ko=""))
        self.assertTrue(self.errors_for(needs_reconfirm=False))


if __name__ == "__main__":
    unittest.main()
