"""A later run in the issue window fills only the targets an earlier run missed."""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import publish_semis_xmarket as pub  # noqa: E402


def _fake_mod(available):
    m = types.SimpleNamespace(TARGETS=["A", "B"], NAMES={}, GROUPS_KO={})
    m.panel = lambda directory, today: {"A": None, "B": None}
    m.validate = lambda f: ({}, {})
    m.forecast = lambda f, day, v: (({"opening_up": 0.6}, ["x"]) if available[0] else (None, None))
    return m


class FillMissingTargets(unittest.TestCase):
    def test_first_issue_stands_and_missing_target_is_filled(self):
        avail = [True]
        mod = _fake_mod(avail)
        calls = []

        def forecast(f, day, v):
            calls.append(f)
            return mod.forecast(f, day, v)

        fake = types.SimpleNamespace(**vars(mod))
        fake.forecast = forecast
        day = pd.Timestamp("2026-12-11")
        old_conf, old_window, old_cal = pub.CONF["to_kr"], pub._window, pub._target_cal
        pub.CONF["to_kr"] = dict(old_conf, mod=fake)
        pub._window = lambda engine, m, now, today: day
        pub._target_cal = lambda engine, m, d: (None, pd.DatetimeIndex([]))
        try:
            prev = {"schema_version": old_conf["schema"], "validation": {"A": {}, "B": {}},
                    "rows": [{"date": "2026-12-11", "kind": "live", "as_of": "2026-12-11T07:00+09:00",
                              "p": {"A": {"opening_up": 0.3}}}]}
            now = pd.Timestamp("2026-12-11 08:00", tz="Asia/Seoul")
            public, private = pub.run("to_kr", Path("."), now, prev, {}, with_validation=False)
        finally:
            pub.CONF["to_kr"], pub._window, pub._target_cal = old_conf, old_window, old_cal
        row = public["rows"][0]
        self.assertEqual(row["p"]["A"], {"opening_up": 0.3})      # first issue kept
        self.assertEqual(row["p"]["B"], {"opening_up": 0.6})      # gap filled
        self.assertEqual(row["as_of"], "2026-12-11T07:00+09:00")
        self.assertEqual(len(calls), 1)                            # A not recomputed
        self.assertEqual(private["issued"]["2026-12-11"], {"B": ["x"]})


if __name__ == "__main__":
    unittest.main()
