"""Anchor verifier: page text extraction and figure matching (no network)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import verify_anchors as va


class VerifyAnchorsTests(unittest.TestCase):
    def test_text_drops_markup_scripts_and_entities(self):
        raw = b"<html><script>var x='2.6m';</script><p>Intra-Asia fleet just below <b>2.6m</b>&nbsp;teu</p></html>"
        self.assertEqual(va.page_text(raw).strip(), "Intra-Asia fleet just below 2.6m teu")

    def test_figure_match_returns_surrounding_text(self):
        hits = va.check("Intra-Asia capacity is now just below 2.6m teu after growth", ["2.6m"])
        self.assertEqual(len(hits), 1)
        self.assertIn("Intra-Asia capacity", hits[0])
        self.assertEqual(va.check("nothing here", ["2.6m"]), [])

    def test_every_anchor_names_its_current_value_and_a_source(self):
        config = json.loads((Path(va.__file__).parent / "config" / "container_anchor_sources.json").read_text())
        cascade = json.loads((Path(va.__file__).parent / "config" / "container_cascade.json").read_text())
        donors = {d["id"]: d["deployed_teu"] for d in cascade["donor_trades"]}
        for anchor in config["anchors"]:
            self.assertTrue(anchor["candidates"], anchor["id"])
            if anchor["id"].startswith("donor:"):
                self.assertEqual(anchor["current"], donors[anchor["id"][6:]])
            elif not anchor["id"].startswith("affected:"):
                self.assertEqual(anchor["current"], cascade[anchor["id"]])


if __name__ == "__main__":
    unittest.main()
