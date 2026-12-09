from __future__ import annotations

import json
import unittest

from build_us_cpi_api_history import _format_pct
from macro_monitor.cpi.api import build_cpi_api_history, configured_series_ids, fetch_series


class _Response:
    def __init__(self, payload: dict):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


class TestCpiApi(unittest.TestCase):
    def test_lagged_supplemental_series_does_not_hold_back_current_coverage(self):
        config = {"source": {}, "series": [
            {"id": "all_items", "series_id": "CUSR0000SA0"},
            {"id": "inpatient", "series_id": "CUUR0000SS5702", "coverage_optional": True},
        ]}
        out = build_cpi_api_history(config, {
            "CUSR0000SA0": {"data": [{"year": "2026", "period": "M10", "value": "110"}]},
            "CUUR0000SS5702": {"data": [{"year": "2026", "period": "M09", "value": "100"}]},
        })
        self.assertEqual(out["coverage"]["latest_reference_period"], "2026-10")
        self.assertEqual(out["series"][1]["observations"][-1]["date"], "2026-09")

    def test_registered_fetch_keeps_every_series_when_over_batch_limit(self):
        ids = [f"test_cpi_{i}" for i in range(195)]
        batches = []

        def opener(request, timeout):
            payload = json.loads(request.data)
            self.assertTrue(payload["catalog"])
            self.assertEqual((payload["startyear"], payload["endyear"]), ("2011", "2026"))
            batch = payload["seriesid"]
            batches.append(batch)
            return _Response({"status": "REQUEST_SUCCEEDED", "Results": {
                "series": [{"seriesID": sid, "data": []} for sid in batch],
            }})

        result = fetch_series(ids, registration_key="test-only", start_year=2011,
                              end_year=2026, opener=opener)
        self.assertEqual([len(batch) for batch in batches], [50, 50, 50, 45])
        self.assertEqual(list(result), ids)

    def test_companion_series_is_fetched_once_and_normalized_separately(self):
        config = {"source": {}, "series": [
            {"id": "pair", "series_id": "CUSR0000SAF11", "unadjusted_series_id": "CUUR0000SAF11"},
            {"id": "nsa", "series_id": "CUUR0000SAF11"},
        ]}
        ids = configured_series_ids(config)
        self.assertEqual(ids, ["CUSR0000SAF11", "CUUR0000SAF11"])
        response = {sid: {"data": [{"year": "2026", "period": "M10", "value": str(100 + idx)}]}
                    for idx, sid in enumerate(ids)}
        focus = build_cpi_api_history(config, response)["series"][0]
        self.assertEqual(focus["observations"][0]["index"], 100)
        self.assertEqual(focus["unadjusted_observations"][0]["index"], 101)
        self.assertEqual(_format_pct(None), "n/a")

    def test_unregistered_fetch_splits_to_ten_year_windows(self):
        requests = []

        def opener(request, timeout):
            self.assertEqual(timeout, 45)
            payload = json.loads(request.data)
            requests.append(payload)
            year = payload["endyear"]
            return _Response({
                "status": "REQUEST_SUCCEEDED",
                "message": [],
                "Results": {"series": [{
                    "seriesID": "CUSRTEST",
                    "data": [{"year": year, "period": "M01", "value": "100"}],
                }]},
            })

        result = fetch_series(
            ["CUSRTEST"], registration_key="", start_year=2011, end_year=2026, opener=opener,
        )
        self.assertEqual([(row["startyear"], row["endyear"]) for row in requests], [("2011", "2020"), ("2021", "2026")])
        self.assertTrue(all("registrationkey" not in row and "catalog" not in row for row in requests))
        self.assertEqual(len(result["CUSRTEST"]["data"]), 2)


if __name__ == "__main__":
    unittest.main()
