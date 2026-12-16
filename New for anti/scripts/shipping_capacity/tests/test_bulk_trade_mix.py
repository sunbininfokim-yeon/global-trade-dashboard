"""Bulk trade mix: mirror rule, hidden partners, sea-share rules, ship-class lanes."""

from __future__ import annotations

import json
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

from shipping_capacity import bulk_trade_mix as b

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / "config" / "bulk_trade_mix.json").read_text(encoding="utf-8"))


def row(year, hs, reporter, partner, flow, tonnes, usd=0):
    return {"year": year, "hs": hs, "reporter": reporter, "partner": partner, "flow": flow,
            "net_wgt_kg": tonnes * 1000, "value_usd": usd, "wgt_estimated": 0}


class ConfigTests(unittest.TestCase):
    def test_every_country_port_and_segment_port_exists(self):
        ports = {p["id"] for p in CONFIG["ports"]}
        segs = {s["id"] for s in CONFIG["segments"]}
        for c in CONFIG["countries"]:
            if c.get("port"):
                self.assertIn(c["port"], ports, c["iso3"])
            for seg, port in (c.get("ports") or {}).items():
                self.assertIn(seg, segs, c["iso3"])
                self.assertIn(port, ports, c["iso3"])
            for port in (c.get("ports_by_dest_group") or {}).values():
                self.assertIn(port, ports, c["iso3"])

    def test_hs_codes_are_unique_to_one_segment(self):
        codes = [hs for s in CONFIG["segments"] for hs in s["hs"]]
        self.assertEqual(len(codes), len(set(codes)))


class MatrixTests(unittest.TestCase):
    def test_pair_takes_the_larger_of_export_and_mirror_per_code(self):
        rows = [row("2025", "2601", "36", "156", "X", 900), row("2025", "2601", "156", "36", "M", 1000),
                row("2025", "2701", "36", "156", "X", 300), row("2025", "2701", "156", "36", "M", 200)]
        cell = b.matrix(CONFIG, rows)["pairs"][("iron_ore", "AUS", "CHN")]
        self.assertAlmostEqual(cell["t"], 1000)
        self.assertAlmostEqual(cell["mirror_t"], 1000)
        self.assertAlmostEqual(b.matrix(CONFIG, rows)["pairs"][("coal", "AUS", "CHN")]["own_t"], 300)

    def test_hidden_partner_exports_are_set_aside_not_doubled(self):
        # Saudi crude booked to 490 is not Taiwan; the importers' mirrors carry it.
        rows = [row("2025", "2709", "682", "490", "X", 5000), row("2025", "2709", "156", "682", "M", 3000),
                row("2025", "2709", "36", "490", "X", 70)]
        mat = b.matrix(CONFIG, rows)
        self.assertNotIn(("crude", "SAU", "TWN"), mat["pairs"])
        self.assertAlmostEqual(mat["hidden"][("crude", "SAU")], 5000)
        self.assertAlmostEqual(mat["pairs"][("crude", "SAU", "CHN")]["t"], 3000)
        self.assertIn(("crude", "AUS", "TWN"), mat["pairs"])  # 490 from anyone else is Taiwan

    def test_excluded_reporter_segment_is_dropped_both_ways(self):
        rows = [row("2025", "271111", "682", "156", "X", 900), row("2025", "271111", "156", "682", "M", 800)]
        self.assertNotIn(("lng", "SAU", "CHN"), b.matrix(CONFIG, rows)["pairs"])

    def test_latest_year_per_reporter_flow_code(self):
        rows = [row("2024", "2601", "36", "156", "X", 500), row("2025", "2601", "36", "156", "X", 700)]
        self.assertAlmostEqual(b.matrix(CONFIG, rows)["pairs"][("iron_ore", "AUS", "CHN")]["t"], 700)


class RuleTests(unittest.TestCase):
    def test_sea_share_rules(self):
        self.assertEqual(b.sea_share(CONFIG, "crude", "CAN", "USA")[0], 0)
        self.assertEqual(b.sea_share(CONFIG, "crude", "USA", "CAN")[0], 0)
        self.assertEqual(b.sea_share(CONFIG, "crude", "RUS", "CHN")[0], 0.6)
        self.assertEqual(b.sea_share(CONFIG, "grain", "RUS", "CHN")[0], 1.0)
        self.assertEqual(b.sea_share(CONFIG, "crude", "USA", "MEX")[0], 1.0)  # tankers
        self.assertEqual(b.sea_share(CONFIG, "grain", "USA", "MEX")[0], 0)

    def test_ports_follow_segment_and_destination(self):
        countries = {c["iso3"]: c for c in CONFIG["countries"]}
        self.assertEqual(b.port_for(countries["AUS"], "iron_ore", "east_asia"), "AUS_PHE")
        self.assertEqual(b.port_for(countries["AUS"], "coal", "east_asia"), "AUS_NEW")
        self.assertEqual(b.port_for(countries["RUS"], "coal", "east_asia"), "RUS_PAC")
        self.assertEqual(b.port_for(countries["RUS"], "coal", "south_asia"), "RUS_BAL")
        self.assertEqual(b.port_for(countries["RUS"], "grain", "africa"), "RUS_BLK")

    def test_named_routes_set_the_class(self):
        self.assertEqual(b.class_for(CONFIG, "iron_ore", "BRA", "CHN", "BRA_TUB", "CHN", 11000), ("capesize", "c3"))
        self.assertEqual(b.class_for(CONFIG, "crude", "SAU", "CHN", "SAU", "CHN", 5800), ("vlcc", "td3c"))
        self.assertEqual(b.class_for(CONFIG, "crude", "USA", "NLD", "USA_G", "NLD", 5000), ("aframax", "td25"))
        self.assertEqual(b.class_for(CONFIG, "products", "NLD", "USA", "NLD", "USA_G", 5000), ("mr", "tc2"))
        self.assertEqual(b.class_for(CONFIG, "crude", "MEX", "USA", "MEX", "USA_G", 700), ("aframax", "latam_us_crude"))

    def test_distance_rule_then_port_cap(self):
        self.assertEqual(b.class_for(CONFIG, "crude", "BRA", "ESP", "BRA_SAN", "ESP", 4500)[0], "suezmax")
        self.assertEqual(b.class_for(CONFIG, "products", "KOR", "USA", "KOR_ULS", "USA_G", 9000)[0], "lr2")
        # Baltic: whatever the distance, Aframax at most.
        self.assertEqual(b.class_for(CONFIG, "crude", "RUS", "IND", "RUS_BAL", "IND_W", 7500), ("aframax", None))
        # A named route is still capped by the port (Kalimantan coal).
        self.assertEqual(b.class_for(CONFIG, "coal", "IDN", "CHN", "IDN_KAL", "CHN", 2500), ("supramax", "idn_coal"))

    def test_class_avoids_passages_it_cannot_use(self):
        cls = b.classes(CONFIG)
        base = {"key": "A|B", "a": "A", "b": "B", "distance_nm": 6000, "corridors": ["suez"]}
        variant = {"key": "A|B#panama+suez", "a": "A", "b": "B", "distance_nm": 11000, "corridors": ["cape_good_hope"]}
        lanes = {base["key"]: base, variant["key"]: variant}
        self.assertIs(b.lane_for(lanes, "B", "A", cls["vlcc"]), variant)
        self.assertIs(b.lane_for(lanes, "A", "B", cls["aframax"]), base)
        self.assertIs(b.lane_for(lanes, "A", "B", cls["suezmax"]), base)  # Suezmax fits Suez

    def test_every_route_and_rule_names_a_real_class(self):
        cls = b.classes(CONFIG)
        segs = {s["id"] for s in CONFIG["segments"]}
        for r in CONFIG["routes"]:
            self.assertIn(r["class"], cls, r["id"])
            self.assertTrue(set(r["segments"]) <= segs, r["id"])
        for s in CONFIG["segments"]:
            self.assertEqual(s["class_rules"][-1][0], 0, s["id"])
            for _, c in s["class_rules"]:
                self.assertIn(c, cls)
        for p in CONFIG["ports"]:
            for seg, c in (p.get("class_caps") or {}).items():
                self.assertIn(seg, segs)
                self.assertIn(c, cls)

    def test_round_trip_counts_the_ballast_leg(self):
        self.assertAlmostEqual(b.round_trip_days(3000, 12.5, 5), 2 * 3000 / 300 + 5)

    def test_raw_cache_staleness(self):
        today = date(2026, 12, 16)
        meta = {**b.fetch_spec(CONFIG, today), "fetched_at": "2026-12-10T00:00:00+00:00"}
        self.assertFalse(b.raw_stale(meta, CONFIG, today))
        self.assertTrue(b.raw_stale({**meta, "fetched_at": "2026-10-01T00:00:00+00:00"}, CONFIG, today))
        self.assertTrue(b.raw_stale({**meta, "hs": ["2601"]}, CONFIG, today))
        self.assertTrue(b.raw_stale(None, CONFIG, today))


class BuildTests(unittest.TestCase):
    def test_build_routes_counts_and_exposes_corridors(self):
        lanes = {"corridors": [{"id": "malacca", "name_ko": "말라카", "closure_detour": {"via_ko": "순다"}}],
                 "lanes": [{"key": "AUS_PHE|CHN", "a": "AUS_PHE", "b": "CHN", "distance_nm": 3100, "corridors": ["malacca"],
                            "closure_detours": {"malacca": {"no_alternative": False, "extra_nm": 400}}, "path": [[0, 0], [1, 1]]}]}
        rows = [row("2025", "2601", "36", "156", "X", 1_700_000), row("2025", "2601", "36", "999", "X", 300_000),
                row("2025", "2601", "36", "410", "X", 1_000)]
        out = b.build(CONFIG, rows, lanes, None, None, datetime(2026, 12, 16, tzinfo=timezone.utc))
        seg = next(s for s in out["segments"] if s["id"] == "iron_ore")["totals"]
        self.assertEqual(seg["t"], 2_001_000)
        self.assertEqual(seg["other_t"], 300_000)       # partner outside the nodes
        self.assertEqual(seg["small_t"], 1_000)         # too small to draw
        self.assertEqual(seg["drawn_t"], 1_700_000)
        self.assertAlmostEqual(seg["voyages"], 10.0)    # 170k t Capesize
        pair = next(p for p in out["pairs"] if p["origin"] == "AUS" and p["destination"] == "CHN")
        self.assertEqual((pair["class"], pair["route"]), ("capesize", "c5"))
        cape = next(c for c in out["classes"] if c["id"] == "capesize")["totals"]
        self.assertEqual(cape["by_segment"], {"iron_ore": 1_700_000})
        cell = next(c for c in out["corridors"] if c["id"] == "malacca")["cells"][0]
        self.assertEqual((cell["segment"], cell["class"], cell["sea_t"]), ("iron_ore", "capesize", 1_700_000))
        self.assertEqual(cell["detour_nm_t"], 400 * 1_700_000)


if __name__ == "__main__":
    unittest.main()
