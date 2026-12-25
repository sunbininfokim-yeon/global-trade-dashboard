import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import supply_risk as s

OUT = ROOT.parents[1] / "public/data/resource_supply_v1.json"
LANES = {"corridors": [{"id": "hormuz", "name_ko": "호르무즈 해협"}, {"id": "cape_good_hope", "name_ko": "희망봉"}],
         "lanes": [{"key": "A|B", "corridors": ["hormuz", "cape_good_hope"]}, {"key": "A2|B", "corridors": []}]}


def pair(origin, tonnes, **more):
    return {"segment": "crude", "origin": origin, "destination": "KOR", "t": tonnes, "sea_t": tonnes, "year": "2025", **more}


class SupplyRiskTest(unittest.TestCase):
    def make(self, pairs, rows=()):
        trade = {"pairs": pairs, "source": {"url": "x"}, "fetched_at": "x", "boundary_ko": ""}
        return s.build(list(rows), trade, LANES)["countries"]["KOR"]

    def test_strait_share_follows_the_port_split(self):
        m = self.make([pair("SAU", 80, mix=[{"lane": "A|B", "sea_t": 60}, {"lane": "A2|B", "sea_t": 20}]), pair("USA", 20, lane="A2|B")])["imports"]["crude"]
        self.assertEqual(m["via"], {"hormuz": 60.0})
        self.assertEqual([(x["iso"], x["pct"]) for x in m["from"]], [("SAU", 80.0), ("USA", 20.0)])

    def test_pipeline_tonnes_count_but_pass_no_strait(self):
        m = self.make([pair("NOR", 100, sea_t=0)])["imports"]["crude"]
        self.assertEqual((m["via"], m["not_sea_pct"]), ({}, 100.0))

    def test_missing_supplier_is_flagged(self):
        row = {"iso_code": "KOR", "year": "2024", "oil_consumption": "1000", "primary_energy_consumption": "2000",
               **{f"{p}_share_energy": "20" for p in ("oil", "gas", "coal", "nuclear", "hydro")}}
        self.assertTrue(self.make([pair("SAU", 1_000_000)], [row])["imports"]["crude"]["gap"])

    def test_published_file(self):
        d = json.loads(OUT.read_text(encoding="utf-8"))
        self.assertGreater(len(d["countries"]), 200)
        for iso, c in d["countries"].items():
            for key in ("energy", "power"):
                if key in c:
                    self.assertAlmostEqual(sum(c[key]["parts"].values()), 100, delta=3, msg=iso)
            for m in c.get("imports", {}).values():
                self.assertAlmostEqual(sum(x["pct"] for x in m["from"]), 100, delta=3, msg=iso)
                self.assertTrue(all(0 < v <= 100 for v in m["via"].values()), iso)
                self.assertTrue(set(m["via"]) <= set(d["straits"]), iso)


if __name__ == "__main__":
    unittest.main()
