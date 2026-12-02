"""Same-month external evidence after a BLS CPI release, not attribution."""
from datetime import date
from math import ceil, isfinite

from .monthly import monthly_changes, shift

# Exact BLS items only. Never use motor fuel for gasoline, or transit for fares.
SOURCES = {
    "gasoline": ("eia_gasoline", True),
    "airline_fares": ("eia_jet", False),
    "eggs": ("usda_shell_eggs", True),
    "motor_vehicle_insurance": ("auto_insurance_rate_actions", False),
    "electricity": ("electricity_rate_actions", True),
    "utility_gas": ("utility_gas_rate_actions", True),
    "rent_primary": ("zori", False),
    "used_cars_and_trucks": ("manheim", False),
}


def unusual_items(history, month):
    rows = []
    for s in history["series"]:
        if not s["series_id"].startswith("CUSR"):
            continue
        changes = monthly_changes((o["date"], o["index"]) for o in s["observations"]
                                  if o["date"] <= month and o["data_status"] == "observed")
        now = changes.get(month)
        past = sorted(changes[m] for i in range(-36, 0) if (m := shift(month, i)) in changes)
        if now is None or len(past) < 24:
            continue
        lo, hi = (past[ceil(q * len(past)) - 1] for q in (.10, .90))
        direction = "up" if now > max(0, hi) else "down" if now < min(0, lo) else None
        if direction:
            rows.append({"item_id": s["id"], "label_ko": s["label_ko"], "series_id": s["series_id"],
                         "mom_pct": round(now, 4), "direction": direction,
                         "prior_p10_pct": round(lo, 4), "prior_p90_pct": round(hi, 4),
                         "baseline_months": len(past)})
    return rows


def archived_rows(watch, month, release_date):
    if not release_date:
        return {}
    verified = release_date.isoformat()
    captures = {}

    def record(row, day, scheduled, alert_id=None):
        if (not day or not (day < verified) or scheduled != verified
                or (row.get("observation", {}).get("observed_on") or day) > day):
            return
        if eia_comparison(row, month):
            captures[row["id"]] = (row, day, alert_id)

    brief = watch.get("briefing") or {}
    # A calendar day before the embargo suffices; same-day times are unknown.
    if brief.get("target_reference_period") == month:
        alerts = {a["source_id"]: a["id"] for a in brief.get("alerts", [])
                  if a.get("target_reference_period") == month}
        for row in watch.get("external_prices", []):
            record(row, brief.get("as_of_eastern"), brief.get("release_date"), alerts.get(row["id"]))
    for source, bucket in watch.get("pre_release_archive", {}).get(month, {}).items():
        for kind in ("latest", "first_alert"):
            c = bucket.get(kind, {})
            row = c.get("external_price", {})
            if row.get("id") == source:
                record(row, c.get("as_of_eastern"), c.get("release_date"), c.get("alert_id"))
    return captures


def eia_comparison(row, month):
    obs = row.get("observation", {})
    value = obs.get("prior_month_matched_weeks_pct")
    observed_on = obs.get("observed_on") or ""
    if (obs.get("status") != "observed" or obs.get("reference_period") != month
            or observed_on[:7] != month or obs.get("matched_weeks", 0) < 3
            or not isfinite(value if isinstance(value, (int, float)) else float("nan"))):
        return None
    return {"latest_quote_date": observed_on,
            "matched_through": obs.get("market_screen", {}).get("matched_through"), "change_pct": value,
            "comparison": "matched_weeks_previous_month_nsa", "matched_weeks": obs["matched_weeks"],
            "source_url": row["source_url"]}


def sign(value):
    return "up" if value > 0 else "down" if value < 0 else "flat"


def attach(item, *, month, rates, food, eia, prior, release_date, previous):
    key = item["item_id"]
    source, headline_only = SOURCES[key]
    detail = {"source_id": source, "status": "no_verified_external_evidence", "direction_check": None}
    if source in ("eia_gasoline", "eia_jet"):
        if source in prior:
            row, capture_day, alert_id = prior[source]
            candidate = eia_comparison(row, month)
            detail.update(status="captured_before_release", **candidate, pre_release_alert_id=alert_id,
                          captured_on_eastern=capture_day)
        elif previous.get("status") == "captured_before_release" and previous.get("source_id") == source:
            candidate = previous
            detail.update(previous)
        else:
            fallback = eia(source)
            candidate = eia_comparison(fallback, month)
            if candidate:
                detail.update(status="retrospective_latest_vintage", **candidate)
            elif fallback.get("observation", {}).get("status") == "source_unavailable":
                detail["status"] = "source_unavailable"
        if candidate:
            other = sign(candidate["change_pct"])
            detail["direction_check"] = "flat" if other == "flat" else (
                "same_direction" if item["direction"] == other else "opposite_direction")
    elif source == "usda_shell_eggs":
        for row in food.get("external_prices", []):
            if row.get("id") != source:
                continue
            obs = row["observation"]
            if (obs["reference_date"][:7] == month and obs["prior_reference_date"][:7] == month
                    and (not release_date or date.fromisoformat(obs["reference_date"]) < release_date)):
                detail.update(status="individual_wholesale_quote_only", comparison="not_monthly_retail_cpi",
                              observed_through=obs["reference_date"], change_pct=obs["change_pct"],
                              source_url=row["source_url"])
    elif source.endswith("_rate_actions"):
        events = rates(source)
        if events:
            detail.update(status="verified_local_effective_orders", scope="not_national", events=events)
    elif source == "manheim":
        detail.update(status="link_only", source_url="https://press.manheim.com/industry-resources")
    elif source == "zori":
        detail.update(status="withheld_or_not_comparable_monthly", source_url="https://www.zillow.com/research/data/")
    return {**item, "headline_only": headline_only, "external_evidence": detail}


def build(history, month, *, release_date, watch, food, eia, rates, previous=None):
    prior = archived_rows(watch, month, release_date)
    iso_day = release_date.isoformat() if release_date else None
    previous = previous or {}
    saved = {}
    if (previous.get("schema_version") == "us-cpi-release-evidence-v1"
            and previous.get("reference_period") == month and previous.get("release_date") == iso_day):
        saved = {r["item_id"]: r["external_evidence"] for r in previous.get("rows", [])}
    items = unusual_items(history, month)
    return {"schema_version": "us-cpi-release-evidence-v1", "reference_period": month,
            "release_date": iso_day,
            "cpi_basis": "BLS_CPI_U_SA_MoM_latest_vintage", "forecast_active": False,
            "interpretation": "direction_comparison_not_causal_attribution",
            "rows": [attach(item, month=month, rates=rates, food=food, eia=eia, prior=prior,
                            release_date=release_date, previous=saved.get(item["item_id"], {}))
                     for item in items if item["item_id"] in SOURCES],
            "unmapped_spike_ids": [r["item_id"] for r in items if r["item_id"] not in SOURCES]}
