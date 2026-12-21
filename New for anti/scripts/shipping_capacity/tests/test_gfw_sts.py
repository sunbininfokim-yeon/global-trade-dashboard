"""GFW STS activity proxy (no network)."""

from __future__ import annotations

import os
import unittest
from datetime import date
from unittest import mock

from shipping_capacity import gfw_sts as g


def ev(start, end, vtype="other_non_fishing", port_km=40, ssvid="1", flag="CMR"):
    return {"start": start, "end": end, "vessel": {"type": vtype, "ssvid": ssvid, "flag": flag}, "distances": {"startDistanceFromPortKm": port_km}}


class GfwTest(unittest.TestCase):
    def test_box_and_window(self):
        poly = g.box(56.9, 24.6, 0.5)
        self.assertEqual(poly["coordinates"][0][0], [56.4, 24.1])
        self.assertEqual(poly["coordinates"][0][0], poly["coordinates"][0][-1])
        self.assertEqual(g.month_span(12, date(2026, 12, 18)), ("2025-12-01", "2026-11-30"))
        self.assertEqual(g.month_span(3, date(2026, 1, 5)), ("2025-10-01", "2025-12-31"))

    def test_sts_like_filters(self):
        self.assertTrue(g.sts_like(ev("2026-10-01T00:00:00Z", "2026-10-02T12:00:00Z")))
        self.assertFalse(g.sts_like(ev("2026-10-01T00:00:00Z", "2026-10-02T12:00:00Z", port_km=3)))       # port anchorage
        self.assertFalse(g.sts_like(ev("2015-01-01T00:00:00Z", "2026-10-02T00:00:00Z")))                   # moored FPSO
        self.assertFalse(g.sts_like(ev("2026-10-01T00:00:00Z", "2026-10-01T01:00:00Z")))                   # too short
        self.assertFalse(g.sts_like(ev("2026-10-01T00:00:00Z", "2026-10-02T00:00:00Z", vtype="fishing")))

    def test_summary_with_sanction_match(self):
        entries = [ev("2026-10-01T00:00:00Z", "2026-10-02T00:00:00Z", ssvid="111"),
                   ev("2026-10-05T00:00:00Z", "2026-10-06T00:00:00Z", ssvid="111"),
                   ev("2026-10-07T00:00:00Z", "2026-10-08T00:00:00Z", ssvid="222", flag="PAN"),
                   ev("2026-11-01T00:00:00Z", "2026-11-01T01:00:00Z", ssvid="333")]   # filtered out
        out = g.summarize(entries, {"111"})
        # quiet area: nobody reaches MIN_VISITS, so the top MIN_LOOKUPS are looked up anyway
        self.assertEqual([(v["ssvid"], v["events"]) for v in out["top_vessels"]], [("111", 2), ("222", 1)])
        self.assertEqual(out["coverage"], {"vessels": 2, "frequent_vessels": 2, "events": 3, "frequent_events": 3, "sanctioned_vessels": 1, "sanctioned_events": 2})

        self.assertEqual(out["monthly"], {"2026-10": {"events": 3, "vessels": 2, "sanctioned_events": 2, "sanctioned_vessels": 1}})
        self.assertEqual(out["top_flags"][0], ("CMR", 2))

    def test_frequent_visitors_and_cache(self):
        entries = [ev(f"2026-10-{d:02d}T00:00:00Z", f"2026-10-{d:02d}T05:00:00Z", ssvid="9") for d in range(1, 7)] + \
                  [ev("2026-10-01T00:00:00Z", "2026-10-01T05:00:00Z", ssvid="8")]
        cfg = {"hotspots": [{"id": "a", "name_ko": "A", "coordinates": [0, 0], "gfw": {"half_deg": 1}}]}
        prev = {"hubs": [{"top_vessels": [{"ssvid": "9", "imo": "9169782", "vessel_class": "tanker", "signals": ["sanctioned"], "looked_up": "2026-12-01"}]}]}
        with mock.patch.object(g, "fetch_area", return_value=entries), mock.patch.object(g, "sanctioned_mmsi", return_value=set()), \
                mock.patch.object(g, "vessel_identity", return_value={}) as look:
            out = g.build(cfg, "t", 12, date(2026, 12, 18), prev)
        v = out["hubs"][0]["top_vessels"]
        self.assertEqual((v[0]["ssvid"], v[0]["vessel_class"], v[0]["signals"]), ("9", "tanker", []))   # delisted -> no flag
        look.assert_called_once()   # only ship 8 (filled in by the MIN_LOOKUPS floor) is new

    def test_paging_and_error(self):
        pages = [(201, {"entries": [ev("2026-10-01T00:00:00Z", "2026-10-02T00:00:00Z")], "nextOffset": 1000}),
                 (201, {"entries": [ev("2026-10-03T00:00:00Z", "2026-10-04T00:00:00Z")], "nextOffset": None})]
        with mock.patch.object(g, "call", side_effect=pages):
            self.assertEqual(len(g.fetch_area("t", g.box(0, 0, 1), "2026-10-01", "2026-10-31", [])), 2)
        self.assertEqual(g.month_windows("2025-12-01", "2026-02-28"), [("2025-12-01", "2025-12-31"), ("2026-01-01", "2026-01-31"), ("2026-02-01", "2026-02-28")])
        with mock.patch.object(g, "call", return_value=(403, "error code: 1010")):
            self.assertEqual(g.fetch_area("t", g.box(0, 0, 1), "2026-10-01", "2026-10-31", []), "HTTP 403")

    def test_build_uses_hotspots_with_gfw_only(self):
        cfg = {"hotspots": [{"id": "a", "name_ko": "A", "coordinates": [10, 0], "gfw": {"half_deg": 1.0}},
                            {"id": "arms", "name_ko": "B", "coordinates": [0, 0]}]}
        seen = []
        def fake(token, geom, start, end, debug):
            seen.append(geom["coordinates"][0][0])
            return [ev("2026-10-01T00:00:00Z", "2026-10-02T00:00:00Z")]
        with mock.patch.object(g, "fetch_area", side_effect=fake), mock.patch.object(g, "sanctioned_mmsi", return_value=set()), \
                mock.patch.object(g, "vessel_identity", return_value={"vessel_class": "tanker"}), mock.patch.object(g, "MIN_VISITS", 1):
            out = g.build(cfg, "t", 12, date(2026, 12, 18))
        self.assertEqual(seen, [[9.0, -1.0]])
        self.assertEqual([h["id"] for h in out["hubs"]], ["a"])
        self.assertEqual(out["hubs"][0]["monthly"]["2026-10"]["events"], 1)
        self.assertEqual(out["hubs"][0]["top_vessels"][0]["vessel_class"], "tanker")

    def test_imo_check_digit(self):
        self.assertTrue(g.imo_valid("9169782"))
        self.assertTrue(g.imo_valid("9074729"))
        self.assertFalse(g.imo_valid("1062525"))
        self.assertFalse(g.imo_valid("12345"))

    def test_vessel_identity_signals(self):
        resp = {"entries": [{
            "registryInfo": [], "registryOwners": [],
            "combinedSourcesInfo": [{"geartypes": [{"name": "TANKER"}], "shiptypes": [{"name": "OTHER_NON_FISHING"}], "bestTonnageGt": [{"value": 89018.9}]}],
            "selfReportedInfo": [
                {"ssvid": "111", "shipname": "OLD NAME", "flag": "PAN", "imo": "9169782", "transmissionDateFrom": "2019-01-01T00:00:00Z"},
                {"ssvid": "620800114", "shipname": "ONYX 2", "flag": "COM", "imo": "9169782", "callsign": "D6A4114", "transmissionDateFrom": "2025-08-17T10:26:55Z"}]}]}
        with mock.patch.object(g, "call", return_value=(200, resp)):
            v = g.vessel_identity("t", "620800114", "2026-11-30", {"IMO9169782"})
        self.assertEqual((v["imo"], v["vessel_class"], v["gt"]), ("9169782", "tanker", 89019))
        self.assertEqual(v["names"], ["OLD NAME", "ONYX 2"])
        self.assertEqual(set(v["signals"]), {"sanctioned", "shadow_flag", "new_identity", "renamed_or_reflagged", "no_registry"})
        with mock.patch.object(g, "call", return_value=(200, {"entries": []})):
            self.assertEqual(g.vessel_identity("t", "1", "2026-11-30", set()), {"lookup_error": "not found"})

    def test_hotspots_file_is_well_formed(self):
        import json
        d = json.loads(g.HOTSPOTS_PATH.read_text(encoding="utf-8"))
        ids = [h["id"] for h in d["hotspots"]]
        self.assertEqual(len(ids), len(set(ids)))
        for h in d["hotspots"]:
            self.assertTrue(h["sources"] and all(s["url"].startswith("https://") for s in h["sources"]), h["id"])
            self.assertTrue(set(h["kinds"]) <= set(d["kinds"]) and h["status"] in d["status"] and set(h["origins"]) <= set(d["origins"]), h["id"])
            lon, lat = h["coordinates"]
            self.assertTrue(-180 <= lon <= 180 and -90 <= lat <= 90)
            for f in h.get("flows", []):
                for k in ("from", "to"):
                    self.assertTrue(f[k] == "@" or f[k] in d["places"] or f[k] in ids, (h["id"], f[k]))
                self.assertIn(f["basis"], d["flow_basis"])

    def test_no_token_skips(self):
        with mock.patch.dict(os.environ, {"GFW_API_TOKEN": ""}):
            self.assertEqual(g.main(["--output", "/nonexistent/x.json"]), 0)


if __name__ == "__main__":
    unittest.main()
