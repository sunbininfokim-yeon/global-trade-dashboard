"""Observed BLS CPI basket details; independent of movers and external watches."""

from math import isfinite

from .focus_sources import SOURCE_FEEDS, external_links
from .monthly import shift


# These are selected rows in the BLS hierarchy, not additive breakdowns.
GROUPS = {
    "grocery": (
        ("food_at_home", None),
        ("cereals_bakery", "food_at_home"),
        ("flour_mixes", "cereals_bakery"),
        ("bakery_products", "cereals_bakery"),
        ("bread", "bakery_products"),
        ("rice", "cereals_bakery"),
        ("breakfast_cereal", "cereals_bakery"),
        ("meat_poultry_fish_eggs", "food_at_home"),
        ("fish_seafood", "meat_poultry_fish_eggs"),
        ("beef", "meat_poultry_fish_eggs"),
        ("pork", "meat_poultry_fish_eggs"),
        ("poultry", "meat_poultry_fish_eggs"),
        ("chicken", "poultry"),
        ("other_poultry_turkey", "poultry"),
        ("eggs", "meat_poultry_fish_eggs"),
        ("dairy", "food_at_home"),
        ("milk", "dairy"),
        ("whole_milk", "milk"),
        ("cheese", "dairy"),
        ("fruits_vegetables", "food_at_home"),
        ("fresh_fruits_vegetables", "fruits_vegetables"),
        ("fresh_fruits", "fresh_fruits_vegetables"),
        ("apples", "fresh_fruits"),
        ("bananas", "fresh_fruits"),
        ("citrus_fruits", "fresh_fruits"),
        ("other_fresh_fruits", "fresh_fruits"),
        ("fresh_vegetables", "fresh_fruits_vegetables"),
        ("potatoes", "fresh_vegetables"),
        ("lettuce", "fresh_vegetables"),
        ("tomatoes", "fresh_vegetables"),
        ("other_fresh_vegetables", "fresh_vegetables"),
        ("processed_produce", "fruits_vegetables"),
        ("frozen_produce", "processed_produce"),
        ("nonalcoholic_beverages", "food_at_home"),
        ("coffee", "nonalcoholic_beverages"),
        ("juices_nonalcoholic_drinks", "nonalcoholic_beverages"),
        ("carbonated_drinks", "juices_nonalcoholic_drinks"),
        ("other_food_at_home", "food_at_home"),
        ("other_foods", "other_food_at_home"),
        ("sugar_sweets", "other_food_at_home"),
        ("fats_oils", "other_food_at_home"),
        ("butter_margarine", "fats_oils"),
    ),
    "restaurants": (
        ("food_away_from_home", None),
        ("full_service_meals", "food_away_from_home"),
        ("limited_service_meals", "food_away_from_home"),
    ),
    "services": (
        ("shelter", None),
        ("rent_primary", "shelter"),
        ("owners_equivalent_rent", "shelter"),
        ("lodging_away", "shelter"),
        ("hotels_motels", "lodging_away"),
        ("tenant_household_insurance", "shelter"),
        ("transportation_services", None),
        ("motor_vehicle_maintenance", "transportation_services"),
        ("motor_vehicle_insurance", "transportation_services"),
        ("motor_vehicle_fees", "transportation_services"),
        ("public_transportation", "transportation_services"),
        ("airline_fares", "public_transportation"),
        ("car_truck_rental", "transportation_services"),
        ("telephone_services", None),
        ("wireless_telephone", "telephone_services"),
        ("internet_services", None),
        ("tuition_childcare", None),
        ("college_tuition", "tuition_childcare"),
        ("elementary_high_school_tuition", "tuition_childcare"),
        ("daycare_preschool", "tuition_childcare"),
        ("recreation_services", None),
        ("cable_satellite_streaming", "recreation_services"),
        ("pet_vet_services", "recreation_services"),
        ("personal_care_services", None),
        ("water_sewer_trash", None),
        ("water_sewerage_maintenance", "water_sewer_trash"),
    ),
    "nonfood_goods": (
        ("apparel", None),
        ("women_girls_apparel", "apparel"),
        ("men_boys_apparel", "apparel"),
        ("footwear", "apparel"),
        ("furniture_bedding", None),
        ("appliances", None),
        ("housekeeping_supplies", None),
        ("tools_hardware", None),
        ("pet_products", None),
        ("personal_care_products", None),
        ("sporting_goods", None),
        ("new_vehicles", None),
        ("used_cars_and_trucks", None),
        ("motor_vehicle_parts", None),
    ),
    "energy": (
        ("energy", None),
        ("energy_commodities", "energy"),
        ("fuel_oil_other_fuels", "energy_commodities"),
        ("fuel_oil", "fuel_oil_other_fuels"),
        ("propane_kerosene_firewood", "fuel_oil_other_fuels"),
        ("motor_fuel", "energy_commodities"),
        ("gasoline", "motor_fuel"),
        ("energy_services", "energy"),
        ("electricity", "energy_services"),
        ("utility_gas", "energy_services"),
    ),
    "healthcare": (
        ("medical_care", None),
        ("medical_care_services", "medical_care"),
        ("professional_medical_services", "medical_care_services"),
        ("physicians_services", "professional_medical_services"),
        ("dental_services", "professional_medical_services"),
        ("eyeglasses_eye_care", "professional_medical_services"),
        ("other_medical_professionals", "professional_medical_services"),
        ("hospital_related_services", "medical_care_services"),
        ("hospital_services", "hospital_related_services"),
        ("inpatient_hospital_services", "hospital_services"),
        ("outpatient_hospital_services", "hospital_services"),
        ("nursing_homes_adult_day", "hospital_related_services"),
        ("home_health_care", "hospital_related_services"),
        ("health_insurance", "medical_care_services"),
        ("medical_care_commodities", "medical_care"),
        ("medicinal_drugs", "medical_care_commodities"),
        ("prescription_drugs", "medicinal_drugs"),
        ("nonprescription_drugs", "medicinal_drugs"),
        ("medical_equipment_supplies", "medical_care_commodities"),
    ),
}


def _levels(observations, periods):
    return {
        o["date"]: o["index"] for o in observations if o["date"] in periods
        and o["data_status"] == "observed" and o["index"] is not None
        and isfinite(o["index"]) and o["index"] > 0
    }


def _change(levels, month, base):
    if month in levels and base in levels:
        return round((levels[month] / levels[base] - 1) * 100, 4)
    return None


def build_monthly_focus(history, month, internal_items):
    by_id = {row["id"]: row for row in history["series"]}
    prev, year_ago = shift(month, -1), shift(month, -12)
    groups = []
    for group_id, entries in GROUPS.items():
        rows = []
        for item_id, parent in entries:
            if (row := by_id.get(item_id)) is None:
                continue
            series_id = row["series_id"]
            is_sa = series_id.startswith("CUSR")
            is_nsa = series_id.startswith("CUUR")
            if not (is_sa or is_nsa):
                raise ValueError(f"unexpected BLS CPI series {series_id}")
            levels = _levels(row["observations"], {month, prev, year_ago})
            yoy_id = series_id if is_nsa else row.get("unadjusted_series_id")
            if is_sa and yoy_id and yoy_id != "CUUR" + series_id[4:]:
                raise ValueError(f"mismatched NSA companion for {series_id}")
            nsa = levels if is_nsa else _levels(row.get("unadjusted_observations", []), {month, prev, year_ago})
            mom_sa = is_sa and row.get("focus_mom_adjustment") != "NSA"
            mom_levels, mom_id = (levels, series_id) if mom_sa else (nsa, yoy_id)
            if not mom_id:
                raise ValueError(f"missing NSA MoM series for {item_id}")
            rows.append({
                "item_id": item_id,
                "bls_item_code": series_id[8:],
                "parent_item_id": parent,
                "label_ko": row.get("label_ko"),
                "label_en": row.get("label_en"),
                "data_status": "observed" if month in mom_levels else "not_available",
                "mom_pct": _change(mom_levels, month, prev),
                "mom_adjustment": "SA" if mom_sa else "NSA",
                "mom_series_id": mom_id,
                "yoy_pct": _change(nsa, month, year_ago) if yoy_id else None,
                "yoy_adjustment": "NSA",
                "yoy_series_id": yoy_id,
                "positive_sa_spike": internal_items.get(item_id, {}).get("positive_spike") if mom_sa else None,
                "external_links": external_links(item_id),
            })
        groups.append({"id": group_id, "basket": "headline_and_core" if group_id in {"services", "nonfood_goods", "healthcare"}
                       else "headline_only", "expected_rows": len(entries), "rows": rows})
    return {"reference_period": month, "source": "BLS CPI-U", "forecast_active": False,
            "source_feeds": SOURCE_FEEDS, "groups": groups}
