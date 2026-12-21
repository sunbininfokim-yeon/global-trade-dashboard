from collections import Counter
import copy
import unittest

from review_queue import ACTIONS, QUEUE_PATH, assemble, swap_checks
from validate import DATA, load_bundle, validate


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.records = {"f": dict(name="Field", country_iso3="KWT", shared_with=["SAU"],
                                  geo_check="mismatch", source={"release": "2026-03"},
                                  location=dict(lon=47.9, lat=28.4))}
        self.audit = dict(boundary_regions=dict(KWT="Western Asia", IRN="Southern Asia",
                                                SAU="Western Asia"),
                          invalid_coordinates=[], swap_checks={}, missing_points=[],
                          mismatches=[dict(id="f", map_id="IRN", reason="offshore_other")])
        self.decision = dict(id="f", decision="shared", related_iso3=["SAU"],
                             reviewer="reviewer", note="test only", decided_at="2026-12-19")

    def test_decisions_survive_next_release(self):
        original = copy.deepcopy(self.records)
        pending, links = assemble(self.records, self.audit, [], {})
        self.assertEqual(links["f"], ["IRN", "SAU"])
        prior = {"f": pending["pending"][0]}
        for action in ACTIONS:
            row = dict(self.decision, decision=action)
            first, _ = assemble(self.records, self.audit, [row], prior)
            self.assertEqual(first["pending"], [])
            self.assertEqual(first["decided"][0]["decision"], action)
            future = {"f": dict(self.records["f"], source={"release": "2027-01"})}
            again, _ = assemble(future, self.audit, [row], {"f": first["decided"][0]})
            self.assertEqual(again, first)
            self.assertEqual(again["decided"][0]["first_seen_release"], "2026-03")
        self.assertEqual(self.records, original)

    def test_reject_ambiguous_or_stale_decisions(self):
        d = self.decision
        for patch in (dict(id="bad"), dict(related_iso3=["KWT"]), dict(related_iso3=["NE:ATC"]),
                      dict(related_iso3=[]), dict(reviewer=" "), dict(note=""),
                      dict(decision="move"), dict(decided_at="2026-13-01")):
            with self.assertRaises(ValueError):
                assemble(self.records, self.audit, [dict(d, **patch)], {})
        with self.assertRaises(ValueError):
            assemble(self.records, self.audit, [d, d], {})
        queue, _ = assemble(self.records, self.audit, [d], {})
        self.records["f"]["location"]["lat"] = 20.0
        with self.assertRaisesRegex(ValueError, "evidence changed"):
            assemble(self.records, self.audit, [d], {"f": queue["decided"][0]})

    def test_unassigned_area_is_not_an_iso_code(self):
        self.audit["mismatches"][0]["map_id"] = "NE:ATC"
        _, links = assemble(self.records, self.audit, [], {})
        self.assertEqual(links["f"], ["SAU"])

    def test_swap_is_diagnostic_only(self):
        class Probe:
            def check(self, iso, point, threshold):
                return ("ok" if point["lon"] == 144 and point["lat"] == -38 else "mismatch"), {}
        row = dict(id="f", Latitude=144, Longitude=-38)
        for value, expected in [(144, True), (145, False), (181, False), ("144,", None)]:
            raw = dict(row, Latitude=value)
            self.assertIs(swap_checks([raw], self.records, Probe())["f"], expected)
            self.assertEqual(raw["Latitude"], value)


class ReviewSnapshotTests(unittest.TestCase):
    def test_exact_partition_and_no_inferred_coordinates(self):
        files = load_bundle(DATA)
        queue = files[QUEUE_PATH]
        audit = files["audit/geo_check_report.json"]
        ids = {r["id"] for r in audit["mismatches"]} | set(audit["missing_points"])
        all_rows = queue["pending"] + queue["decided"]
        self.assertEqual(Counter(r["id"] for r in all_rows), Counter(ids))
        self.assertEqual(len(ids), 714)
        self.assertEqual(Counter(audit["swap_checks"].values()), {True: 1, None: 3})
        swapped, = [r for r in all_rows if r["reason"] == "coords_swapped_candidate"]
        self.assertEqual((swapped["id"], swapped["lon"], swapped["lat"]), ("gem-gcmt:M5576", None, None))
        self.assertTrue(all(r["first_seen_release"] and r["region"] for r in all_rows))
        self.assertEqual(files["manifest.json"]["review_required"], bool(queue["pending"]))

    def test_tampered_queue_fails_static_validation(self):
        files = load_bundle(DATA)
        files[QUEUE_PATH]["pending"].pop()
        with self.assertRaisesRegex(ValueError, "review items"):
            validate(files)
