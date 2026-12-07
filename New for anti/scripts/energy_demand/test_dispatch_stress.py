import io
import unittest
from datetime import date, datetime, timedelta, timezone

from dispatch_stress import (complete_winters, edf_events, hourly_power, outage_hours,
                             power_rows, rte_series, southern_winter, year_comparison)
from winter_weather import temperature_validation


class DispatchStressTest(unittest.TestCase):
    def test_only_complete_winters_enter_replay(self):
        self.assertEqual(complete_winters(date(2026, 2, 28)), list(range(2020, 2025)))
        self.assertEqual(complete_winters(date(2026, 3, 1)), list(range(2021, 2026)))

    def test_hourly_generation_requires_complete_intervals(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        intervals = [0, 900, 1800, 3600, 4500, 5400, 6300, 7200]
        payload = {
            "unix_seconds": [int(start.timestamp()) + value for value in intervals],
            "production_types": [{"name": name, "data": [mw] * len(intervals)}
                                 for name, mw in [("Fossil hard coal", 500), ("Fossil brown coal / lignite", 400),
                                                  ("Fossil gas", 800), ("Wind onshore", 250), ("Load", 2300)]],
        }
        rows = list(power_rows(payload, start, start + timedelta(hours=2)))
        self.assertEqual(rows, [(start + timedelta(hours=1), {"coal": .9, "gas": .8, "wind": .25, "load": 2.3})])

    def test_regional_gas_comparison_survives_unreported_coal(self):
        start = datetime(2025, 12, 1, tzinfo=timezone.utc)
        power = []
        weather = {}
        for day in range(90):
            beginning = start + timedelta(days=day)
            cold = day % 4 == 0
            weather[beginning.strftime("%Y%m%d")] = (0 if cold else 10, 5)
            power.extend((beginning + timedelta(hours=hour), {"gas": 4 if cold else 2, "wind": 1 if cold else 3})
                         for hour in range(24))
        rows = southern_winter(power, weather, "Europe/Madrid", "gas", cold_only=False)
        self.assertEqual(rows["valid_hours"], 2160)
        self.assertEqual(rows["actual_gw"]["gas"] - rows["reference_gw"]["gas"], 2)
        self.assertIsNone(southern_winter(power, weather, "Europe/Madrid", "coal", cold_only=False))

    def test_rte_uses_actual_half_hours_and_preserves_reported_zero(self):
        rows = io.StringIO("date_heure;charbon;gaz;eolien;consommation\n"
                           "2026-01-01T00:00:00+00:00;0;400;1000;1500\n"
                           "2026-01-01T00:15:00+00:00;;;;\n"
                           "2026-01-01T00:30:00+00:00;0;600;1000;1700\n"
                           "2026-01-01T00:45:00+00:00;;;;\n")
        stamp = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.assertEqual(list(hourly_power(*rte_series(rows), stamp, stamp + timedelta(hours=1))),
                         [(stamp, {"coal": 0, "gas": .5, "wind": 1, "load": 1.6})])

    def test_outages_deduplicate_notices_and_count_overlap_once_per_unit(self):
        rows = io.StringIO(
            "identifiant;numero_de_version;nom;status;type;date_de_debut;date_de_fin;puissance_maximale_mw;puissance_disponible_mw\n"
            "a;1;CATTENOM 1;Active;Planifiée;2026-01-01T00:00:00+00:00;2026-01-01T02:00:00+00:00;1000;0\n"
            "a;2;CATTENOM 1;Cancelled;Planifiée;2026-01-01T00:00:00+00:00;2026-01-01T02:00:00+00:00;1000;0\n"
            "b;1;CATTENOM 1;Active;Fortuite;2026-01-01T00:00:00+00:00;2026-01-01T01:00:00+00:00;1000;600\n"
            "c;1;CATTENOM 1;Active;Planifiée;2026-01-01T00:00:00+00:00;2026-01-01T01:00:00+00:00;1000;300\n"
            "d;1;CATTENOM 2;Active;Fortuite;2026-01-01T00:00:00+00:00;2026-01-01T02:00:00+00:00;1000;800\n"
        )
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        bins = outage_hours(edf_events(rows), start, start + timedelta(hours=2))
        self.assertAlmostEqual(bins[start], .9)
        self.assertAlmostEqual(bins[start + timedelta(hours=1)], .2)

    def test_out_of_sample_gate_is_per_fuel(self):
        winters = [{"actual_gw": {"coal": 2, "gas": 10 + change}, "reference_gw": {"coal": 0, "gas": 10}}
                   for change in (0, 0, 2, -2, 2)]
        scores = year_comparison(winters)
        self.assertEqual(scores["coal"]["tested_winters"], 3)
        self.assertEqual(scores["coal"]["applied_delta_gw"], 2)
        self.assertIsNone(scores["gas"]["applied_delta_gw"])

    def test_issued_temperature_only_changes_outlook_after_prospective_validation(self):
        january = [f"{year}-01" for year in range(2015, 2028)]
        temperatures = {period: index % 5 - 2 for index, period in enumerate(january)}
        actual = {period: 20 - 2 * temperatures[period] for period in january[:-1]}
        result = temperature_validation(actual, temperatures, january[-1])
        self.assertGreaterEqual(result["test_years"], 5)
        self.assertLess(result["weather_mae_twh"], result["baseline_mae_twh"])
        self.assertAlmostEqual(result["generation_twh"], 20, delta=.3)
        self.assertIsNone(temperature_validation(actual, temperatures, january[5])["generation_twh"])


if __name__ == "__main__":
    unittest.main()
