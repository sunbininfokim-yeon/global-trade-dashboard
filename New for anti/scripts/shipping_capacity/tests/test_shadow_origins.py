"""Iran and Venezuela flows: EIA rows, buyers' Comtrade filings, kept parts, hand-copied reports."""

from __future__ import annotations

import contextlib
import io
import json
import re
import tempfile
import unittest
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from shipping_capacity import shadow_origins as s

F = {"duoarea": "NUS-NVE", "product": "EPC0", "process": "IM0"}


def eia(*rows):
    return {"response": {"data": [{**F, "period": p, "units": u, "value": v} for p, u, v in rows]}}


def row(year, reporter, partner, kg, hs="2709", flow="M"):
    return {"year": year, "hs": hs, "reporter": reporter, "partner": partner, "flow": flow, "net_wgt_kg": kg}


class EiaTest(unittest.TestCase):
    def test_keeps_the_daily_rate_oldest_first(self):
        got = s.parse_eia(eia(("2026-08", "MBBL", "20305"), ("2026-08", "MBBL/D", "655"), ("2026-07", "MBBL/D", 701), ("2026-06", "MBBL/D", None)))
        self.assertEqual(got, [{"month": "2026-07", "kbd": 701.0}, {"month": "2026-08", "kbd": 655.0}])

    def test_refuses_other_series_and_odd_shapes(self):
        bad = eia(("2026-08", "MBBL/D", 655), ("2026-07", "MBBL/D", 701))
        bad["response"]["data"][0]["duoarea"] = "NUS-NCA"
        for payload in (bad, eia(("2026-08", "MBBL/D", 655)), eia(("2026-08", "MBBL/D", 1), ("2026-08", "MBBL/D", 2)),
                        eia(("2026", "MBBL/D", 1), ("2025", "MBBL/D", 2)), eia(("2026-08", "MBBL/D", 20305), ("2026-07", "MBBL/D", 1))):
            with self.assertRaises(ValueError):
                s.parse_eia(payload)

    def test_backs_off_once(self):
        waits = []

        def refuse(url, timeout):
            raise urllib.error.HTTPError(url, 429, "slow down", {}, None)
        with self.assertRaises(urllib.error.HTTPError):
            s.get_json("https://x", opener=refuse, sleep=waits.append)
        self.assertEqual(waits, [60])


class ComtradeTest(unittest.TestCase):
    def test_buyers_by_year(self):
        rows = [row("2025", "842", "862", "7916378178"), row("2025", "699", "862", "1545860000"), row("2025", "156", "643", "1"),
                row("2025", "512", "364", "8"), row("2025", "699", "862", "5", flow="X"), row("2025", "842", "862", "9e9", hs="271012"),
                row("2024", "699", "643", "1")]
        got = s.comtrade_imports(rows, {"842": "미국", "699": "인도"})
        self.assertEqual([(b["name_ko"], b["tonnes"]) for b in got["VEN"]["2025"]["buyers"]], [("미국", 7916378), ("인도", 1545860)])
        self.assertEqual(got["IRN"]["2025"]["buyers"], [])   # eight kilograms is not a cargo
        self.assertTrue(got["IRN"]["2025"]["china_filed"])
        self.assertFalse(got["IRN"]["2024"]["china_filed"])


class MainTest(unittest.TestCase):
    def test_failed_eia_keeps_months_and_hides_the_key(self):
        months = [{"month": "2026-07", "kbd": 701.0}]
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "x.json"
            out.write_text(json.dumps(s.build({"months": months, "fetched_at": "t", "status": "ok"}, {}, datetime.now(timezone.utc))))
            err = io.StringIO()
            with mock.patch.dict("os.environ", {"EIA_API_KEY": "SECRET"}), \
                 mock.patch.object(s, "get_json", side_effect=OSError("https://x?api_key=SECRET")), \
                 contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(s.main(["--output", str(out)]), 0)
            got = json.loads(out.read_text())
        self.assertEqual((got["eia"]["months"], got["eia"]["fetched_at"], got["eia"]["status"]), (months, "t", "error"))
        self.assertNotIn("SECRET", err.getvalue() + json.dumps(got))
        self.assertTrue(got["comtrade"]["countries"]["VEN"])


class ReportsFileTest(unittest.TestCase):
    def test_every_figure_has_period_source_and_no_shadow_share(self):
        d = json.loads((s.bulk.DATA / "shadow_origin_reports_v1.json").read_text(encoding="utf-8"))
        items = [x for o in d["origins"].values() for x in o.get("items", [])]
        rows = d["origins"]["VEN"]["monthly"]["rows"]
        for x in items + rows:
            self.assertTrue(x.get("period") or x.get("month"))
            self.assertTrue(x["sources"])
            self.assertTrue(all(re.match(r"https://", y["url"]) and y["date"] and y["org"] for y in x["sources"]))
        self.assertEqual([r["month"] for r in rows], sorted({r["month"] for r in rows}))
        for r in rows:
            self.assertLessEqual(sum(r["dest_kbd"].values()), r["total_kbd"])
        self.assertNotIn("shadow_share", json.dumps(d))


if __name__ == "__main__":
    unittest.main()
