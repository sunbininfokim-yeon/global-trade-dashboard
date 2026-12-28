import json
import unittest
from collections import Counter

from port_terminals import DATA, MAX_KM, OUTPUT, SOURCES, STATUS, build, capacity, km


def unit(**change):
    return {**dict(source="gctt", cargo="coal", terminal="T1", unit="U1", name="Pier", unit_name=None, country="Australia",
                   status="operating", direction=["export"], capacity=dict(value=5, unit="Mt/y"), handles="Coal",
                   start_year=None, owner=None, point=(150.0, -20.0), accuracy="exact"), **change}


PORTS = {"countries": [{"iso3": "AUS", "ports": [{"portid": "p1", "coordinates": [150.05, -20.0]}]},
                       {"iso3": "NZL", "ports": [{"portid": "p2", "coordinates": [150.0, -20.0]}]}]}
CROSS = {"Australia": "AUS"}


class PortTerminalTests(unittest.TestCase):
    def run_build(self, *rows):
        return build(rows, CROSS, PORTS)

    def test_missing_capacity_is_not_zero(self):
        for value in (None, "*", "-", 0, True):
            self.assertIsNone(capacity(value, "Mt/y"))
        self.assertNotIn("capacity", self.run_build(unit(capacity=None))["ports"]["p1"][0]["units"][0])

    def test_link_stays_in_the_country_and_within_the_limit(self):
        self.assertEqual(list(self.run_build(unit())["ports"]), ["p1"])
        far = self.run_build(unit(point=(151.0, -20.0)))
        self.assertEqual((far["ports"], far["unlinked"][0]["iso3"]), ({}, "AUS"))

    def test_phases_stay_separate_and_dead_projects_are_left_out(self):
        result = self.run_build(unit(), unit(unit="U2", status="proposed"), unit(unit="U3", status="cancelled"))
        self.assertEqual([u["id"] for u in result["ports"]["p1"][0]["units"]], ["U1", "U2"])
        self.assertEqual(result["summary"]["coal"]["left_out"], {"cancelled": 1})
        with self.assertRaises(ValueError):
            self.run_build(unit(), unit())

    def test_unknown_place_is_not_guessed(self):
        result = self.run_build(unit(point=("-", "-")), unit(unit="U2", country=None))
        self.assertEqual((result["ports"], result["unlinked"]), ({}, []))

    def test_published_file(self):
        data = json.loads((DATA / OUTPUT).read_bytes())
        ports = {p["portid"]: (c["iso3"], p["coordinates"]) for c in
                 json.loads((DATA / "resource_ports_v1.json").read_bytes())["countries"] for p in c["ports"]}
        seen, count = set(), Counter()
        for portid, terminals in data["ports"].items():
            if portid not in ports:
                continue  # The weekly port refresh can drop a port. The map then has nothing to attach to.
            for t in terminals:
                iso, point = ports[portid]
                self.assertEqual(t["iso3"], iso)
                self.assertLessEqual(t["km"], MAX_KM)
                self.assertAlmostEqual(t["km"], km(t["coordinates"], point), delta=.06)
                self.assertIn(t["accuracy"], ("exact", "approximate"))
                count[t["cargo"]] += 1
                for u in t["units"]:
                    self.assertNotIn((t["source"], u["id"]), seen)
                    seen.add((t["source"], u["id"]))
                    self.assertEqual(u["status"], STATUS[u["status_raw"]])
                    if "capacity" in u:
                        self.assertGreater(u["capacity"]["value"], 0)
        for cargo, n in count.items():
            self.assertLessEqual(n, data["summary"][cargo]["linked"])
        self.assertEqual({k: v["sha256"] for k, v in data["sources"].items()}, {k: v["sha256"] for k, v in SOURCES.items()})
        self.assertEqual({v["license"] for v in data["sources"].values()}, {"CC BY 4.0"})


if __name__ == "__main__":
    unittest.main()
