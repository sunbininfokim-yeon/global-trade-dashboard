import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "preopen_local"))
import preopen_inputs as inputs
import preopen_local  # noqa: F401  import must have no side effects

HEAD = ["일자", "기관", "기타법인", "개인", "외국인", "전체"]


class ToCsv(unittest.TestCase):
    def test_matches_repo_layout(self):
        got = inputs.to_csv([HEAD, ["2026/12/17", 1, 2, 3, 4, 10]], "2026-12-17")
        self.assertEqual(got.decode("utf-8-sig"), ",".join(HEAD) + "\n2026-12-17,1,2,3,4,10\n")

    def test_refuses_wrong_day_and_bad_total(self):
        for row in (["2026/12/16", 1, 2, 3, 4, 10], ["2026/12/17", 1, 2, 3, 4, 99], ["2026/12/17", None, 2, 3, 4, 10]):
            with self.assertRaises(ValueError):
                inputs.to_csv([HEAD, row], "2026-12-17")


class UsPair(unittest.TestCase):
    alt = {"2026-12-17": 10.0, "2026-12-18": 11.0, "2026-12-21": 12.0, "2026-12-22": 13.0}
    yahoo = {"2026-12-17": 10.0, "2026-12-18": 11.0, "2026-12-21": 12.0}

    def pair(self, yahoo=None, events=(), alt=None):
        return inputs.us_pair("MU", "2026-12-21", "2026-12-22", yahoo or self.yahoo, events, alt or self.alt)

    def test_fills_missing_day(self):
        self.assertEqual([r["close"] for r in self.pair(events=["2026-12-21"])], [12.0, 13.0])

    def test_refuses_dividend_mismatch_or_thin_check(self):
        for kw in ({"events": ["2026-12-22"]}, {"yahoo": {**self.yahoo, "2026-12-18": 11.5}},
                   {"yahoo": {"2026-12-17": 10.0}}, {"alt": {k: v for k, v in self.alt.items() if k != "2026-12-22"}}):
            with self.assertRaises(ValueError):
                self.pair(**kw)


if __name__ == "__main__":
    unittest.main()
