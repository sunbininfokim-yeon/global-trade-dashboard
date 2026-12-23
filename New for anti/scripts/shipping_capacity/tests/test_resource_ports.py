"""Full port list for the resource monitor (resource_ports.py)."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from shipping_capacity.resource_ports import COUNTRY_FIX, ResourcePortsClient, build_country, collect, covered_countries, link


def row(pid, bulk=0, calls=20):
    return {"portid": pid, "portname": pid, "latest": 1765497600000, "s_portcalls_dry_bulk": calls, "s_import_dry_bulk": 0, "s_export_dry_bulk": bulk}


class Fake:
    def __init__(self, rows, fail=()):
        self.rows, self.fail, self.chunks = rows, set(fail), []

    def yearly_sums(self, iso3, since):
        if iso3 in self.fail:
            raise RuntimeError("timeout")
        return self.rows.get(iso3, [])

    def register(self, ids):
        self.chunks.append(len(ids))
        return [{"portid": p, "portname": p.upper(), "lat": -32.9, "lon": 151.8, "industry_top1": "Mineral Products"} for p in ids]


class Tests(unittest.TestCase):
    def test_every_port_is_kept_not_a_top_three(self):
        client = Fake({"AUS": [row(f"port{i}", bulk=i * 1e6) for i in range(1, 121)]})
        c = build_country("AUS", client, date(2025, 12, 1))
        self.assertEqual(len(c["ports"]), 120)
        self.assertEqual(client.chunks, [50, 50, 20])
        self.assertEqual(c["ports"][0]["coordinates"], [151.8, -32.9])
        self.assertEqual(list(c["ports"][0]["year"]), ["dry_bulk"])

    def test_idle_port_is_dropped_and_country_without_rows_is_not_zero(self):
        c = build_country("AUS", Fake({"AUS": [row("port1", bulk=5, calls=2), row("port2", bulk=2e6, calls=3)]}), date(2025, 12, 1))
        self.assertEqual([p["portid"] for p in c["ports"]], ["port2"])
        self.assertEqual(build_country("ZMB", Fake({}), date(2025, 12, 1))["status"], "no_ports_in_source")

    def test_failure_or_sudden_emptiness_keeps_previous_entry(self):
        old = {"countries": [{"iso3": "AUS", "status": "fresh", "ports": [{"portid": "port1"}]}, {"iso3": "BRA", "status": "fresh", "ports": [{"portid": "port2"}]}]}
        got = collect(["AUS", "BRA", "CHL"], old, client=Fake({"CHL": [row("port3", bulk=1e6)]}, fail=["AUS"]), today=date(2026, 12, 23), sleep=lambda s: None)
        self.assertEqual({c["iso3"]: c["status"] for c in got["countries"]}, {"AUS": "stale_fallback", "BRA": "stale_fallback", "CHL": "fresh"})
        self.assertIsNone(collect(["AUS"], old, client=Fake({}, fail=["AUS"]), today=date(2026, 12, 23), sleep=lambda s: None))

    def test_spent_budget_saves_what_was_fetched_and_retries_the_rest_first(self):
        ticks = iter([0, 0] + [99] * 50)
        rows = {i: [row(f"port{n}", bulk=1e6)] for n, i in enumerate(["AUS", "BRA", "CHL"], 1)}
        got = collect(["AUS", "BRA", "CHL"], None, client=Fake(rows), today=date(2026, 12, 23), sleep=lambda s: None, clock=lambda: next(ticks), budget=10)
        self.assertEqual(len(got["countries"]), 1)
        self.assertEqual(len(got["errors"]), 2)
        self.assertEqual(got["status"], "partial_with_fallback")

    def test_extra_ship_types_are_a_separate_optional_query(self):
        class C(ResourcePortsClient):
            broken = False

            def _query(self, url, params):
                if "roro" not in params["outStatistics"]:
                    return [row("port1", bulk=5e6)]
                if self.broken:
                    raise RuntimeError("Invalid field")
                return [{"portid": "port1", "s_portcalls_roro": 7, "s_export_roro": 9}]
        c = C()
        self.assertEqual((c.yearly_sums("AUS", date(2025, 12, 1))[0]["s_export_roro"], c.extra_error), (9, None))
        c.broken = True
        self.assertEqual(c.yearly_sums("AUS", date(2025, 12, 1))[0]["s_export_dry_bulk"], 5e6)
        self.assertIn("Invalid field", c.extra_error)

    def test_a_request_that_never_works_stops_early(self):
        client = Fake({}, fail=[f"A{a}{b}" for a in "ABCDEFGHIJ" for b in "ABCDEF"])
        self.assertIsNone(collect(sorted(client.fail), None, client=client, today=date(2026, 12, 23), sleep=lambda s: None))

    def test_misfiled_port_moves_to_its_country_with_the_source_kept(self):
        pid = next(k for k, v in COUNTRY_FIX.items() if v == ("SWE", "NOR"))
        got = collect(["NOR", "SWE"], None, client=Fake({"SWE": [row(pid, bulk=1e6), row("port999999", bulk=1e6)], "NOR": [row("port888888", bulk=1e6)]}),
                      today=date(2026, 12, 23), sleep=lambda s: None)
        by = {c["iso3"]: {p["portid"]: p for p in c["ports"]} for c in got["countries"]}
        self.assertNotIn(pid, by["SWE"])
        self.assertEqual(by["NOR"][pid]["source_iso3"], "SWE")

    def test_covered_countries_and_pointer(self):
        self.assertEqual(covered_countries({"AUS": {"oil": {"status": "ok"}}, "LBN": {"oil": {"status": "not_covered"}}}), ["AUS"])
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d, "country_ports_v1.json"), Path(d, "resource_ports_v1.json")
            a.write_text('{"countries":[]}')
            link(a, b)
            self.assertNotIn("resource_ports", json.loads(a.read_text()))
            b.write_text("{}")
            link(a, b)
            self.assertEqual(json.loads(a.read_text())["resource_ports"], "resource_ports_v1.json")


if __name__ == "__main__":
    unittest.main()
