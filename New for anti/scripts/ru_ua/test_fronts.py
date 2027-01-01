"""The daily front refresh keeps closed years and refuses a broken release."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent))
import fronts


def square(side):
    return [[[[0, 0], [side, 0], [side, side], [0, side], [0, 0]]]]


class UpdateTests(unittest.TestCase):
    def run_update(self, new):
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            stored = {"frontSource": "VIINA", "mines": [1], "grey": {"2025-12-31": [], "2026-12-28": []},
                      "frames": {"2025-12-31": square(9), "2026-11-30": square(10), "2026-12-28": square(10)}}
            (data / "ru_ua_map_v1.json").write_text(json.dumps(stored))
            with mock.patch.object(fronts, "DATA", data), mock.patch.object(fronts, "control", return_value=(new, {d: [] for d in new})) as control:
                try:
                    fronts.update(data, 2027, 2026)
                finally:
                    self.after = json.loads((data / "ru_ua_map_v1.json").read_text())
            control.assert_called_once_with(data, 2027, 2026)

    def test_closed_years_stay_and_the_partial_month_is_replaced(self):
        self.run_update({"2026-11-30": square(10), "2026-12-31": square(10.1), "2027-01-02": square(10.1)})
        self.assertEqual(list(self.after["frames"]), ["2025-12-31", "2026-11-30", "2026-12-31", "2027-01-02"])
        self.assertEqual(self.after["mines"], [1])

    def test_older_or_implausible_release_is_refused(self):
        for new in ({"2026-12-20": square(10)}, {"2026-12-29": square(11)}, {"2026-12-29": square(5)}):
            with self.assertRaises(ValueError):
                self.run_update(new)
            self.assertIn("2026-12-28", self.after["frames"])


if __name__ == "__main__":
    unittest.main()
