"""Checks on the published files and the builder. No workbook needed."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build_flows as fl  # noqa: E402
import build_korea as kr  # noqa: E402
import build_pipelines as b  # noqa: E402
import geometry as geo  # noqa: E402
from routes_src import CAPACITY_REVIEW, ROUTES  # noqa: E402

DATA = b.OUT


def load(p):
    return json.loads((DATA / p).read_text(encoding="utf-8"))


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.top = load("routes_v1.json")
        cls.shards = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in (DATA / "countries").glob("*.json")}

    def lines(self):
        for r in self.top["routes"]:
            for leg in r["legs"]:
                yield r["key"], r["accuracy"], leg["sea"], leg["path"]
        for r in self.top["others"] + [r for rows in self.shards.values() for r in rows]:
            for sea, path in r.get("legs", []):
                yield r["id"], r["accuracy"], sea, path

    def test_paths_are_valid(self):
        for key, accuracy, sea, path in self.lines():
            self.assertIn(accuracy, b.ACC_ORDER, key)
            self.assertGreaterEqual(len(path), 2, key)
            self.assertTrue(all(-180 <= x <= 180 and -60 <= y <= 84 for x, y in path), key)
            self.assertTrue(all(abs(p[0] - q[0]) < 180 for p, q in zip(path, path[1:])), key)

    def test_review_rows_are_list_only(self):
        rows = {r["id"]: r for shard in self.shards.values() for r in shard}
        review = self.top["route_review"]
        self.assertEqual(review["P0480"], "schematic")
        self.assertEqual(review, {i: r["route_review"] for i, r in rows.items() if "route_review" in r})
        for i, r in rows.items():
            self.assertEqual(i in review, not r.get("legs"), i)
            if r.get("accuracy") == "very_low" or (r["fuel"] != "gas" and r.get("accuracy") == "low"):
                self.assertEqual(review[i], "schematic")
        self.assertFalse(set(review).intersection(r["id"] for r in self.top["others"]))
        for route in self.top["routes"]:
            drawn = {leg["id"] for leg in route["legs"]}
            self.assertEqual(drawn, set(route["gem_ids"]) - set(review))

    def test_sea_is_declared_an_estimate(self):
        self.assertEqual(self.top["sea_basis"], "estimate")
        self.assertIn("추정", self.top["changes_ko"])
        for key, _, sea, _ in self.lines():
            self.assertIn(sea, (0, 1), key)
        for r in self.top["routes"]:
            self.assertEqual(r["has_sea"], any(leg["sea"] for leg in r["legs"]), r["key"])

    def test_known_crossings(self):
        """Published subsea lengths, km. Guards the coastline repair."""
        sea = {r["key"]: sum(geo.km(p, q) for x in r["legs"] if x["sea"] for p, q in zip(x["path"], x["path"][1:])) for r in self.top["routes"]}
        for key, real in {"nord-stream-1": 1224, "turkstream": 1860, "blue-stream": 396, "greenstream": 520, "tap": 105, "medgaz": 210, "langeled": 1166, "bbl": 235}.items():
            self.assertAlmostEqual(sea[key], real, delta=real * .1, msg=key)
        for key in ("druzhba-trunk", "espo", "trans-alaska", "yamal-europe", "urengoy-uzhgorod", "gasbol", "cpc"):
            self.assertEqual(sea[key], 0, key)

    def test_country_index(self):
        index = json.loads((DATA.parent / "resource_monitor/index.json").read_text())
        self.assertFalse(set(self.shards) - set(index))
        for iso, rows in self.shards.items():
            for r in rows:
                self.assertIn(iso, r["countries"])

    def test_geometry_counts(self):
        for iso, rows in self.shards.items():
            self.assertEqual(self.top["geometry_counts"][iso], sum("legs" in r for r in rows))

    def test_counts_and_shards_agree(self):
        self.assertEqual(set(self.shards), set(self.top["country_counts"]))
        for iso, rows in self.shards.items():
            self.assertEqual(len(rows), sum(self.top["country_counts"][iso].values()))
            self.assertEqual(len({r["id"] for r in rows}), len(rows))
        ids = {r["id"] for rows in self.shards.values() for r in rows}
        self.assertEqual(len(ids), sum(s["rows_used"] for s in self.top["sources"].values()))

    def test_no_cancelled_or_shelved(self):
        self.assertFalse({r["status"] for rows in self.shards.values() for r in rows} & b.DROPPED)

    def test_capacity_is_per_segment(self):
        rows = {r["id"]: r for shard in self.shards.values() for r in shard}
        for route in self.top["routes"]:
            for c in route["capacity"]:
                for k in ("capacity", "unit", "bcm"):
                    self.assertEqual(c.get(k), rows[c["id"]].get(k))
            if len(route["capacity"]) > 1 or route.get("capacity_review"):
                self.assertFalse({"boed", "bcm"} & set(route))
            else:
                source = rows[route["capacity"][0]["id"]]
                self.assertEqual(route.get("boed"), source.get("boed"))

    def test_licence_and_source(self):
        for s in self.top["sources"].values():
            self.assertEqual(s["license"], "CC BY 4.0")
            self.assertEqual(len(s["sha256"]), 64)

    def test_risks_are_dated_and_sourced(self):
        found = [k for r in self.top["routes"] for k in r.get("risks", [])]
        self.assertTrue(found)
        for k in found:
            self.assertRegex(k["date"], r"^\d{4}-\d{2}(-\d{2})?$")
            self.assertTrue(k["url"].startswith("https://") and k["source"])


class Builder(unittest.TestCase):
    def test_zero_in_the_source_is_not_shown_as_a_capacity(self):
        for path in (b.OUT / "countries").glob("*.json"):
            for r in json.loads(path.read_text(encoding="utf-8")):
                if r.get("capacity") == 0:
                    self.assertEqual(r["capacity_review"], b.ZERO_CAPACITY)

    def test_blank_capacity_is_missing_not_zero(self):
        row = {"ProjectID": "X", "PipelineName": "n", "Status": "idled", "Capacity": None, "CapacityUnits": "bpd", "CapacityBcm/y": "--", "CapacityBOEd": "--", "Owner": "unknown [unknown %]"}
        d = b.compact(row, "gas", ["RUS"])
        self.assertEqual(d["status"], "idle")
        self.assertFalse({"capacity", "unit", "bcm", "boed", "owner"} & set(d))

    def test_review_list_is_used(self):
        self.assertTrue(set(CAPACITY_REVIEW) <= {i for r in ROUTES for i in r["ids"]})


class Korea(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = load("korea_v1.json")

    def test_published_file_is_what_the_builder_makes(self):
        self.assertEqual(self.d, json.loads(json.dumps(kr.build())))

    def test_schematic_and_without_capacity(self):
        for r in self.d["routes"]:
            self.assertEqual((r["accuracy"], r["countries"]), ("low", ["KOR"]))
            self.assertFalse({"capacity", "bcm", "boed"} & set(r), r["key"])

    def test_stays_in_south_korea(self):
        for r in self.d["routes"]:
            for leg in r["legs"]:
                self.assertTrue(all(126 < x < 129.7 and 33.1 < y < 38.6 for x, y in leg["path"]), r["key"])

    def test_known_places_are_on_the_network(self):
        """Goseong, Mokpo, Gangneung, Busan, Jeju: ends of the network, within 12 km."""
        pts = [p for leg in self.d["routes"][0]["legs"] for p in leg["path"]]
        for name, at in {"goseong": (128.47, 38.38), "mokpo": (126.39, 34.81), "gangneung": (128.88, 37.75), "busan": (129.00, 35.12), "seogwipo": (126.51, 33.27)}.items():
            self.assertLess(min(geo.km(at, p) for p in pts), 12, name)

    def test_drawn_length_is_below_the_official_total(self):
        km = sum(geo.km(p, q) for leg in self.d["routes"][0]["legs"] for p, q in zip(leg["path"], leg["path"][1:]))
        self.assertTrue(3800 < km < self.d["totals"]["trunk_km"], km)


class Flows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = load("flows_v1.json")
        cls.top = load("routes_v1.json")

    def test_keys_exist_and_every_value_is_sourced(self):
        ids = {r["id"] for p in (DATA / "countries").glob("*.json") for r in json.loads(p.read_text(encoding="utf-8"))}
        keys = {r["key"] for r in self.top["routes"]} | ids
        self.assertFalse((set(self.d["published"]) | set(self.d["daily"])) - keys)
        for v in [*self.d["published"].values(), *self.d["borders"]]:
            self.assertRegex(v["period"], r"^\d{4}(-\d{2}-\d{2})?$")
            self.assertIn(v["unit"], ("bcm", "mcm_d", "MMcf_d", "Mt", "Mbbl", "bpd"))
            self.assertTrue(v["url"].startswith("https://") and v["source"] and v["value"] > 0)

    def test_flow_is_plausible_against_capacity(self):
        """Nothing above 1.3x the summed nameplate: catches unit slips."""
        for r in self.top["routes"]:
            v = self.d["published"].get(r["key"])
            if not v or r.get("capacity_review"):
                continue
            size = lambda c: (c.get("bcm") or 0) if r["fuel"] == "gas" else (c.get("capacity") or 0) * {"bpd": 1, "mtpa": 20082}[c["unit"]]  # noqa: E731
            cap = sum(size(c) for c in r["capacity"])
            flow = v["value"] * {"bcm": 1, "mcm_d": .365, "MMcf_d": .0103356, "Mt": 20082, "Mbbl": 1e6 / 365, "bpd": 1}[v["unit"]]
            self.assertLess(flow, cap * 1.3, r["key"])

    def test_daily_history(self):
        pipe = lambda day, v, label="Almería": {"ES": {"pipe": {"label": label, "period": day, "gwh_day": {"physical": v}}}}  # noqa: E731
        h = fl.add_days({"medgaz": {"2026-12-01": 220.0}}, pipe("2026-12-02", 231.04))
        self.assertEqual(h["medgaz"], {"2026-12-01": 220.0, "2026-12-02": 231.0})
        self.assertEqual(fl.add_days(h, pipe("2026-12-03", 1, "Elsewhere")), h)
        self.assertEqual(fl.add_days(h, pipe("2026-12-03", None)), h)
        self.assertNotIn("week", fl.summarise(h["medgaz"]))
        full = fl.summarise({f"2026-12-{d:02d}": 110.0 for d in range(1, 31)})
        self.assertEqual((full["mcm_d"], full["week"]["mcm_d"], full["month"]["days"]), (10.0, 10.0, 30))

    HEAD = "GasDate,FacilityName,FacilityId,FacilityType,Demand,Supply,TransferIn,TransferOut,HeldInStorage,CushionGasStorage,State,LocationName,LocationId,LastUpdated\n"

    def aemo(self, *rows):
        return fl.australia((self.HEAD + "\n".join(rows)).encode(), {"P1153": 3.44})

    def test_aemo_pipeline_flow(self):
        row = "2026/12/30,{n},520047,PIPE,{d},{s},{i},{o},,,NSW,{l},{l},{u}".format
        egp = "Eastern Gas Pipeline"
        good = [row(n=egp, d=10, s=230, i=0, o=0, l=1, u="2026/12/31 08:00:00"), row(n=egp, d=180, s=0, i=0, o=38, l=2, u="2026/12/31 08:00:00")]
        daily, review = self.aemo(*good, "2026/12/30,Iona UGS,1,STOR,0,0,0,0,9,1,VIC,x,3,2026/12/31 08:00:00")
        self.assertEqual((daily["P1153"]["raw"], daily["P1153"]["mcm_d"], review["held"]), (228.0, 6.0, {}))
        # a revision replaces the row it revises
        daily, _ = self.aemo(*good, row(n=egp, d=190, s=0, i=0, o=38, l=2, u="2026/12/31 09:00:00"))
        self.assertEqual(daily["P1153"]["raw"], 238.0)
        self.assertEqual(self.aemo(good[0])[1]["held"], {egp: "unbalanced"})
        self.assertEqual(self.aemo(row(n=egp, d=999, s=999, i=0, o=0, l=1, u="1"))[1]["held"], {egp: "over_capacity"})
        self.assertEqual(self.aemo(row(n="Some New Pipe", d=9, s=9, i=0, o=0, l=1, u="1")), ({}, {"held": {"Some New Pipe": "no_match"}, "unbalanced_days": {}}))
        with self.assertRaises(ValueError):
            fl.australia(b"a,b\n1,2\n", {})

    def test_aemo_failure_keeps_the_last_values(self):
        old = {"daily": {"P1153": {"raw_unit": "TJ", "period": "2026-12-30"}}}
        self.assertEqual(fl.build(old, {})["daily"], old["daily"])

    def test_aemo_names_point_at_australian_gas_lines(self):
        rows = {r["id"]: r for r in load("countries/AUS.json")}
        for name, i in fl.aemo.NAMES.items():
            self.assertEqual(rows[i]["fuel"], "gas", name)
            self.assertEqual(fl.aemo.plain(name), name)


if __name__ == "__main__":
    unittest.main()
