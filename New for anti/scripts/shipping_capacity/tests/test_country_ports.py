"""Representative ports per economy by cargo type (country_ports.py)."""

from __future__ import annotations

import unittest
from datetime import date

from shipping_capacity.country_ports import build_country, collect, pick_ports


def row(pid, name, container=0, bulk=0, tanker=0, calls=10):
    return {"portid": pid, "portname": name, "latest": 1765497600000,
            "s_portcalls_container": calls, "s_import_container": container / 2, "s_export_container": container / 2,
            "s_portcalls_dry_bulk": calls, "s_import_dry_bulk": bulk * 0.9, "s_export_dry_bulk": bulk * 0.1,
            "s_portcalls_tanker": calls, "s_import_tanker": tanker / 2, "s_export_tanker": tanker / 2}


KOREA = [row("port1065", "Busan", container=130e6, bulk=5e6, tanker=8e6),
         row("port432", "Gwangyang", container=25e6, bulk=70e6, tanker=95e6),
         row("port1338", "Ulsan", container=1e6, bulk=8e6, tanker=120e6),
         row("port494", "Incheon", container=7e6, bulk=17e6, tanker=28e6),
         row("port9", "Tiny", container=0.5e6, bulk=0.1e6, tanker=0.1e6)]


class FakeClient:
    def __init__(self, rows=KOREA, fail=()):
        self.rows, self.fail = rows, set(fail)

    def yearly_sums(self, iso3, since):
        if iso3 in self.fail:
            raise RuntimeError("PortWatch timeout")
        return self.rows

    def register(self, ids):
        return [{"portid": p, "portname": p.upper(), "lat": 35.0, "lon": 129.0, "industry_top1": "Mineral Products",
                 "industry_top2": "Metals", "share_country_maritime_import": 17.35, "share_country_maritime_export": 30.77} for p in ids]

    def facts(self, ids):
        return [{"portid": "port1065", "portfact": "Largest export port in the economy"}]


class PickTests(unittest.TestCase):
    def test_each_type_ranks_by_tonnes_and_drops_slivers(self):
        totals, picks = pick_ports(KOREA)
        self.assertEqual(picks["container"], ["port1065", "port432", "port494"])
        self.assertEqual(picks["dry_bulk"][0], "port432")
        self.assertEqual(picks["tanker"][:2], ["port1338", "port432"])
        # Under 3% of the country's tonnes for every type: never listed.
        self.assertNotIn("port9", {p for ids in picks.values() for p in ids})
        self.assertEqual(totals["container"], round(130e6 + 25e6 + 1e6 + 7e6 + 0.5e6))


class BuildTests(unittest.TestCase):
    def test_port_carries_roles_tonnes_register_and_facts(self):
        c = build_country("KOR", FakeClient(), date(2025, 12, 1))
        busan = next(p for p in c["ports"] if p["portid"] == "port1065")
        self.assertEqual(busan["roles"], ["container"])
        self.assertEqual(busan["rank"], {"container": 1})
        self.assertEqual(busan["year"]["container"]["import_t"], 65_000_000)
        self.assertEqual(busan["industries"], ["Mineral Products", "Metals"])
        self.assertEqual(busan["facts"], ["Largest export port in the economy"])
        self.assertEqual(c["latest_date"], "2025-12-12")
        gwangyang = next(p for p in c["ports"] if p["portid"] == "port432")
        self.assertEqual(set(gwangyang["roles"]), {"container", "dry_bulk", "tanker"})

    def test_failed_country_keeps_previous_and_total_failure_writes_nothing(self):
        countries = [{"iso3": "KOR", "name_ko": "한국"}, {"iso3": "JPN", "name_ko": "일본"}]
        previous = {"countries": [{"iso3": "JPN", "status": "fresh", "ports": []}]}
        out = collect(countries, previous, client=FakeClient(fail={"JPN"}), today=date(2026, 12, 16), sleep=lambda s: None)
        self.assertEqual(out["status"], "partial_with_fallback")
        self.assertEqual({c["iso3"]: c["status"] for c in out["countries"]}, {"KOR": "fresh", "JPN": "stale_fallback"})
        self.assertIsNone(collect(countries, None, client=FakeClient(fail={"KOR", "JPN"}), today=date(2026, 12, 16), sleep=lambda s: None))


if __name__ == "__main__":
    unittest.main()
