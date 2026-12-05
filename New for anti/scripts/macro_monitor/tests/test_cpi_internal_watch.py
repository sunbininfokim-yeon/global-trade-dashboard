import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from build_us_cpi_internal_watch import SCHEMA, make_report, publish, read_json
from build_us_cpi_watch import EXTERNAL
from macro_monitor.cpi.monthly_focus import GROUPS, build_monthly_focus
from macro_monitor.cpi.monthly import shift
from macro_monitor.cpi.internal_watch import AUTO, INS, NEW, REPAIR, assess, features, vehicle
from usda_weekly_food import REPORTS
from usda_weekly_produce import PRODUCTS


class InternalWatchTests(unittest.TestCase):
    def test_monthly_focus_uses_exact_calendar_bases_and_never_scores_nsa_mom(self):
        month = "2026-10"

        def observed(date, index):
            return {"date": date, "index": index, "data_status": "observed"}

        food = {"id": "food_at_home", "series_id": "CUSR0000SAF11",
                "unadjusted_series_id": "CUUR0000SAF11",
                "observations": [observed("2026-08", 100), observed(month, 110),
                                 observed("2025-10", 108), observed("2026-11", 121)],
                "unadjusted_observations": [observed(month, 110), observed("2025-10", 100)]}
        meals = {"id": "full_service_meals", "series_id": "CUUR0000SEFV01",
                 "observations": [observed("2026-09", 100), observed(month, 101)]}
        data = build_monthly_focus({"series": [food, meals]}, month,
                                   {"full_service_meals": {"positive_spike": True}})
        home = data["groups"][0]["rows"][0]
        full = data["groups"][1]["rows"][0]
        self.assertIsNone(home["mom_pct"])  # Never use August as the September base.
        self.assertEqual(home["yoy_pct"], 10)
        self.assertEqual(home["yoy_series_id"], food["unadjusted_series_id"])
        self.assertEqual(full["mom_adjustment"], "NSA")
        self.assertEqual(full["mom_pct"], 1)
        self.assertEqual(full["parent_item_id"], "food_away_from_home")
        self.assertIsNone(full["yoy_pct"])
        self.assertIsNone(full["positive_sa_spike"])
        self.assertEqual(data["groups"][1]["basket"], "headline_only")

    def test_all_focus_rows_have_configured_matching_bls_bases(self):
        config = read_json(Path(__file__).resolve().parents[1] / "config" / "cpi_api_series.json")
        by_id = {row["id"]: row for row in config["series"]}
        self.assertEqual(len(by_id), len(config["series"]))
        self.assertEqual(len(by_id), len({row["series_id"] for row in by_id.values()}))
        seen = set()
        for group, entries in GROUPS.items():
            parents_in_group = set()
            for item_id, parent in entries:
                self.assertNotIn(item_id, seen)
                if parent:
                    self.assertIn(parent, parents_in_group)
                row = by_id[item_id]
                if group == "restaurants" or item_id in {
                    "bread", "breakfast_cereal", "milk", "fish_seafood", "physicians_services",
                    "hospital_services", "outpatient_hospital_services",
                    "rice", "cheese", "furniture_bedding", "prescription_drugs", "dental_services",
                    "wireless_telephone", "personal_care_services",
                    "health_insurance", "internet_services",
                    "bananas",
                    "whole_milk", "housekeeping_supplies", "tools_hardware", "pet_products",
                    "tenant_household_insurance", "nursing_homes_adult_day",
                    "professional_medical_services", "eyeglasses_eye_care", "other_medical_professionals",
                    "hospital_related_services", "inpatient_hospital_services", "home_health_care",
                    "medicinal_drugs", "medical_equipment_supplies",
                    "bakery_products", "telephone_services", "water_sewerage_maintenance",
                    "motor_vehicle_fees", "sporting_goods",
                }:
                    self.assertTrue(row["series_id"].startswith("CUUR"))
                else:
                    self.assertTrue(row["series_id"].startswith("CUSR"))
                    self.assertEqual(row["unadjusted_series_id"], "CUUR" + row["series_id"][4:])
                seen.add(item_id)
                parents_in_group.add(item_id)

    def test_staples_and_medical_services_keep_their_parent_and_bls_item_codes(self):
        config = read_json(Path(__file__).resolve().parents[1] / "config" / "cpi_api_series.json")
        actual = {r["id"]: r["series_id"] for r in config["series"]}
        expected = {
            "grocery": {"bread": ("bakery_products", "CUUR0000SEFB01"),
                        "breakfast_cereal": ("cereals_bakery", "CUUR0000SEFA02"),
                        "fish_seafood": ("meat_poultry_fish_eggs", "CUUR0000SEFG"),
                        "milk": ("dairy", "CUUR0000SEFJ01"),
                        "coffee": ("nonalcoholic_beverages", "CUSR0000SEFP01")},
            "healthcare": {"physicians_services": ("professional_medical_services", "CUUR0000SEMC01"),
                           "hospital_services": ("hospital_related_services", "CUUR0000SEMD01"),
                           "outpatient_hospital_services": ("hospital_services", "CUUR0000SS5703")},
        }
        for group, specs in expected.items():
            parents = dict(GROUPS[group])
            for item, pair in specs.items():
                self.assertEqual((parents[item], actual[item]), pair)

    def test_healthcare_nsa_override_and_missing_inpatient_month(self):
        def obs(m, v):
            return {"date": m, "index": v, "data_status": "observed"}

        history = {"series": [
            {"id": "medical_care_commodities", "series_id": "CUSR0000SAM1",
             "unadjusted_series_id": "CUUR0000SAM1", "focus_mom_adjustment": "NSA",
             "observations": [obs("2026-09", 100), obs("2026-10", 130)],
             "unadjusted_observations": [obs("2026-09", 100), obs("2026-10", 101)]},
            {"id": "inpatient_hospital_services", "series_id": "CUUR0000SS5702",
             "observations": [obs("2026-09", 100)]},
        ]}
        f = build_monthly_focus(history, "2026-10", {"medical_care_commodities": {"positive_spike": True}})
        g = next(g for g in f["groups"] if g["id"] == "healthcare")
        self.assertEqual(g["basket"], "headline_and_core")
        items = {r["item_id"]: r for r in g["rows"]}
        goods = items["medical_care_commodities"]
        self.assertEqual((goods["mom_series_id"], goods["mom_pct"]), ("CUUR0000SAM1", 1))
        self.assertIsNone(goods["positive_sa_spike"])
        inpatient = items["inpatient_hospital_services"]
        self.assertEqual(inpatient["data_status"], "not_available")
        self.assertIsNone(inpatient["mom_pct"])

    def test_artifact_uses_latest_observed_headline_and_requires_official_history(self):
        series = {"id": "all_items", "series_id": "CUSR0000SA0", "observations": [
            {"date": "2026-09", "data_status": "observed", "index": 100.0},
            {"date": "2026-10", "data_status": "observed", "index": 102.0},
            {"date": "2026-11", "data_status": "not_published", "index": None},
        ]}
        history = {"schema_version": "us-cpi-api-history-v1",
                   "source": {"data_status": "official_observed"}, "series": [series]}
        mapping = {"relationships": []}
        report = make_report(history, mapping)
        self.assertEqual(report["reference_period"], "2026-10")
        self.assertAlmostEqual(report["items"]["all_items"]["mom_pct"], 2)
        history["retrieved_at"] = "irrelevant API retrieval timestamp"
        self.assertEqual(make_report(history, mapping), report)
        with self.assertRaises(ValueError):
            make_report(history, mapping, "2026-11")
        history["source"]["data_status"] = "fixture_synth"
        with self.assertRaises(ValueError):
            make_report(history, mapping)

    def test_nonfood_goods_appear_under_headline_and_core_not_services(self):
        history = {"series": [{"id": "apparel", "series_id": "CUSR0000SAA",
                              "unadjusted_series_id": "CUUR0000SAA", "observations": []}]}
        data = build_monthly_focus(history, "2026-10", {})
        groups = {g["id"]: g for g in data["groups"]}
        self.assertEqual(groups["nonfood_goods"]["basket"], "headline_and_core")
        self.assertEqual([r["item_id"] for r in groups["nonfood_goods"]["rows"]], ["apparel"])
        self.assertEqual(groups["services"]["rows"], [])
        self.assertFalse(data["forecast_active"])

    def test_energy_is_headline_only_and_propane_is_in_correct_basket(self):
        config = read_json(Path(__file__).resolve().parents[1] / "config" / "cpi_api_series.json")
        history = {"series": [{**spec, "observations": []} for spec in config["series"]]}
        report = build_monthly_focus(history, "2026-10", {})
        energy = next(g for g in report["groups"] if g["id"] == "energy")
        self.assertEqual(energy["basket"], "headline_only")
        self.assertEqual(len(energy["rows"]), energy["expected_rows"])
        rows = {row["item_id"]: row for row in energy["rows"]}
        self.assertEqual(rows["propane_kerosene_firewood"]["mom_series_id"], "CUSR0000SEHE02")
        self.assertEqual(rows["propane_kerosene_firewood"]["parent_item_id"], "fuel_oil_other_fuels")
        self.assertEqual(rows["electricity"]["parent_item_id"], "energy_services")

    def test_transport_education_and_grocery_subgroups_keep_consistent_scope(self):
        services = dict(GROUPS["services"])
        self.assertEqual(services["airline_fares"], "public_transportation")
        self.assertEqual(services["daycare_preschool"], "tuition_childcare")
        self.assertEqual(services["wireless_telephone"], "telephone_services")
        grocery = dict(GROUPS["grocery"])
        self.assertEqual(grocery["bread"], "bakery_products")
        self.assertEqual(grocery["frozen_produce"], "processed_produce")

    def test_source_links_cover_produce_and_wholesale_without_copying_values(self):
        config = read_json(Path(__file__).resolve().parents[1] / "config" / "cpi_api_series.json")
        history = {"series": [{**spec, "observations": []} for spec in config["series"]]}
        focus = build_monthly_focus(history, "2026-10", {})
        rows = {row["item_id"]: row for g in focus["groups"] for row in g["rows"]}
        pairs = {(link["feed"], link["row_id"]): (row_id, link)
                 for row_id, row in rows.items() for link in row["external_links"] if "feed" in link}
        for row_id, spec in PRODUCTS.items():
            focus_id, link = pairs["usda_promo", row_id]
            self.assertEqual(rows[focus_id]["bls_item_code"], spec[2])
            self.assertEqual(link["relationship"], "promotion_sample_in_basket")
            self.assertNotIn("observation", link)
        for row_id, spec in REPORTS.items():
            focus_id, link = pairs["usda_wholesale", row_id]
            self.assertEqual(rows[focus_id]["bls_item_code"],
                             spec[2] if row_id != "butter" else "SEFS01")
            self.assertEqual(link["relationship"], "upstream_wholesale")
        self.assertEqual(pairs["usda_egg", "usda_shell_eggs"][0], "eggs")
        for key, endpoint_ids, *_ in EXTERNAL:
            target_id, _ = pairs["cpi_watch", key]
            self.assertIn(target_id, endpoint_ids)
        self.assertEqual(pairs["cpi_watch", "eia_jet"][1]["relationship"], "input_cost")
        self.assertEqual(rows["new_vehicles"]["external_links"][0]["relationship"], "reference_only")
        self.assertNotIn("feed", rows["new_vehicles"]["external_links"][0])

    def test_publish_deterministic_and_preserves_newer_month(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "internal.json"
            report = {"schema_version": SCHEMA, "reference_period": "2026-10"}
            self.assertTrue(publish(report, path))
            body = path.read_bytes()
            self.assertFalse(publish(report, path))
            with self.assertRaises(ValueError):
                publish({**report, "reference_period": "2026-09"}, path)
            self.assertEqual(path.read_bytes(), body)

    def test_spike_uses_only_prior_calendar_months(self):
        t = "2026-10"
        data = {shift(t, -i): .1 for i in range(1, 25)}
        data.update({t: .2, shift(t, 1): 50})
        self.assertTrue(features(data, t)["positive_spike"])
        data.pop(shift(t, -2))
        self.assertIsNone(features(data, t)["avg_3m_mom_pct"])
        self.assertIsNone(features(data, t)["positive_spike"])

    def test_insurance_is_not_automatically_terminal(self):
        f = {k: dict(mom_pct=-.1, avg_3m_mom_pct=0, positive_spike=False) for k in AUTO}
        f[INS].update(mom_pct=2, positive_spike=True)
        self.assertEqual(vehicle(f), "possible_residual_insurance_pressure")
        f[REPAIR]["mom_pct"] = .3
        self.assertEqual(vehicle(f), "insurance_spike_unresolved")
        f[NEW]["positive_spike"] = True
        self.assertEqual(vehicle(f), "vehicle_price_pressure_watch")
        del f[REPAIR]
        self.assertEqual(vehicle(f), "insufficient_data")

    def test_no_movers_or_external_required(self):
        result = assess({"series": []}, {"relationships": [
            dict(id="rent", type="measurement_link", source_ids=["rent"], target_ids=["oer"]),
            dict(id="external", type="external_input_required")]}, "2026-10")
        self.assertFalse(result["forecast_active"])
        self.assertEqual(result["internal_paths"][0]["missing_ids"], ["rent", "oer"])
        self.assertEqual(len(result["internal_paths"]), 1)

    def test_replay_excludes_right_censored_events(self):
        from macro_monitor.cpi.internal_watch import replay
        start = "2020-01"
        months = [shift(start, i) for i in range(28)]
        auto = {k: dict.fromkeys(months, .1) for k in AUTO}
        auto[NEW][months[-4]] = 1
        for m in months[-3:]:
            for k in AUTO:
                auto[k][m] = 2
        self.assertEqual(replay(auto, months[-2])["results"]["new"]["flagged"], [0, 0])
        self.assertEqual(replay(auto, months[-1])["results"]["new"]["flagged"], [1, 1])
