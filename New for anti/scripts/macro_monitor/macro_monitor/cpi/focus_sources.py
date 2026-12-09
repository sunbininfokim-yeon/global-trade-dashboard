"""Cross-links to existing CPI source files, not a join across observation periods."""

from .focus_ppi import SERIES as PPI_SERIES

SOURCE_FEEDS = {
    "usda_egg": {"file": "us_cpi_food_watch_v1.json", "rows_path": ["external_prices"]},
    "usda_wholesale": {"file": "us_cpi_food_watch_v1.json", "rows_path": ["weekly_food_watch", "rows"]},
    "usda_promo": {"file": "us_cpi_food_watch_v1.json", "rows_path": ["weekly_food_watch", "retail_produce", "rows"]},
    "cpi_watch": {"file": "us_cpi_watch_v1.json", "rows_path": ["external_prices"]},
}

_GROCERY_SOURCES = {
    "eggs": ("usda_egg", "usda_shell_eggs"),
    "beef": ("usda_wholesale", "beef"), "pork": ("usda_wholesale", "pork"),
    "chicken": ("usda_wholesale", "chicken"), "cheese": ("usda_wholesale", "cheese"),
    # AMS butter is an upstream quote for one of the products in this CPI.
    "butter_margarine": ("usda_wholesale", "butter"),
}

_PRODUCE_SOURCES = {
    "apples": ("granny_smith_apples",),
    "bananas": ("bananas",),
    "citrus_fruits": ("navel_oranges",),
    "other_fresh_fruits": ("hass_avocados", "red_seedless_grapes"),
    "potatoes": ("russet_potatoes",),
    "tomatoes": ("grape_tomatoes",),
    "lettuce": ("romaine_hearts",),
    "other_fresh_vegetables": ("yellow_onions", "baby_carrots", "broccoli_crowns"),
}

_MARKET_SOURCES = {
    "food_at_home": ("food_inputs", "input_cost"),
    "gasoline": ("eia_gasoline", "same_product_different_sample"),
    "fuel_oil": ("eia_heating_oil", "same_product_different_sample"),
    "propane_kerosene_firewood": ("eia_residential_propane", "one_product_in_basket"),
    "airline_fares": ("eia_jet", "input_cost"),
    "motor_vehicle_insurance": ("auto_insurance_rate_actions", "local_rate_event"),
    "electricity": ("electricity_rate_actions", "local_rate_event"),
    "utility_gas": ("utility_gas_rate_actions", "local_rate_event"),
    "rent_primary": ("zori", "different_market_sample"),
    "used_cars_and_trucks": ("manheim", "upstream_wholesale"),
    **{spec[0]: (key, "producer_price_context") for key, spec in PPI_SERIES.items()},
}

_RESEARCH_LINKS = {
    "new_vehicles": ("Kelley Blue Book · 신차 평균 거래가격",
                     "https://www.coxautoinc.com/insights/sept-2026-atp-report/",
                     "차종 판매 구성에 영향을 받는 평균 거래가격; 자동 수집하지 않음"),
    "outpatient_hospital_services": (
        "CMS · 병원 외래 수가 공고",
        "https://www.cms.gov/medicare/payment/prospective-payment-systems/hospital-outpatient/regulations-notices",
        "메디케어의 제도별 적용 요율; 민간보험 및 BLS 병원 외래 물가와 다름"),
}


def external_links(item_id):
    links = []
    if food := _GROCERY_SOURCES.get(item_id):
        links.append({"feed": food[0], "row_id": food[1], "relationship": "upstream_wholesale"})
    for row_id in _PRODUCE_SOURCES.get(item_id, ()):
        links.append({"feed": "usda_promo", "row_id": row_id,
                      "relationship": "promotion_sample_in_basket"})
    if market := _MARKET_SOURCES.get(item_id):
        links.append({"feed": "cpi_watch", "row_id": market[0], "relationship": market[1]})
    if reference := _RESEARCH_LINKS.get(item_id):
        label, url, note = reference
        links.append({"relationship": "reference_only", "label_ko": label,
                      "source_url": url, "note_ko": note})
    return links
