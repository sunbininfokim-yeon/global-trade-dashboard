"""Joins need a name or a well number, and a published figure keeps its sign."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import norway_sodir as N  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
