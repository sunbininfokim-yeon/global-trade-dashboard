"""Joins need a name or a well number, and a published figure keeps its sign."""
import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import norway_sodir as N  # noqa: E402
import site_fixes  # noqa: E402


def gem(uid, name, **detail):
    return dict(id=uid, name=name + " Oil and Gas Field (Norway)", detail=detail)


def found(uid, name, well):
    return uid, dict(dscName=name, wlbName=well)


class Joins(unittest.TestCase):
    fields = {"1": dict(fldName="TROLL", fldNpdidField="1")}
    discoveries = dict([found("10", "35/10-10 S (Carmen)", "35/10-10 S"), found("11", "6507/8-9 (Carmen)", "6507/8-9"),
                        found("12", "35/2-1 (Peon)", "35/2-1"), found("13", "6507/2-6 (Kaneljo)", "6507/2-6")])

    def joined(self, *rows):
        return {k: v[:2] for k, v in N.link(rows, self.fields, self.discoveries).items()}

    def test_name_and_well_number(self):
        self.assertEqual(self.joined(gem("a", "Troll"), gem("b", "35/10-10 S (Carmen)"), gem("c", "Peon"), gem("d", "6507/2-6 (Storjo)")),
                         {"a": ("field", "1"), "b": ("discovery", "10"), "c": ("discovery", "12"), "d": ("discovery", "13")})

    def test_shared_or_unknown_name_is_left_open(self):
        self.assertEqual(self.joined(gem("a", "Carmen"), gem("b", "Nowhere")), {})

    def test_one_record_cannot_serve_two_facilities(self):
        with self.assertRaises(ValueError):
            self.joined(gem("a", "Peon"), gem("b", "35/2-1 (Peon)"))


class Figures(unittest.TestCase):
    def test_signs_and_blanks(self):
        self.assertEqual([N.number(x) for x in ("(0.03)", "0.00", "1.5", "")], [-0.03, 0.0, 1.5, None])

    def test_norwegian_share(self):
        say = "The Norwegian share of the field {} per cent and the rest is British."
        self.assertEqual([N.norwegian_share(say.format(x)) for x in ("is 5.51", "was 22.2", "is seven")], [5.51, 22.2, 7.0])
        self.assertIsNone(N.norwegian_share("The water depth is 70 metres."))

    def test_output(self):
        series = {f"{y}-{m:02}": [1.0, 0.0, 0.0, -0.5, 0.5] for y in (2024, 2025) for m in range(1, 13)}
        out = N.output(series)
        self.assertEqual(out["annual"][0], [2024, 12, 12.0, 0.0, 0.0, -6.0, 6.0])
        self.assertEqual(out["recent"]["now"][-1], 6.0)
        del series["2024-05"]
        self.assertNotIn("recent", N.output(series), "a missing month stops the comparison")

    def test_unlike_figures_are_not_compared(self):
        rec = dict(kind="field", annual=[[2025, 12, 1, 0, 0, 0, 1], [2026, 3, 1, 0, 0, 0, 1]], last="2026-03", _versions={})
        metric = lambda **k: dict(dict(basis="oil / production", unit="million Sm³/y", year=2025, value=1), **k)
        run = lambda m: N.differences(dict(metrics=[m]), rec)
        self.assertEqual(run(metric())[1], 1)
        self.assertEqual(run(metric(value=2))[0][0]["sodir"], 1)
        for odd in (metric(unit="bbl/d"), metric(year=2026), metric(basis="oil / 5F")):
            diff, same, skipped = run(odd)
            self.assertEqual((diff, same, len(skipped)), ([], 0, 1))


class Refresh(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc = json.loads(N.OUT.read_text(encoding="utf8"))

    def test_a_new_sync_date_alone_is_not_a_change(self):
        new = copy.deepcopy(self.doc)
        new.update(synced="2099-01-01", receipts={})
        self.assertTrue(N.same(self.doc, new))
        self.assertEqual(N.changes(self.doc, new, {}), [])

    def test_status_plan_and_revised_month_are_reported(self):
        new = copy.deepcopy(self.doc)
        k = next(k for k, r in new["fields"].items() if r["name"] == "TROLL")
        r = new["fields"][k]
        r["status"] = "Shut down"
        r["pdo"].append(["2099-01-01", "PDO", "Test"])
        r["monthly"][3][1] += 1
        self.assertFalse(N.same(self.doc, new))
        text = "\n".join(N.changes(self.doc, new, {k: "Troll"}))
        for part in ("Troll: 상태가 Producing에서 Shut down", "2099-01-01 · PDO · Test", r["monthly"][3][0]):
            self.assertIn(part, text)

    def test_register_overtaking_the_well_file_is_listed(self):
        row = dict(wlbWellboreName="25/9-5 S", wlbNpdidWellbore="10650", wlbStatus="P&A", wlbContent="DRY", wlbDiscovery="",
                   wlbEntryDate="06.12.2026", wlbCompletionDate="", wlbEntryYear="2026", wlbPurpose="WILDCAT")
        known = dict(id="10650", iso="NOR", name="25/9-5 S", raw="DRILLING", content="", discovery="", start="2026-12-06", end=None)
        tables = dict(wellbore_exploration_all=[row, {**row, "wlbWellboreName": "1/1-1", "wlbNpdidWellbore": "1"},
                                                {**row, "wlbNpdidWellbore": "2", "wlbEntryYear": "2025"}], wellbore_co2_storage=[])
        found = N.well_changes(tables, dict(areas=[known]))
        self.assertEqual(found[:2], [["25/9-5 S", "상태", "DRILLING", "P&A"], ["25/9-5 S", "내용물", "없음", "DRY"]])
        self.assertEqual([f[:2] for f in found[2:]], [["1/1-1", "새 시추공"]])


class Misplaced(unittest.TestCase):
    def test_published_point_is_the_fix_and_keeps_the_original(self):
        sites = {f["id"]: f for f in json.loads(N.GEM.read_text(encoding="utf8"))}
        points = {p[0]: p for p in json.loads((N.GEM.parents[1] / "points/oil_gas.json").read_text(encoding="utf8"))}
        for uid, fix in site_fixes.FIXES.items():
            f = sites[uid]
            self.assertEqual((f["location"]["lon"], f["location"]["lat"]), fix["point"])
            self.assertEqual(points[uid][3:5], [round(v, 3) for v in fix["point"]])
            before = copy.deepcopy(f)
            before["location"].update(before["detail"]["location_raw"])
            for k in ("location_source_key", "location_source_id", "location_name", "location_raw"):
                del before["detail"][k]
            site_fixes.apply(before)
            self.assertEqual(before, f)
            with self.assertRaises(ValueError):
                site_fixes.apply(before)  # GEM's point is no longer the one reviewed


if __name__ == "__main__":
    unittest.main()
