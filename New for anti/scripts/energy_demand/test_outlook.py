import json
import unittest
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from balance_outlook import (GAS_PJ_PER_BCF, apply_official, cdd, power_weather, coal_demand, fit_weather, gas_demand, hdd, lng_need,
                             market_method, monthly_temperatures, released_issue, return_period_severe, window_periods)
from balance_sources import eurostat_series
from build import month_index, month_name, predict, preferred
from global_outlook import comparison_history, total_period
from heat_outlook import features, winter_periods
from heat_sources import parse_month_block, residential_heat
from market_sources import parse_ember
from sources import parse_kogas
from weekly import weekly


class OutlookTest(unittest.TestCase):
    def test_replay_obeys_release_lag(self):
        years = {month_name(month_index("2020-01") + i): 100_000 for i in range(41)}
        # This unusually high value is unavailable to a 12-month comparison if the
        # historical source were to publish it later than the chosen issue.
        years["2022-01"] = 1_000_000
        point = predict(years, [], "2022-02", "2023-01", None, "power_lng")
        self.assertEqual(point["last_year"][0], 100_000)
        point = predict(years, [], "2022-04", "2023-01", None, "power_lng")
        self.assertEqual(point["last_year"][0], 1_000_000)

    def test_weather_has_to_improve_both_time_blocks(self):
        def row(air, sst):
            return {"errors": {"air": air, "air_sst": sst, "last_year": 12, "seasonal_mean": 10}}

        recent_failure = [row(2, 1)] * 12 + [row(11, 12)] * 12
        self.assertEqual(preferred(recent_failure, ("air", "air_sst")), "seasonal_mean")
        self.assertEqual(preferred([row(8, 9)] * 24, ("air", "air_sst")), "air")
        self.assertEqual(preferred([row(8, 2)] * 24, ("air", "air_sst")), "air_sst")

    def test_kogas_omits_partial_months(self):
        rows = ["년도,월,지역본부,도시가스 공급량"]
        for region in ("서울", "인천", "경기", "강원", "대전.충청", "전북", "광주.전남", "대구.경북", "부산.경남"):
            rows.append(f'2026,01,{region},"1,200"')
        rows.append("2026,02,서울,200")
        self.assertEqual(parse_kogas("\n".join(rows).encode("cp949")), {"2026-01": 10800})

    def test_weekly_leads_and_degree_days(self):
        sample = [np.full(5, 8.0)] * 14 + [np.full(5, 27.0)] * 14
        forecast = weekly(datetime(2026, 12, 5, tzinfo=timezone.utc), sample)
        first, second = forecast["weeks"]
        self.assertEqual((first["from"], first["through"], first["hdd"]), ("2026-12-06", "2026-12-12", 70.0))
        self.assertEqual((second["from"], second["through"], second["cdd"]), ("2026-12-13", "2026-12-19", 21.0))

    def test_published_snapshot(self):
        path = Path(__file__).resolve().parents[2] / "public/data/energy_demand_outlook_v1.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        korea = data["countries"][0]
        self.assertEqual(len(korea["series"]), 3)
        for series in korea["series"]:
            self.assertEqual(len(series["actuals"]), 12)
            self.assertEqual([row["period"] for row in series["forecast"]], korea["periods"])
            for row in series["forecast"]:
                self.assertLessEqual(row["p10_t"], row["p50_t"])
                self.assertLessEqual(row["p50_t"], row["p90_t"])
                if row["method"] in ("air", "air_sst"):
                    self.assertEqual(row["weather_delta_t"], row["p50_t"] - row["normal_t"])
                else:
                    self.assertIsNone(row["weather_delta_t"])

    def test_market_scope_excludes_overlapping_regions(self):
        rows = ["ISO 3 code,Area,Date,Electricity source,Generation (TWh)",
                "DEU,Germany,2026-08-01,Coal,5.0", ",European Union,2026-08-01,Coal,19.0",
                ",World,2026-08-01,Coal,100.0", "DEU,Germany,2026-08-01,Gas,3.0",
                "FRA,France,2026-08-01,Coal,"]
        series = parse_ember(rows)
        self.assertEqual(series["coal_power"], {"DEU": {"2026-08": 5}, "World": {"2026-08": 100}})
        history, coverage = comparison_history(series["coal_power"], ["DEU"])
        self.assertEqual(history, [{"period": "2026-08", "value": 5}])
        self.assertIsNone(coverage)

    def test_global_interval_uses_paired_errors(self):
        first = {"p50": 10, "weather_delta": 2, "residuals": {str(i): i for i in range(12)}}
        second = {"p50": 20, "weather_delta": None, "residuals": {str(i): -i for i in range(12)}}
        total = total_period([first, second], "2027-01")
        self.assertEqual([total["p10"], total["p50"], total["p90"]], [30, 30, 30])
        self.assertEqual(total["weather_markets"], 1)

    def test_global_snapshot_reconciles_every_market(self):
        path = Path(__file__).resolve().parents[2] / "public/data/energy_demand_global_v1.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        for metric in data["metrics"].values():
            ids = [country["id"] for country in metric["countries"]]
            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(set(ids).isdisjoint(row["id"] for row in metric["excluded"]))
            for i, month in enumerate(data["periods"]):
                selected = [country["forecast"][i] for country in metric["countries"]]
                self.assertTrue(all(row["period"] == month for row in selected))
                self.assertAlmostEqual(metric["forecast"][i]["p50"], sum(row["p50"] for row in selected), places=3)

    def test_winter_pairs_december_with_following_january_and_february(self):
        expected = ["2026-12", "2027-01", "2027-02"]
        self.assertEqual(winter_periods(datetime(2026, 12, 5)), expected)
        self.assertEqual(winter_periods(datetime(2027, 2, 5)), expected)

    def test_heat_targets_exclude_coking_and_cooking(self):
        table = "2025 p 12 10,301 6,603 3,698 2,695 219 784"
        self.assertEqual(parse_month_block(table, 6, "coal"), {"2025-12": 219})
        gas = residential_heat({"2026-02": 77_581}, {2025: (1_410_798, 9_023_344)})
        self.assertGreater(gas["2026-02"], 0)
        self.assertLess(gas["2026-02"], 77.581)
        self.assertEqual(features(-1, 1, 3.48), [2, 3])

    def test_balance_calculates_daily_hdd_before_averaging_and_omits_partial_months(self):
        temperature = {f"202702{day:02}": 10 if day <= 14 else 26 for day in range(1, 29)}
        temperature["20270301"] = 10
        values = monthly_temperatures([temperature, temperature])
        self.assertEqual(set(values), {"2027-02"})
        self.assertEqual(hdd(values["2027-02"]) * 28, 112)

    def test_eurostat_extractor_preserves_reported_zero_and_missing(self):
        periods = {"2026-01": 0, "2026-02": 1, "2026-03": 2}
        partners = {"TOTAL": 0, "FR": 1}
        payload = {"id": ["partner", "time"], "size": [2, 3], "value": {"0": 20, "1": 0, "3": 3},
                   "dimension": {"time": {"category": {"index": periods}},
                                 "partner": {"category": {"index": partners}}}}
        self.assertEqual(eurostat_series(payload, partner="TOTAL"), {"2026-01": 20, "2026-02": 0})
        self.assertEqual(eurostat_series(payload, partner="FR"), {"2026-01": 3})
        self.assertEqual(eurostat_series(payload, partner="EXT_EU27_2020"), {})

    def test_cold_return_periods_match_record_quantiles(self):
        rng = np.random.default_rng(3)
        temperatures = {}
        for year in range(1990, 2021):
            shift = rng.normal(0, 1.5)
            for month in (1, 2, 12):
                period = f"{year}-{month:02}"
                temperatures[period] = np.full(31 if month != 2 else 28, 2.0 + shift)
        climate = {month: np.full(31, 2.0) for month in ("01", "02", "12")}
        anomalies, summary = return_period_severe(temperatures, climate, "2026-12")
        self.assertEqual((summary["years"], summary["kind"]), (30, "cold"))
        self.assertLess(anomalies["severe20"], anomalies["severe10"])
        self.assertLess(anomalies["severe10"], 0)
        self.assertGreater(summary["severe20"]["hdd"], summary["severe10"]["hdd"])

    def test_hot_window_judges_severity_on_cooling_degree_days(self):
        rng = np.random.default_rng(5)
        temperatures = {}
        for year in range(1990, 2022):
            shift = rng.normal(0, 0.8)
            for month in (4, 5, 6):
                temperatures[f"{year}-{month:02}"] = np.full(30 if month in (4, 6) else 31, 30.0 + shift)
        climate = {month: np.full(31, 30.0) for month in ("04", "05", "06")}
        anomalies, summary = return_period_severe(temperatures, climate, "2026-04")
        self.assertEqual(summary["kind"], "hot")
        self.assertGreater(anomalies["severe20"], anomalies["severe10"])
        self.assertGreater(anomalies["severe10"], 0)

    def test_rolling_window_and_issue(self):
        self.assertEqual(window_periods("2026-12"), ["2026-12", "2027-01", "2027-02"])
        self.assertEqual(window_periods("2026-05"), ["2026-05", "2026-06", "2026-07"])
        self.assertEqual(released_issue("2026-12-10"), "2026-12")
        self.assertEqual(released_issue("2026-12-05"), "2026-11")
        self.assertEqual(cdd(np.array([20.0, 25.0])), 2.0)

    def test_negative_degree_day_rate_is_dropped(self):
        # Demand rises with cooling degree days only; heating degree days move against it.
        series, observed, nino = {}, {}, {}
        rng = np.random.default_rng(1)
        for index in range(132):
            period = f"{2015 + index // 12}-{index % 12 + 1:02}"
            heating, cooling = rng.uniform(0, 50), rng.uniform(0, 200)
            observed[period], nino[period] = (heating, cooling), 0.0
            series[period] = (100 + 0.5 * cooling - 0.2 * heating) * 30
        rates = fit_weather(series, observed, nino, "2025-12")
        self.assertEqual(rates["hdd"][0], 0)
        self.assertGreater(rates["hdd"][1], 0)

    def test_stale_or_short_gas_series_gets_no_outlook(self):
        recent = {f"{2020 + i // 12}-{i % 12 + 1:02}": 1.0 for i in range(72)}
        self.assertIsNotNone(gas_demand({"demand": recent}, "2026-12"))
        self.assertIsNone(gas_demand({"demand": recent}, "2027-08"))
        self.assertIsNone(gas_demand({"demand": dict(list(recent.items())[-20:])}, "2026-12"))

    def test_market_method_needs_eight_winters_and_lets_enso_beat_seasonal(self):
        def winters(count, seasonal, hdd, enso):
            return [(str(2010 + i), 100.0, {"seasonal": 100 + seasonal, "hdd": 100 + hdd, "hdd_enso": 100 + enso})
                    for i in range(count)]
        self.assertEqual(market_method(winters(7, 20, 1, 1))[0], "seasonal")
        self.assertEqual(market_method(winters(8, 20, 5, 5))[0], "hdd")
        self.assertEqual(market_method(winters(8, 20, 20, 5))[0], "hdd_enso")
        self.assertEqual(market_method(winters(8, 20, 5, 4.9))[0], "hdd")

    def test_coal_demand_uses_reported_burn_only_for_national_scope(self):
        periods = ["2026-12", "2027-01", "2027-02"]
        def power():
            return {"months": [{"period": p, "coal_input_pj": 100.0, "coal_input_mt": 5.0} for p in periods]}
        burn = {"periods": periods, "markets": {
            "JPN": {"scope": "전기사업자", "fuels": {"coal": {"label": "석탄", "unit": "tonne", "actual_through": "2026-08",
                    "months": [{"period": p, "point": 4e6, "lo": 3e6, "hi": 5e6, "method": "seasonal"} for p in periods]}}},
            "KOR": {"scope": "한전 및 발전자회사", "fuels": {"coal": {"label": "석탄", "unit": "tonne", "actual_through": "2026-09",
                    "months": [{"period": p, "point": 3e6, "method": "seasonal"} for p in periods]}}}}}
        heat = {"gj_per_t": 20.0}
        japan = power()
        result = coal_demand(japan, burn, "JPN", periods, heat)
        self.assertEqual(result["basis"], "reported")
        self.assertAlmostEqual(japan["months"][0]["coal_demand_pj"], 80.0)
        self.assertAlmostEqual(japan["months"][0]["coal_demand_mt"], 4.0)
        self.assertAlmostEqual(result["implied_efficiency"], 0.36 * 300 / 240)
        korea = power()
        result = coal_demand(korea, burn, "KOR", periods, heat)
        self.assertEqual(result["basis"], "estimate")
        self.assertEqual(korea["months"][0]["coal_demand_pj"], 100.0)
        self.assertAlmostEqual(result["reference"]["mt"], 9.0)
        stale = power()
        self.assertEqual(coal_demand(stale, {**burn, "periods": ["2026-11"]}, "JPN", periods, heat)["basis"], "estimate")

    def test_bcf_uses_eia_heat_content_on_a_net_basis(self):
        # 1 bcf at 1,037 Btu/cf is 1.0941 PJ gross; the model works in net PJ (x0.90).
        self.assertAlmostEqual(GAS_PJ_PER_BCF, 0.98468, places=4)

    def test_balance_snapshot_converts_power_coal_to_tonnes(self):
        path = Path(__file__).resolve().parents[2] / "public/data/energy_balance_outlook_v1.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        for region in data["regions"].values():
            if not region["power"]:
                continue
            heat = region["power"]["coal_heat"]
            self.assertTrue(8 < heat["gj_per_t"] < 30)
            for row in region["power"]["months"]:
                self.assertAlmostEqual(row["coal_input_mt"] * heat["gj_per_t"], row["coal_input_pj"], delta=row["coal_input_pj"] * 0.002)

    def test_balance_snapshot_covers_core_and_south_asian_markets(self):
        path = Path(__file__).resolve().parents[2] / "public/data/energy_balance_outlook_v1.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        core = {code for code, region in data["regions"].items() if region["group"] == "core"}
        self.assertEqual(core, {"KOR", "JPN", "CHN", "USA", "EU27"})
        self.assertIn("IND", data["regions"])
        self.assertIsNotNone(data["regions"]["IND"]["power"])
        self.assertEqual(data["regions"]["CHN"]["gas"]["demand_scope"], "calculated")
        self.assertNotIn("stock", data["regions"]["CHN"]["gas"]["latest_flows"])
        for code, region in data["regions"].items():
            gas = region["gas"]
            if code in core:
                self.assertTrue(gas and region["power"])
            for series in (gas, region["power"]):
                if series:
                    self.assertEqual([row["period"] for row in series["months"]], data["periods"])
            for row in (gas or {}).get("months", []):
                if gas["lng_importer"]:
                    self.assertGreaterEqual(row["lng_import_pj"], 0)
                if not gas["weather_verified"] and row["actual_pj"] is None:
                    self.assertEqual(row["forecast_pj"], row["normal_pj"])
                if code in core and row["actual_pj"] is None and row["severe20_pj"] is not None:
                    self.assertGreaterEqual(row["severe20_pj"], row["severe10_pj"])
                    self.assertGreaterEqual(row["severe10_pj"], row["normal_pj"])
            if not region["power"]:
                continue
            if region["power"]["coal_demand"].get("annual_mt"):
                continue
            for row in region["power"]["months"]:
                self.assertTrue(0 <= row["coal_share"] <= 1)
                self.assertAlmostEqual(row["coal_input_pj"] * region["power"]["efficiency"],
                                       row["electricity_pj"] * row["coal_share"])
            for fuel in filter(None, region["annual"].values()):
                self.assertEqual(fuel["actual"][0]["period"], "1990")
                self.assertGreater(fuel["outlook"]["years_ahead"], 0)

    def test_heat_snapshot_uses_scoped_sectors_and_ordered_gas_scenarios(self):
        path = Path(__file__).resolve().parents[2] / "public/data/energy_heat_outlook_v1.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        by_id = {row["id"]: row for row in data["series"]}
        self.assertEqual(set(by_id), {"gas_heat", "coal"})
        self.assertTrue(all(len(row["history"]) >= 12 for row in data["series"]))
        for series in data["series"]:
            for row in series["scenarios"]:
                self.assertGreaterEqual(series["dataset"]["months"], row["fit"]["months"])
                self.assertLess(row["fit"]["through"], row["period"])
                if row["trend_validation"]:
                    self.assertLess(row["trend_validation"]["through"], row["period"])
        for row in by_id["gas_heat"]["scenarios"]:
            self.assertGreater(row["values"]["cold"], row["values"]["normal"])
            self.assertGreater(row["values"]["normal"], row["values"]["warm"])
        for row in by_id["coal"]["scenarios"]:
            if row["method"] in {"baseline", "last_year"}:
                self.assertEqual(row["values"]["cold"], row["values"]["warm"])


if __name__ == "__main__":
    unittest.main()


class OfficialAndLngTest(unittest.TestCase):
    def gas(self):
        return {"months": [{"period": "2027-01", "actual_pj": None, "forecast_pj": 100.0, "normal_pj": 100.0,
                            "seasonal_pj": 90.0, "severe10_pj": 120.0, "severe20_pj": 125.0, "noaa_pj": 95.0,
                            "lng_import_pj": 50.0, "lng_export_pj": 0.0}]}

    def test_lng_need_follows_demand_gap_from_usual(self):
        gas = self.gas()
        self.assertTrue(lng_need(gas))
        need = gas["months"][0]["lng_need_pj"]
        self.assertAlmostEqual(need["normal"], 60.0)
        self.assertAlmostEqual(need["severe20"], 85.0)

    def test_exporter_gets_no_lng_need(self):
        gas = self.gas()
        gas["months"][0].update(lng_import_pj=1.0, lng_export_pj=40.0)
        self.assertFalse(lng_need(gas))
        self.assertNotIn("lng_need_pj", gas["months"][0])

    def test_official_level_keeps_model_weather_effect(self):
        gas, power = self.gas(), {"months": [{"period": "2027-01", "coal_input_pj": 600.0}], "coal_demand": {}}
        steo = {"released": "2026-12-03", "series": {"gas_bcfd": {"2027-01": 4.0}, "lng_export_bcfd": {"2027-01": 1.0},
                                                       "lng_import_bcfd": {"2027-01": 0.0},
                                                       "power_coal_mmst": {"2027-01": 10.0}}}
        self.assertEqual(apply_official(gas, power, steo, ["2027-01"], {"gj_per_t": 20.0}, "2026-12-10"), "2026-12-03")
        row = gas["months"][0]
        official = 4.0 * 31 * GAS_PJ_PER_BCF
        self.assertAlmostEqual(row["forecast_pj"], official)
        self.assertAlmostEqual(row["severe10_pj"], official + 20.0)
        self.assertEqual(row["model_pj"], 100.0)
        self.assertEqual(power["coal_demand"]["basis"], "official")
        self.assertAlmostEqual(power["months"][0]["coal_demand_mt"], 9.0718474)

    def test_official_ignored_when_released_after_as_of_or_incomplete(self):
        steo = {"released": "2026-12-03", "series": {"gas_bcfd": {"2027-01": 4.0}}}
        self.assertIsNone(apply_official(self.gas(), {"months": []}, steo, ["2027-01"], None, "2026-12-10"))
        steo["series"] = {key: {"2027-01": 1.0} for key in ("gas_bcfd", "lng_export_bcfd", "lng_import_bcfd", "power_coal_mmst")}
        self.assertIsNone(apply_official(self.gas(), {"months": []}, steo, ["2027-01"], None, "2026-12-01"))


class AsiaGapsTest(unittest.TestCase):
    def test_extend_with_scales_by_overlap_and_appends_only_later_months(self):
        from balance_sources import extend_with
        base = {f"2025-{m:02}": 2.0 * m for m in range(1, 13)}
        extra = {**{f"2025-{m:02}": float(m) for m in range(1, 13)}, "2026-01": 5.0, "2026-02": 7.0}
        merged, meta = extend_with(base, extra)
        self.assertEqual(merged["2025-03"], 6.0)
        self.assertEqual(merged["2026-02"], 14.0)
        self.assertEqual((meta["from"], meta["through"], meta["overlap"]), ("2026-01", "2026-02", 12))
        self.assertEqual(extend_with(base, {"2026-01": 1.0}), (base, None))

    def test_power_gas_efficiency_uses_own_overlap_or_asian_median(self):
        from balance_outlook import power_gas, power_gas_efficiency
        months = [f"2024-{m:02}" for m in range(1, 13)]
        gas = {"THA": {"power_heat": {p: 10.0 for p in months}}, "IND": {"power_heat": {p: 10.0 for p in months}},
               "USA": {"power_heat": {p: 10.0 for p in months}}}
        power = {"THA": {"gas": {p: 4.0 for p in months}}, "IND": {"gas": {p: 5.0 for p in months}},
                 "USA": {"gas": {p: 6.0 for p in months}}, "MYS": {"gas": {"2026-01": 9.0}}}
        own, median = power_gas_efficiency(gas, power, "2026-12")
        self.assertAlmostEqual(own["THA"]["efficiency"], 0.4)
        self.assertAlmostEqual(median, 0.45)  # USA excluded from the Asian fallback
        proxy, choice = power_gas(power["MYS"], "MYS", own, median)
        self.assertAlmostEqual(proxy["demand"]["2026-01"], 20.0)
        self.assertEqual(choice["basis"], "median")

    def test_official_coal_spreads_annual_figure_by_days(self):
        from balance_outlook import official_coal
        out = official_coal("IDN", ["2026-12", "2027-01", "2027-02"], {"gj_per_t": 20.0, "year": 2025})
        self.assertAlmostEqual(out["months"][0]["coal_demand_mt"], 154.0 * 31 / 365)
        self.assertAlmostEqual(out["months"][2]["coal_demand_mt"], 154.0 * 28 / 365)
        self.assertEqual(out["coal_demand"]["carried"], ["2026"])
        self.assertEqual(out["months"][1]["coal_severe20_mt"], out["months"][1]["coal_demand_mt"])
        self.assertIsNone(official_coal("VNM", ["2026-12"], {"gj_per_t": 20.0}))


class LongPowerTest(unittest.TestCase):
    def test_splice_fills_missing_months_at_overlap_ratio(self):
        from balance_sources import splice
        primary = {f"2020-{m:02}": 2.0 for m in range(1, 13)} | {f"2021-{m:02}": 2.0 for m in range(1, 13)}
        secondary = {f"2019-{m:02}": 1.0 for m in range(1, 13)} | {p: 1.0 for p in primary}
        merged, meta = splice(primary, secondary)
        self.assertEqual(merged["2019-05"], 2.0)
        self.assertEqual(merged["2020-05"], 2.0)
        self.assertEqual((meta["from"], meta["added"], meta["overlap"]), ("2019-01", 12, 24))
        self.assertEqual(splice(primary, {"2019-01": 1.0}), (primary, None))

    def test_calibrate_coal_matches_reported_burn(self):
        from balance_outlook import COAL_POWER_EFFICIENCY, calibrate_coal
        heat = {"gj_per_t": 20.0}
        output = {f"2025-{m:02}": 72.0 for m in range(1, 13)}  # PJ of coal-fired electricity
        estimated_mt = 72.0 / COAL_POWER_EFFICIENCY / 20.0  # 10 Mt a month
        burnt = {p: estimated_mt * 1.2 for p in output}
        power = {"months": [{"coal_input_mt": 10.0, "coal_input_pj": 200.0}], "coal_demand": {"basis": "estimate"}}
        calibrate_coal(power, output, burnt, heat)
        self.assertAlmostEqual(power["months"][0]["coal_demand_mt"], 12.0)
        self.assertAlmostEqual(power["coal_demand"]["factor"], 1.2)
        self.assertEqual(power["coal_demand"]["window"], ["2025-01", "2025-12"])
        short = {"months": [{"coal_input_mt": 1.0, "coal_input_pj": 1.0}], "coal_demand": {"basis": "estimate"}}
        calibrate_coal(short, output, {"2025-01": 1.0}, heat)
        self.assertEqual(short["coal_demand"]["basis"], "estimate")


class PowerWeatherTest(unittest.TestCase):
    def test_generation_rise_is_met_at_coal_share(self):
        rng = np.random.default_rng(2)
        total, weather, nino = {}, {}, {}
        for index in range(12 * 37):
            period = f"{1990 + index // 12}-{index % 12 + 1:02}"
            month_days = 30
            temperature = 30 + rng.normal(0, 1.5)
            weather[period] = np.full(month_days, temperature)
            nino[period] = 0.0
            total[period] = (100 + 4 * max(0, temperature - 21)) * month_days
        # The model counts calendar days per month; keep the synthetic months at 30 days.
        import balance_outlook
        original = balance_outlook.days
        balance_outlook.days = lambda period: 30
        try:
            power = {"months": [{"period": "2026-05", "coal_input_pj": 100.0, "coal_share": 0.5,
                                 "coal_demand_pj": 100.0, "coal_demand_mt": 5.0}]}
            result = power_weather(power, total, weather, nino, {}, "2026-05", ["2026-05", "2026-06", "2026-07"])
        finally:
            balance_outlook.days = original
        row = power["months"][0]
        self.assertEqual(result["method"], "hdd")
        self.assertTrue(result["cold_warm_verified"])
        self.assertEqual(row["coal_normal_pj"], 100.0)
        self.assertGreater(row["coal_severe20_pj"], row["coal_severe10_pj"])
        self.assertGreater(row["coal_severe10_pj"], 100.0)
        self.assertAlmostEqual(row["coal_severe10_mt"], row["coal_severe10_pj"] * 5.0 / 100.0)
        self.assertIsNone(row["coal_noaa_pj"])

    def test_no_generation_series_keeps_adopted_coal(self):
        self.assertEqual(power_weather({"months": []}, {}, {}, {}, {}, "2026-12", ["2026-12"])["method"], "seasonal")

