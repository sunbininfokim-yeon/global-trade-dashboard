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
        self.assertEqual(b.sea_share(CONFIG, "wheat", "RUS", "CHN")[0], 1.0)
        self.assertEqual(b.sea_share(CONFIG, "crude", "USA", "MEX")[0], 1.0)  # tankers
        self.assertEqual(b.sea_share(CONFIG, "wheat", "USA", "MEX")[0], 0)

    def test_ports_follow_segment_and_destination(self):
        countries = {c["iso3"]: c for c in CONFIG["countries"]}
        self.assertEqual(b.port_for(countries["AUS"], "iron_ore", "east_asia"), "AUS_PHE")
        self.assertEqual(b.port_for(countries["AUS"], "coal", "east_asia"), "AUS_NEW")
        self.assertEqual(b.port_for(countries["RUS"], "coal", "east_asia"), "RUS_PAC")
        self.assertEqual(b.port_for(countries["RUS"], "coal", "south_asia"), "RUS_BAL")
        self.assertEqual(b.port_for(countries["RUS"], "wheat", "africa"), "RUS_BLK")
        # Partner and direction overrides: Turkey-bound Russian coal loads in the Black Sea, and
        # European products (TC2) land on the US East Coast while US exports leave the Gulf.
        self.assertEqual(b.port_for(countries["RUS"], "coal", "middle_east", "TUR", "export"), "RUS_BLK")
        self.assertEqual(b.port_for(countries["USA"], "products", "europe", "NLD", "import"), "USA_PHI")
        self.assertEqual(b.port_for(countries["USA"], "products", "europe", "NLD", "export"), "USA_G")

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
        # named route says Suezmax; the Baltic port cap still brings it down to Aframax
        self.assertEqual(b.class_for(CONFIG, "crude", "RUS", "IND", "RUS_BAL", "IND_W", 7500), ("aframax", "rus_ind_crude"))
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

    def test_a_canal_that_saves_little_is_not_worth_its_toll(self):
        config = {"lanes": {"toll_avoid": {"passages": ["suez", "panama"], "max_extra": 0.1}, "extra_corridors": []}}
        lane = lambda extra: {"corridors": ["suez"], "distance_nm": 10000, "toll_free_extra_nm": extra}
        round_ = {"corridors": ["cape_good_hope"], "distance_nm": 10200}
        for extra, want in ((200, "round"), (3000, "canal")):
            canal = lane(extra)
            lanes = {"A|B": canal, "A|B#panama+suez": round_}
            self.assertIs(b.lane_for(lanes, "A", "B", {"restrictions": []}, config), round_ if want == "round" else canal)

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


class PortSplitTests(unittest.TestCase):
    countries = {c["iso3"]: c for c in CONFIG["countries"]}

    def test_splits_name_real_ports_of_the_country_and_sum_to_one(self):
        ports = {p["id"]: p for p in CONFIG["ports"]}
        for c in CONFIG["countries"]:
            for sp in c.get("port_splits", []):
                self.assertAlmostEqual(sum(p["share"] for p in sp["ports"]), 1.0, 6, c["iso3"])
                self.assertTrue(sp["basis_ko"])
                for p in sp["ports"]:
                    self.assertEqual(ports[p["port"]]["iso3"], c["iso3"])

    def test_big_pair_is_split_and_small_pair_uses_main_ports(self):
        aus, chn = self.countries["AUS"], self.countries["CHN"]
        big = b.port_pairs(aus, chn, "iron_ore", 50_000_000)
        self.assertEqual(len(big), 4 * 9)
        self.assertAlmostEqual(sum(s for *_, s in big), 1.0)
        self.assertEqual(b.port_pairs(aus, chn, "iron_ore", 1_000_000), [("AUS_PHE", "CHN_YZ", 1.0)])
        self.assertEqual(b.port_pairs(aus, self.countries["PAK"], "lng", 50_000), [("AUS_GLA", "PAK", 1.0)])

    def test_split_can_depend_on_the_partner(self):
        def loading(origin, dest):
            pairs = b.port_pairs(self.countries[origin], self.countries[dest], "coal", 50_000_000)
            self.assertAlmostEqual(sum(s for *_, s in pairs), 1.0)
            return {p: round(sum(s for a, _, s in pairs if a == p), 3) for p in {a for a, *_ in pairs}}
        self.assertEqual(max(loading("AUS", "JPN").items(), key=lambda x: x[1])[0], "AUS_NEW")
        self.assertEqual(max(loading("AUS", "IND").items(), key=lambda x: x[1])[0], "AUS_HAY")  # coking coal
        self.assertNotIn("RUS_BAL", loading("RUS", "CHN"))
        self.assertIn("RUS_BAL", loading("RUS", "IND"))
        self.assertEqual(loading("RUS", "TUR"), {"RUS_BLK": 1.0})  # a partner-specific port beats a split

    def test_grain_is_three_crops_with_one_parent(self):
        crops = {s["id"]: s["hs"] for s in CONFIG["segments"] if s.get("parent") == "grain"}
        self.assertEqual(crops, {"wheat": ["1001"], "corn": ["1005"], "soybean": ["1201"]})
        usa = self.countries["USA"]
        self.assertIn("USA_PNW", {a for a, *_ in b.port_pairs(usa, self.countries["JPN"], "corn", 5_000_000)})
        self.assertNotIn("USA_PNW", {a for a, *_ in b.port_pairs(usa, self.countries["EGY"], "corn", 5_000_000)})

    def test_a_dry_bulk_only_country_is_no_node_for_oil(self):
        self.assertIsNone(b.node(self.countries, "GUY", "products"))
        self.assertEqual(b.node(self.countries, "GUY", "bauxite")["iso3"], "GUY")
        self.assertEqual(b.node(self.countries, "KOR", "crude")["iso3"], "KOR")
        self.assertIsNone(b.node(self.countries, "m:642", "wheat"))
        self.assertEqual(b.port_for(self.countries["CAN"], "bauxite", "latin_america", "BRA", "import"), "CAN_QUE")  # Saguenay, not Vancouver

    def test_crude_loads_outside_hormuz_too(self):
        ports = lambda o, d: {a for a, *_ in b.port_pairs(self.countries[o], self.countries[d], "crude", 30_000_000)}
        self.assertEqual(ports("ARE", "JPN"), {"ARE", "ARE_FUJ"})
        self.assertIn("RUS_BLK", ports("RUS", "IND"))
        lanes = {l["key"]: l for l in json.loads(b.LANES_PATH.read_text(encoding="utf-8"))["lanes"]}
        self.assertIn("hormuz", lanes["ARE|KOR_ULS"]["corridors"])
        self.assertNotIn("hormuz", lanes["ARE_FUJ|KOR_ULS"]["corridors"])
        self.assertNotIn("hormuz", lanes["NLD|SAU_YAN"]["corridors"])

    def test_products_load_near_where_they_are_made(self):
        def share(o, d, port):
            return sum(s for a, _, s in b.port_pairs(self.countries[o], self.countries[d], "products", 5_000_000) if a == port)
        self.assertAlmostEqual(share("SAU", "FRA", "SAU_YAN"), 0.9)   # Red Sea, not through Hormuz
        self.assertAlmostEqual(share("RUS", "TUR", "RUS_BLK"), 0.7)   # Black Sea, not round Europe
        self.assertEqual(share("RUS", "CHN", "RUS_PAC"), 1.0)
        self.assertEqual({p for _, p, _ in b.port_pairs(self.countries["SGP"], self.countries["ZAF"], "products", 5_000_000)}, {"ZAF_DUR", "ZAF_CPT"})

    def test_tanker_reference_counts_crude_ships_only(self):
        items = [{"seg": "crude", "a": "SAU", "b": "CHN", "sea_t": 2_700_000, "cls": "vlcc"},
                 {"seg": "products", "a": "SAU", "b": "IND_W", "sea_t": 2_700_000, "cls": "mr"}]
        cargo = b.classes(CONFIG)["vlcc"]["cargo_t"]
        row = b.calibrate_sizes(CONFIG, items, {("SAU", "tanker"): {"t_per_call": cargo / 2, "calls": 500, "tonnes": 5_000_000, "portwatch": ["x"]}})[0]
        self.assertEqual((row["skipped"], row["bias"]), ("reference", 2.0))

    def test_lng_leaves_from_the_plant_that_makes_it(self):
        def loading(o, d):
            return {a for a, *_ in b.port_pairs(self.countries[o], self.countries[d], "lng", 5_000_000)}
        self.assertEqual(loading("RUS", "JPN"), {"RUS_SAK"})      # Sakhalin, not the coal port at Vostochny
        self.assertIn("RUS_YAM", loading("RUS", "FRA"))
        self.assertIn("AUS_GLA", loading("AUS", "CHN"))
        self.assertEqual(len({p for _, p, _ in b.port_pairs(self.countries["QAT"], self.countries["KOR"], "lng", 5_000_000)}), 7)

    def test_terminals_sit_behind_the_port_they_serve(self):
        data = {"ports": {"x": [
            {"id": "a", "name": "Sabine Pass LNG Terminal", "cargo": "lng", "iso3": "USA", "coordinates": [-93.9, 29.8], "units": [
                {"id": "1", "status": "operating", "direction": ["export"], "capacity": {"value": 30}},
                {"id": "2", "status": "operating", "direction": ["import"], "capacity": {"value": 30.4}}]},
            {"id": "b", "name": "Senboku 2 LNG Terminal", "cargo": "lng", "iso3": "JPN", "coordinates": [135.4, 34.5], "units": [
                {"id": "3", "status": "operating", "direction": ["import"], "capacity": {"value": 10}}]},
            {"id": "c", "name": "Sendai LNG Terminal", "cargo": "lng", "iso3": "JPN", "coordinates": [140.7, 36.2], "units": [
                {"id": "4", "status": "operating", "direction": ["import"], "capacity": {"value": 90}}]},
            {"id": "d", "name": "Planned LNG Terminal", "cargo": "lng", "iso3": "JPN", "coordinates": [135.4, 34.5], "units": [
                {"id": "5", "status": "proposed", "direction": ["import"], "capacity": {"value": 5}}]}]}}
        used = {"lng": {"USA_SAB": {"export"}, "JPN_SET": {"import"}, "JPN_NGO": {"import"}, "JPN_KSM": {"import"}}}
        out = b.terminals_by_port(CONFIG, data, used)["lng"]
        self.assertEqual(out["USA_SAB"][0], {"name": "Sabine Pass", "mt": 30})
        self.assertEqual(out["JPN_SET"], [{"name": "Senboku 2", "mt": 10}])  # Osaka Bay, though Nagoya's port is nearer
        self.assertEqual(out["JPN_KSM"], [{"name": "Sendai"}])                # 90 Mt is a slip: no number shown

    def test_us_ports_follow_the_corps_of_engineers(self):
        """The published US split stays near the 2023 port-by-commodity tonnes."""
        data = json.loads(b.OUTPUT_PATH.read_text(encoding="utf-8"))
        def share(seg, flow, port):
            side, end = ("destination", "to_port") if flow == "import" else ("origin", "from_port")
            rows = [(m.get(end, p[end]), m["sea_t"]) for p in data["pairs"] if p["segment"] == seg and p[side] == "USA" for m in p.get("mix", [])]
            return sum(t for q, t in rows if q == port) / sum(t for _, t in rows)
        self.assertAlmostEqual(share("crude", "export", "USA_CRP"), 0.57, delta=0.03)
        self.assertAlmostEqual(share("crude", "import", "USA_LAX"), 0.28, delta=0.05)
        self.assertAlmostEqual(share("coal", "export", "USA_BAL"), 0.32, delta=0.04)

    def test_observed_port_total_goes_to_the_nearest_port_once(self):
        data = {"countries": [{"iso3": "CHN", "ports": [
            {"name": "Dongjiakou", "coordinates": [119.8, 35.6], "year": {"dry_bulk": {"import_t": 80_000_000, "export_t": 0}}},
            {"name": "Qingdao Port", "coordinates": [120.2, 36.0], "year": {"dry_bulk": {"import_t": 55_000_000, "export_t": 6_000_000}}},
            {"name": "Far inland", "coordinates": [100.0, 30.0], "year": {"dry_bulk": {"import_t": 9_000_000}}}]}]}
        out = b.observed_ports(CONFIG, data)
        self.assertEqual(sum(v.get("dry_bulk_import", 0) for v in out.values()), 135.0)
        self.assertEqual(out["CHN_QD"]["dry_bulk_import"], 135.0)
        self.assertEqual(out["CHN_QD"]["names"], ["Dongjiakou", "Qingdao Port"])

    def test_no_chinese_port_gets_more_dry_bulk_than_it_handled(self):
        data = json.loads(b.OUTPUT_PATH.read_text(encoding="utf-8"))
        dry = {s["id"] for s in CONFIG["segments"] if s["group"] == "dry_bulk"}
        used = {}
        for p in data["pairs"]:
            if p["destination"] == "CHN" and p["segment"] in dry:
                for m in p.get("mix", []):
                    q = m.get("to_port", p["to_port"])
                    used[q] = used.get(q, 0) + m["sea_t"] / 1e6
        for port, t in used.items():
            self.assertLess(t, 1.15 * data["port_observed"]["ports"][port]["dry_bulk_import"], port)

    def test_qatar_lng_follows_the_importer(self):
        rows = [row("2024", "271111", "634", "410", "X", 15_100_000), row("2025", "271111", "410", "634", "M", 7_000_000), row("2024", "271111", "634", "50", "X", 3_800_000)]
        pairs = b.matrix(CONFIG, rows)["pairs"]
        self.assertEqual(pairs[("lng", "QAT", "KOR")]["t"], 7_000_000)
        self.assertEqual(pairs[("lng", "QAT", "BGD")]["t"], 3_800_000)  # no importer report

    def test_oil_declared_at_a_silly_price_is_reweighed(self):
        rows = [row("2025", "2709", str(i), "156", "X", 1_000_000, usd=500_000_000) for i in range(1, 11)]
        bad = row("2025", "2709", "764", "360", "M", 43_000_000, usd=1_400_000_000)      # 33 USD/t
        iron = row("2025", "2601", "764", "360", "M", 43_000_000, usd=1_000_000)          # solids are left alone
        out, fixed = b.repair_weights(CONFIG, rows + [bad, iron])
        self.assertEqual([(r["reporter"], r["used_t"]) for r in fixed], [("764", 2_800_000)])
        self.assertEqual(out[-1], iron)
        self.assertEqual(out[:10], rows)

    def test_every_harvest_region_is_in_the_calendar(self):
        stages = json.loads(b.CROP_STAGES_PATH.read_text(encoding="utf-8"))
        for row, ask in zip(b.harvests(CONFIG, stages), CONFIG["harvest_regions"], strict=True):
            self.assertEqual((row["segment"], row["country"], len(row["windows"])), (ask["segment"], ask["country"], len(ask["regions"])))

    def test_valemax_only_sails_to_ports_that_take_it(self):
        to_qd = b.port_class_mix(CONFIG, "iron_ore", "capesize", "BRA_ITQ", "CHN_QD")
        self.assertAlmostEqual(to_qd["vloc"], 0.8)
        self.assertEqual(b.port_class_mix(CONFIG, "iron_ore", "capesize", "BRA_ITQ", "KOR"), {"capesize": 1.0})
        self.assertIsNone(b.neighbour_class(CONFIG, "capesize", 1, "iron_ore", ("AUS_PHE", "CHN_QD")))

    def test_published_file_keeps_tonnes_and_names_ports(self):
        data = json.loads(b.OUTPUT_PATH.read_text(encoding="utf-8"))
        lanes = {l["key"]: l for l in json.loads(b.LANES_PATH.read_text(encoding="utf-8"))["lanes"]}
        split = [p for p in data["pairs"] if p.get("split")]
        self.assertTrue(split)
        for p in split:
            self.assertAlmostEqual(sum(m["sea_t"] for m in p["mix"]) / p["sea_t"], 1.0, 4)
            self.assertAlmostEqual(sum(m["share"] for m in p["mix"]), 1.0, 2)
            for m in p["mix"]:
                self.assertEqual({m["from_port"], m["to_port"]}, {lanes[m["lane"]]["a"], lanes[m["lane"]]["b"]})
        # Port Hedland - Qingdao is about 3,500 nm in published tables; Tubarao - Qingdao about 11,000.
        self.assertAlmostEqual(lanes["AUS_PHE|CHN_QD"]["distance_nm"], 3500, delta=120)
        self.assertAlmostEqual(lanes["BRA_TUB|CHN_QD"]["distance_nm"], 11000, delta=300)
        # Newcastle - Tokyo Bay about 4,300; Richards Bay - Mundra about 3,900.
        self.assertAlmostEqual(lanes["AUS_NEW|JPN"]["distance_nm"], 4300, delta=120)
        self.assertAlmostEqual(lanes["IND_MUN|ZAF_RB"]["distance_nm"], 3900, delta=150)


class TimecharterTests(unittest.TestCase):
    def test_named_routes_then_basin_direction(self):
        self.assertEqual(b.tc_for(CONFIG, "capesize", "BRA", "CHN", "BRA_TUB", "CHN"), "C14")
        self.assertEqual(b.tc_for(CONFIG, "capesize", "AUS", "CHN", "AUS_PHE", "CHN"), "C10_14")
        self.assertEqual(b.tc_for(CONFIG, "capesize", "CAN", "CHN", "CAN_E", "CHN"), "C9_14")
        self.assertEqual(b.tc_for(CONFIG, "capesize", "BRA", "NLD", "BRA_TUB", "NLD"), "C8_14")
        self.assertEqual(b.tc_for(CONFIG, "panamax", "ARG", "CHN", "ARG", "CHN"), "P6_82")
        self.assertEqual(b.tc_for(CONFIG, "supramax", "IDN", "IND", "IDN_KAL", "IND_E"), "S8")
        self.assertEqual(b.tc_for(CONFIG, "supramax", "IDN", "CHN", "IDN_KAL", "CHN"), "S10")
        self.assertIsNone(b.tc_for(CONFIG, "vlcc", "SAU", "CHN", "SAU", "CHN"))
        self.assertIsNone(b.tc_for(CONFIG, "handysize", "USA", "MEX", "USA_NOLA", "MEX"))

    def test_every_tc_route_has_a_basket_and_a_rule(self):
        baskets = {x["id"] for x in CONFIG["tc_baskets"]}
        for r in CONFIG["tc_routes"]:
            self.assertIn(r["basket"], baskets)
            self.assertTrue(("from" in r and "to" in r) or ("from_basin" in r and "to_basin" in r), r["id"])
        self.assertTrue(all(p.get("basin") in ("atl", "pac") for p in CONFIG["ports"]))


class SizeMixTests(unittest.TestCase):
    def test_smaller_observed_ships_move_part_down_one_size(self):
        items = [{"seg": "coal", "a": "AUS_NEW", "b": "JPN", "sea_t": 750_000, "cls": "panamax"},
                 {"seg": "coal", "a": "AUS_NEW", "b": "IND_E", "sea_t": 1_700_000, "cls": "capesize"}]
        # Model: 10 Panamax + 10 Capesize voyages = 122.5k t/call. Observed 100k t/call.
        report = b.calibrate_sizes(CONFIG, items, {("AUS_NEW", "dry_bulk"): {"t_per_call": 100_000, "calls": 500, "portwatch": ["x"]}})
        row = report[0]
        self.assertEqual(row["shift"], -1)
        self.assertEqual(row["model_t_per_call_after"], 100_000)
        self.assertEqual([c for c, _ in items[0]["parts"]], ["panamax", "supramax"])
        self.assertEqual([c for c, _ in items[1]["parts"]], ["capesize", "panamax"])
        self.assertAlmostEqual(sum(p for _, p in items[1]["parts"]), 1.0)

    def test_port_dominated_by_other_cargo_is_left_alone(self):
        items = [{"seg": "crude", "a": "KWT", "b": "CHN", "sea_t": 1_000_000, "cls": "vlcc"}]
        report = b.calibrate_sizes(CONFIG, items, {("KWT", "tanker"): {"t_per_call": 60_000, "calls": 900, "tonnes": 54_000_000, "portwatch": ["x"]}})
        self.assertEqual(report[0]["skipped"], "mixed_port")
        self.assertEqual(items[0]["parts"], [("vlcc", 1.0)])

    def test_thin_sample_and_reference_bias(self):
        # Reference: model Capesize 170k vs observed 136k -> PortWatch reads 0.8 of the truth.
        items = [{"seg": "iron_ore", "a": "AUS_PHE", "b": "CHN", "sea_t": 1_700_000, "cls": "capesize"},
                 {"seg": "coal", "a": "AUS_NEW", "b": "JPN", "sea_t": 750_000, "cls": "panamax"},
                 {"seg": "coal", "a": "COL", "b": "NLD", "sea_t": 1_000_000, "cls": "panamax"}]
        obs = {("AUS_PHE", "dry_bulk"): {"t_per_call": 136_000, "calls": 500, "tonnes": 1_600_000, "portwatch": ["a"]},
               ("AUS_NEW", "dry_bulk"): {"t_per_call": 60_000, "calls": 500, "tonnes": 700_000, "portwatch": ["b"]},
               ("COL", "dry_bulk"): {"t_per_call": 40_000, "calls": 500, "tonnes": 100_000, "portwatch": ["c"]}}
        report = {r["port"]: r for r in b.calibrate_sizes(CONFIG, items, obs)}
        self.assertEqual(report["AUS_PHE"]["skipped"], "reference")
        self.assertEqual(report["AUS_NEW"]["target_t_per_call"], 75_000)   # 60k / 0.8: Panamax already
        self.assertEqual(report["AUS_NEW"]["shift"], 0)
        self.assertEqual(report["COL"]["skipped"], "thin_sample")          # 1.0Mt modelled vs 0.1Mt seen

    def test_port_cap_blocks_moving_up(self):
        self.assertIsNone(b.neighbour_class(CONFIG, "aframax", 1, "crude", ("RUS_BAL", "IND_W")))
        self.assertEqual(b.neighbour_class(CONFIG, "aframax", 1, "crude", ("SAU", "IND_W")), "suezmax")
        self.assertIsNone(b.neighbour_class(CONFIG, "vlcc", 1, "crude", ("SAU", "CHN")))

    def test_no_observation_keeps_one_class(self):
        items = [{"seg": "lng", "a": "QAT", "b": "JPN", "sea_t": 1e6, "cls": "lng"}]
        self.assertEqual(b.calibrate_sizes(CONFIG, items, {}), [])
        self.assertEqual(items[0]["parts"], [("lng", 1.0)])


class BuildTests(unittest.TestCase):
    def test_build_routes_counts_and_exposes_corridors(self):
        lanes = {"corridors": [{"id": "malacca", "name_ko": "말라카", "closure_detour": {"via_ko": "순다"}}],
                 "lanes": [{"key": "AUS_PHE|CHN_YZ", "a": "AUS_PHE", "b": "CHN_YZ", "distance_nm": 3100, "corridors": ["malacca"],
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


class ClassMixTests(unittest.TestCase):
    def test_route_class_mix_splits_qatar_lng(self):
        items = [{"route": "qat_asia_lng", "cls": "qflex", "parts": [("qflex", 1.0)]},
                 {"route": "qat_asia_lng", "cls": "lng", "parts": [("lng", 1.0)]},           # port cap moved it: keep
                 {"route": "blng1", "cls": "lng", "parts": [("lng", 1.0)]},                  # no mix on this route
                 {"route": "usa_ind_coal", "cls": "panamax", "parts": [("supramax", 1.0)]}]  # calibrated down: route mix wins
        b.apply_class_mix(CONFIG, items)
        parts = dict(items[0]["parts"])
        self.assertAlmostEqual(sum(parts.values()), 1.0)
        self.assertEqual(set(parts), {"qmax", "qflex", "lng", "lng_steam"})
        self.assertEqual(items[1]["parts"], [("lng", 1.0)])
        self.assertEqual(items[2]["parts"], [("lng", 1.0)])
        self.assertEqual(dict(items[3]["parts"]), {"panamax": 0.6, "capesize": 0.4})

    def test_every_class_mix_uses_real_classes(self):
        ids = {c["id"] for c in CONFIG["classes"]}
        for r in CONFIG["routes"]:
            for cls in (r.get("class_mix") or {}):
                self.assertIn(cls, ids, r["id"])


if __name__ == "__main__":
    unittest.main()
