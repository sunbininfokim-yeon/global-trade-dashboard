"""Build three-month fuel scenarios (the month of the run and the next two) and an annual
energy balance for the main gas and coal markets."""

import argparse
import json
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import numpy as np

from balance_sources import (EU_SIGNAL_MARKETS, GAS_NET, OFFICIAL_ANNUAL_COAL, REGIONS, SOURCES, STEO_PAGE,
                             coal_heat_contents, load_inputs, splice, steo_outlook)
from build import write_atomic
from sources import month_index, month_name

BASE_TEMPERATURE = 18
# Cooling degree days count daily means above 21 C (Eurostat's cooling threshold).
COOLING_BASE = 21
COAL_POWER_EFFICIENCY = 0.36
LNG_NCV_GJ_T = 49.2
# EIA's US average heat content of delivered natural gas (1,037 Btu/cf, gross), stated on the
# page so bcf for other markets reads as a 1,037 Btu/cf equivalent, not their own pipeline spec.
GAS_BTU_PER_CF = 1037
GAS_PJ_PER_BCF = GAS_BTU_PER_CF * 1e9 * 1055.05585262 / 1e15 * GAS_NET
# Reported power-plant coal series whose scope is the national power sector (power_fuel_burn_v1).
REPORTED_COAL_SCOPE = ("USA", "JPN", "EU27")
STEO_SERIES_USED = ("gas_bcfd", "lng_export_bcfd", "lng_import_bcfd", "power_coal_mmst")
ROOT = Path(__file__).resolve().parents[2]
OBSERVED_WINTERS = 15
OBSERVED_MIN_WINTERS = 8
OBSERVED_MIN_TRAINING = 36
FORECAST_MIN_WINTERS = 5
SCENARIOS = ("forecast", "noaa", "normal", "severe10", "severe20")
SEVERE = ("severe10", "severe20")
# Markets with at least this many months of gas demand, the latest within 18 months, get a gas outlook.
MIN_GAS_MONTHS = 60
CORE_MARKETS = ("KOR", "JPN", "CHN", "USA", "EU27")


def days(period):
    return monthrange(*map(int, period.split("-")))[1]


def window_periods(start):
    index = month_index(start)
    return [month_name(index + step) for step in range(3)]


def years_back(start, count):
    return month_name(month_index(start) - 12 * count)


def cutoff(issue, lag):
    return month_name(month_index(issue) - lag)


def published(series, as_of):
    return {period: value for period, value in series.items() if period < as_of}


def monthly_temperatures(stations):
    result = {}
    state = {}
    for stamp in sorted(set.intersection(*(set(site) for site in stations))):
        values = [site[stamp] for site in stations]
        if all(isinstance(value, (int, float)) and -65 < value < 65 for value in values):
            state.setdefault(stamp[:4] + "-" + stamp[4:6], []).extend(values)
    for period, values in state.items():
        if len(values) == days(period) * len(stations):
            result[period] = np.array(values)
    return result


def hdd(temperatures, anomaly=0):
    return float(np.maximum(0, BASE_TEMPERATURE - temperatures - anomaly).mean())


def cdd(temperatures, anomaly=0):
    return float(np.maximum(0, temperatures + anomaly - COOLING_BASE).mean())


def degree_days(temperatures, anomaly=0):
    return hdd(temperatures, anomaly), cdd(temperatures, anomaly)


def daily_normal(temperatures, last_year="2020"):
    return {month: np.concatenate([values for period, values in temperatures.items()
                                  if period[-2:] == month and "1991" <= period[:4] <= last_year])
            for month in (f"{m:02}" for m in range(1, 13))}


def comparable(series, target, training_through, count=3):
    return sorted(period for period in series if period <= training_through and period[-2:] == target[-2:])[-count:]


def seasonal(series, target, training_through):
    periods = comparable(series, target, training_through)
    return mean(series[period] / days(period) for period in periods) * days(target) if len(periods) >= 2 else None


def solve_rates(sample, columns):
    """Least squares on the given columns; a negative heating or cooling rate has no physical
    reading, so that term is dropped and the rest refitted."""
    active = list(columns)
    while any(index in (0, 1) for index in active):
        rates = dict(zip(active, np.linalg.lstsq(sample[:, active], sample[:, 4], rcond=None)[0]))
        negative = [index for index in (0, 1) if rates.get(index, 0) < 0]
        if not negative:
            if rates.get(0, 0) <= 0 and rates.get(1, 0) <= 0:
                return None
            return float(rates.get(0, 0)), float(rates.get(1, 0)), float(rates.get(2, 0))
        active.remove(min(negative, key=lambda index: rates[index]))
    return None


def fit_weather(series, observed, nino, through, minimum=60):
    # Monthly fixed effects and a linear nuisance trend prevent secular growth loading on the
    # degree days. Columns: HDD, CDD, Nino 3.4, trend, daily demand.
    groups = defaultdict(list)
    start = cutoff(through, 120)
    for period in sorted(series.keys() & observed.keys() & nino.keys()):
        if start < period <= through:
            heating, cooling = observed[period]
            groups[period[-2:]].append([heating, cooling, np.clip(nino[period], -3, 3),
                                        (month_index(period) - month_index(start)) / 12,
                                        series[period] / days(period)])
    centered = [np.array(rows) - np.mean(rows, axis=0) for rows in groups.values() if len(rows) >= 3]
    if not centered or sum(map(len, centered)) < minimum:
        return {}
    sample = np.concatenate(centered)
    result = {}
    for model, columns in (("hdd", [0, 1, 3]), ("hdd_enso", [0, 1, 2, 3])):
        rates = solve_rates(sample, columns)
        if rates:
            result[model] = rates
    return result


def weather_cases(climate, target, signal=None, severe=None):
    """Daily-mean HDD, CDD and Nino 3.4 for each weather case of one month."""
    normal_days = climate[target[-2:]]
    cases = {"normal": (*degree_days(normal_days), 0)}
    for name, anomaly in (severe or {}).items():
        cases[name] = (*degree_days(normal_days, anomaly), 0)
    if signal:
        cases["forecast"] = (*degree_days(normal_days, signal["air_c"]),
                             float(np.clip(signal.get("nino34_c", 0), -3, 3)))
    return cases


def weather_row(series, observed, nino, coefficients, target, through, cases):
    history = comparable(series.keys() & observed.keys() & nino.keys(), target, through)
    if len(history) < 2:
        return {}
    base = mean(series[period] / days(period) for period in history)
    history_hdd = mean(observed[period][0] for period in history)
    history_cdd = mean(observed[period][1] for period in history)
    history_enso = mean(np.clip(nino[period], -3, 3) for period in history)
    result = {"seasonal": {"normal": base * days(target)}}
    for name, (hdd_rate, cdd_rate, sst_rate) in coefficients.items():
        result[name] = {case: float(max(0, base + hdd_rate * (heating - history_hdd) + cdd_rate * (cooling - history_cdd)
                                        + sst_rate * (sst - history_enso)) * days(target))
                        for case, (heating, cooling, sst) in cases.items()}
    return result


def window_totals(temperatures, start, first=1991, last=2020):
    """HDD and CDD of the same three calendar months in each year of the record whose window
    ends in 1991-2020 (Dec-Feb windows therefore start 1990-2019)."""
    totals = {}
    for year in range(first - 1, last + 1):
        periods = window_periods(f"{year}-{start[5:]}")
        if first <= int(periods[-1][:4]) <= last and all(period in temperatures for period in periods):
            totals[periods[0][:4]] = (sum(hdd(temperatures[period]) * days(period) for period in periods),
                                      sum(cdd(temperatures[period]) * days(period) for period in periods))
    return totals


def return_period_severe(temperatures, climate, start):
    """Uniform temperature shifts whose window degree days equal the 1-in-10 and 1-in-20 severe
    case of the 1991-2020 record. A window whose normal heating degree days outweigh its
    cooling degree days is judged on cold (HDD), otherwise on heat (CDD)."""
    totals = window_totals(temperatures, start)
    if len(totals) < 25:
        return {}, None
    periods = window_periods(start)

    def window(anomaly):
        values = [degree_days(climate[period[-2:]], anomaly) for period in periods]
        return (sum(value[0] * days(period) for value, period in zip(values, periods)),
                sum(value[1] * days(period) for value, period in zip(values, periods)))

    normal = window(0)
    kind = "cold" if normal[0] >= normal[1] else "hot"
    column = 0 if kind == "cold" else 1
    result = {}
    for name, quantile in (("severe10", 0.9), ("severe20", 0.95)):
        goal = float(np.quantile([value[column] for value in totals.values()], quantile))
        low, high = -20.0, 20.0
        for _ in range(60):
            middle = (low + high) / 2
            above = window(middle)[column] > goal
            # HDD falls as the shift warms; CDD rises.
            if (kind == "cold") == above:
                low = middle
            else:
                high = middle
        result[name] = round((low + high) / 2, 3)
    summary = {"kind": kind, "years": len(totals), "from": min(totals), "through": max(totals),
               "normal_hdd": round(normal[0], 1), "normal_cdd": round(normal[1], 1),
               **{name: {"anomaly_c": anomaly, "hdd": round(window(anomaly)[0], 1), "cdd": round(window(anomaly)[1], 1)}
                  for name, anomaly in result.items()}}
    return result, summary


def released_issue(as_of):
    """The latest NMME issue out by as_of (issues come out on the 8th)."""
    return as_of[:7] if as_of[8:10] >= "08" else month_name(month_index(as_of[:7]) - 1)


def archive_issues(directory, as_of):
    # Every monthly issue from 2019-01 on must be present. A partial cache (global_outlook
    # timed out half way) once validated on 2 winters instead of 7 and dropped the forecast,
    # yet the file was written as if nothing had happened.
    last = released_issue(as_of)
    missing = [month_name(index) for index in range(month_index("2019-01"), month_index(last) + 1)
               if not (directory / f"{month_name(index)}.json").exists()]
    if missing:
        raise RuntimeError(f"NMME market summaries missing for {', '.join(missing[:6])} in {directory}; "
                           "rerun global_outlook.py before the balance outlook")
    output = {region: {} for region in REGIONS}
    for source in sorted(directory.glob("[0-9][0-9][0-9][0-9]-[0-9][0-9].json")):
        issue = source.stem
        if issue > last:
            continue
        countries = json.loads(source.read_text())
        for region in REGIONS:
            if region != "EU27":
                output[region][issue] = countries.get(region, {})
                continue
            rows = [countries.get(code, {}) for code in EU_SIGNAL_MARKETS]
            output[region][issue] = {
                period: {**rows[0][period], "air_c": mean(row[period]["air_c"] for row in rows)}
                for period in rows[0] if all(period in row for row in rows)}
    return output


def validation(series, observed, nino, temperatures, climate, archived, start, issue, count=OBSERVED_WINTERS):
    """Replay the same window in earlier years with the NMME issue that sat as far ahead of it
    as today's issue sits ahead of this window."""
    lead = month_index(start) - month_index(issue)
    windows = []
    for back in range(count, 0, -1):
        replay = years_back(start, back)
        replay_issue = month_name(month_index(replay) - lead)
        signals = archived.get(replay_issue)
        periods = window_periods(replay)
        if not signals or not all(period in series and period in signals for period in periods):
            continue
        through = cutoff(replay, 4)
        reference = daily_normal(temperatures, str(int(replay_issue[:4]) - 1)) if replay_issue[:4] <= "2020" else climate
        rates = fit_weather(series, observed, nino, through)
        predictions = [weather_row(series, observed, nino, rates, period, through,
                                   weather_cases(reference, period, signals[period]))
                       for period in periods]
        if not all(predictions):
            continue
        possible = set.intersection(*(set(result) for result in predictions))
        actual = sum(series[period] for period in periods)
        results = {model: sum(row[model]["normal" if model == "seasonal" else "forecast"] for row in predictions)
                   for model in possible}
        windows.append((replay[:4], actual, results))
    return windows


def score(winters, candidate, baseline):
    paired = [(year, actual, forecasts) for year, actual, forecasts in winters
              if candidate in forecasts and baseline in forecasts]
    if not paired:
        return None
    return {"winters": len(paired), "from": paired[0][0], "through": paired[-1][0],
            "baseline_mae_pj": round(mean(abs(row[2][baseline] - row[1]) for row in paired), 2),
            "candidate_mae_pj": round(mean(abs(row[2][candidate] - row[1]) for row in paired), 2)}


def improves(result, minimum):
    return bool(result and result["winters"] >= minimum and result["baseline_mae_pj"] > 0
                and result["candidate_mae_pj"] <= result["baseline_mae_pj"] * 0.95)


def observed_validation(series, observed, nino, start, count=OBSERVED_WINTERS):
    """Replay the same three calendar months of earlier years with the temperatures that
    actually occurred.

    Each window is fitted only on months published four months before it starts, so this
    measures whether a market's demand follows degree days at all, separately from whether
    NOAA's forecast of the temperature was right."""
    winters = []
    for back in range(count, 0, -1):
        replay = years_back(start, back)
        periods = window_periods(replay)
        if not all(period in series and period in observed and period in nino for period in periods):
            continue
        through = cutoff(replay, 4)
        rates = fit_weather(series, observed, nino, through, minimum=OBSERVED_MIN_TRAINING)
        predictions = [weather_row(series, observed, nino, rates, period, through,
                                   {"observed": (*observed[period], float(np.clip(nino[period], -3, 3)))})
                       for period in periods]
        if not all(predictions):
            continue
        possible = set.intersection(*(set(result) for result in predictions))
        results = {model: sum(row[model]["normal" if model == "seasonal" else "observed"] for row in predictions)
                   for model in possible}
        winters.append((replay[:4], sum(series[period] for period in periods), results))
    return winters


def market_method(observed):
    """Each market keeps the structure its own observed-temperature record supports."""
    # Nino 3.4 is judged against HDD alone and against the seasonal baseline: in Korea HDD
    # alone ties the baseline while HDD with Nino 3.4 beats both.
    weather = score(observed, "hdd", "seasonal")
    enso = score(observed, "hdd_enso", "hdd")
    enso_alone = score(observed, "hdd_enso", "seasonal")
    method = "hdd" if improves(weather, OBSERVED_MIN_WINTERS) else "seasonal"
    if improves(enso, OBSERVED_MIN_WINTERS) and improves(enso_alone, OBSERVED_MIN_WINTERS):
        method = "hdd_enso"
    return method, weather, enso


def gas_demand(gas, as_of):
    demand = gas.get("demand") or gas.get("calculated_demand") or {}
    recent = demand and month_index(as_of) - month_index(max(demand)) <= 18
    return demand if recent and len(demand) >= MIN_GAS_MONTHS else None


def gas_forecast(gas, weather, nino, archived, issue, periods, as_of):
    demand = gas_demand(gas, as_of)
    if demand is None:
        return None
    start = periods[0]
    normal = daily_normal(weather)
    observed = {period: degree_days(values) for period, values in weather.items()}
    chosen, weather_score, enso_score = market_method(observed_validation(demand, observed, nino, start))
    noaa_score = score(validation(demand, observed, nino, weather, normal, archived, start, issue), chosen, "seasonal") \
        if chosen != "seasonal" else None
    forecast_verified = improves(noaa_score, FORECAST_MIN_WINTERS)
    through = cutoff(start, 4)
    coefficients = fit_weather(demand, observed, nino, through)
    if chosen not in coefficients:
        chosen, forecast_verified = "seasonal", False
    structure = chosen if chosen != "seasonal" else "hdd"
    severe, severe_summary = return_period_severe(weather, normal, start)
    signals = archived.get(issue, {})
    # A stopped LNG series (Indonesia's imports end in 2023) would otherwise stand in as today's level.
    lng = {flow: series for flow in ("lng_import", "lng_export")
           if (series := gas.get(flow)) and month_index(as_of) - month_index(max(series)) <= 18}
    rows = []
    for period in periods:
        signal = signals.get(period)
        forecast = weather_row(demand, observed, nino, coefficients, period, through,
                               weather_cases(normal, period, signal, severe))
        baseline = seasonal(demand, period, through)
        adopted = forecast.get(chosen, {})
        structural = forecast.get(structure, {})
        actual = demand.get(period)
        reference = adopted.get("normal", baseline)
        shifted = {case: max(0, reference + structural[case] - structural["normal"])
                   for case in ("forecast", *severe) if reference is not None and case in structural}
        outlook = shifted.get("forecast") if forecast_verified else reference
        rows.append({
            "period": period, "actual_pj": actual, "normal_pj": reference, "seasonal_pj": baseline,
            "forecast_pj": actual if actual is not None else outlook,
            "noaa_pj": shifted.get("forecast"), "severe10_pj": shifted.get("severe10"),
            "severe20_pj": shifted.get("severe20"),
            "normal_hdd": hdd(normal[period[-2:]]) * days(period), "normal_cdd": cdd(normal[period[-2:]]) * days(period),
            "projected_hdd": hdd(normal[period[-2:]], signal["air_c"]) * days(period) if signal else None,
            "projected_cdd": cdd(normal[period[-2:]], signal["air_c"]) * days(period) if signal else None,
            "air_c": signal["air_c"] if signal else None,
            "nino34_c": signal.get("nino34_c") if signal else None,
            "weather_issue": signal["released_at"] if signal else None,
            "lng_import_pj": lng.get("lng_import", {}).get(period, seasonal(lng.get("lng_import", {}), period, through)),
            "lng_export_pj": lng.get("lng_export", {}).get(period, seasonal(lng.get("lng_export", {}), period, through)),
        })
    split = {flow: gas.get(flow, {}) for flow in ("power_heat", "industry", "other")}
    return {
        "method": chosen, "weather_verified": forecast_verified and all(signals.get(p) for p in periods),
        "demand_scope": "observed" if gas.get("demand") else "calculated",
        "cold_warm_verified": chosen != "seasonal",
        "verified": {"observed": {"weather": weather_score, "enso": enso_score}, "noaa": noaa_score},
        "severe_return": severe_summary,
        "temperature_history": {"from": min(weather), "through": max(weather), "points": 5},
        "actual_from": min(demand), "actual_through": max(demand), "actual_months": len(demand),
        "months": rows, "recent_gas": list_points(demand, 24),
        "latest_flows": {flow: latest(series) for flow, series in gas.items() if series and flow != "calculated_demand"},
        "sectors": {key: latest(series) for key, series in split.items() if series},
    }


def latest(series):
    if not series:
        return None
    period = max(series)
    return {"period": period, "value": series[period]}


def list_points(series, limit=None):
    periods = sorted(series)
    return [{"period": period, "value": series[period]} for period in (periods[-limit:] if limit else periods)]


def power_forecast(power, periods, as_of):
    coal, total = power.get("coal"), power.get("total")
    if not coal or not total or month_index(as_of) - month_index(max(coal)) > 12:
        return None
    training_through = cutoff(periods[0], 3)
    months = []
    for period in periods:
        aligned = comparable(coal.keys() & total.keys(), period, training_through)
        generation = seasonal(total, period, training_through)
        share = sum(coal[key] for key in aligned) / sum(total[key] for key in aligned) if aligned else None
        if generation is None or share is None:
            return None
        if period in coal and period in total and total[period] > 0:
            generation = total[period]
            share = coal[period] / generation
        months.append({"period": period, "electricity_pj": generation, "coal_share": share,
                       "coal_input_pj": generation * share / COAL_POWER_EFFICIENCY, "observed_output": period in coal})
    previous = [month_name(month_index(period) - 12) for period in periods]
    last_same = sum(coal[key] for key in previous) / COAL_POWER_EFFICIENCY if all(key in coal for key in previous) else None
    return {"months": months, "efficiency": COAL_POWER_EFFICIENCY, "actual_through": max(coal),
            "last_winter_input_pj": last_same}


def calibrate_coal(power, coal_output, burnt_mt, heat_content, months=12):
    """Scale the Ember-based coal estimate to the coal the power stations actually burnt: the
    ratio of reported tonnes to estimated tonnes over the latest months both cover. It absorbs
    the fleet's real efficiency and the coal's real heat content."""
    overlap = sorted(set(coal_output) & set(burnt_mt))[-months:]
    if len(overlap) < months:
        return
    estimated = sum(coal_output[period] / COAL_POWER_EFFICIENCY / heat_content["gj_per_t"] for period in overlap)
    factor = sum(burnt_mt[period] for period in overlap) / estimated
    for row in power["months"]:
        row["coal_demand_mt"] = row["coal_input_mt"] * factor
        row["coal_demand_pj"] = row["coal_input_pj"] * factor
    power["coal_demand"] = {"basis": "calibrated", "factor": round(factor, 4), "source": "india_monthly",
                            "window": [overlap[0], overlap[-1]], "burnt_mt": round(sum(burnt_mt[p] for p in overlap), 1),
                            "implied_efficiency": round(COAL_POWER_EFFICIENCY / factor, 4)}


def power_weather(power, total, weather, nino, archived, issue, periods):
    """Coal demand per weather case: total generation follows degree days with the same fit and
    replay as gas; the generation change is met at the month's coal share and the basis's
    efficiency. The adopted coal demand itself stays the normal case."""
    if not total:
        return {"method": "seasonal", "cold_warm_verified": False}
    start = periods[0]
    normal = daily_normal(weather)
    observed = {period: degree_days(values) for period, values in weather.items()}
    chosen, weather_score, enso_score = market_method(observed_validation(total, observed, nino, start))
    through = cutoff(start, 4)
    coefficients = fit_weather(total, observed, nino, through)
    structure = chosen if chosen in coefficients else "hdd" if "hdd" in coefficients else None
    severe, summary = return_period_severe(weather, normal, start)
    signals = archived.get(issue, {})
    for row in power["months"]:
        period = row["period"]
        base = row.get("coal_demand_pj", row["coal_input_pj"])
        tonnes = row.get("coal_demand_mt")
        scale = base / row["coal_input_pj"] if row["coal_input_pj"] else 1
        cases = {case: base for case in SCENARIOS}
        result = weather_row(total, observed, nino, coefficients, period, through,
                             weather_cases(normal, period, signals.get(period), severe)).get(structure) if structure else None
        if result:
            for case, key in (("noaa", "forecast"), *((name, name) for name in SEVERE)):
                if key in result:
                    extra = (result[key] - result["normal"]) * row["coal_share"] / COAL_POWER_EFFICIENCY * scale
                    cases[case] = max(0, base + extra)
                else:
                    cases[case] = None
        else:
            cases.update(noaa=None, **{name: None for name in SEVERE})
        for case, value in cases.items():
            row[f"coal_{case}_pj"] = value
            row[f"coal_{case}_mt"] = value * tonnes / base if value is not None and tonnes and base else None
    return {"method": chosen if chosen in coefficients or chosen == "seasonal" else "seasonal",
            "cold_warm_verified": chosen != "seasonal" and chosen in coefficients,
            "verified": {"weather": weather_score, "enso": enso_score}, "severe_return": summary}


def coal_demand(power, burn, code, periods, heat_content):
    """Winter power coal demand: the reported power-plant burn outlook where the reporting scope
    is the national power sector, otherwise the Ember-based estimate.

    Korea's monthly report covers KEPCO and its generating subsidiaries only; private coal
    plants are missing, so it is shown as a reference instead of the demand."""
    estimate = [row["coal_input_pj"] for row in power["months"]]
    market = (burn or {}).get("markets", {}).get(code, {})
    fuel = market.get("fuels", {}).get("coal")
    rows = {row["period"]: row for row in (fuel or {}).get("months", [])}
    usable = bool(fuel and burn.get("periods") == periods and all(period in rows for period in periods)
                  and (fuel["unit"] == "PJ" or heat_content))

    def converted(value):
        if fuel["unit"] == "PJ":
            return value, value / heat_content["gj_per_t"] if heat_content else None
        return value * heat_content["gj_per_t"] / 1e6, value / 1e6

    reported = [converted(rows[period]["point"]) for period in periods] if usable else None
    adopt = bool(reported) and code in REPORTED_COAL_SCOPE
    for index, row in enumerate(power["months"]):
        pj, mt = reported[index] if adopt else (estimate[index], row.get("coal_input_mt"))
        row.update(coal_demand_pj=pj, coal_demand_mt=mt)
        if adopt:
            source = rows[periods[index]]
            low, high = (converted(source[key])[0] if source.get(key) is not None else None for key in ("lo", "hi"))
            row.update(coal_demand_lo_pj=low, coal_demand_hi_pj=high)
    summary = {"basis": "reported" if adopt else "estimate"}
    if reported:
        info = {"label": fuel["label"], "scope": market.get("scope"), "source": market.get("source"),
                "actual_through": fuel["actual_through"], "method": fuel["months"][0]["method"],
                "pj": sum(value[0] for value in reported),
                "mt": sum(value[1] for value in reported) if all(value[1] is not None for value in reported) else None}
        summary["reported" if adopt else "reference"] = info
        if adopt and info["pj"] > 0:
            # Same generation and coal share, so the reported burn implies the fleet's efficiency.
            summary["implied_efficiency"] = COAL_POWER_EFFICIENCY * sum(estimate) / info["pj"]
    return summary


SHORT_TON_T = 0.90718474


def apply_official(gas, power, steo, periods, heat_content, as_of):
    """Adopt EIA's Short-Term Energy Outlook for the US: gas consumption, LNG trade and
    electric-power coal. The other weather cases keep the model's temperature effect, added to
    the official level; the model's own outlook stays alongside for comparison."""
    series = (steo or {}).get("series", {})
    released = (steo or {}).get("released")
    if not released or released > as_of or not all(period in series.get(key, {}) for key in STEO_SERIES_USED
                                                   for period in periods):
        return None
    for row in gas["months"]:
        period = row["period"]
        to_pj = days(period) * GAS_PJ_PER_BCF
        official = series["gas_bcfd"][period] * to_pj
        model = row["forecast_pj"]
        row["model_pj"] = model
        if row["actual_pj"] is None:
            row["forecast_pj"] = official
            for case in ("normal", "noaa", *SEVERE):
                if row.get(case + "_pj") is not None:
                    row[case + "_pj"] = max(0, official + (row[case + "_pj"] - model))
        row["lng_export_pj"] = series["lng_export_bcfd"][period] * to_pj
        row["lng_import_pj"] = series["lng_import_bcfd"][period] * to_pj
    gas["official"] = {"label": "EIA 단기에너지전망(STEO)", "url": STEO_PAGE, "released": released,
                       "model_pj": sum(row["model_pj"] for row in gas["months"])}
    if heat_content:
        for row in power["months"]:
            tonnes = series["power_coal_mmst"][row["period"]] * SHORT_TON_T
            row.update(coal_demand_mt=tonnes, coal_demand_pj=tonnes * heat_content["gj_per_t"])
        estimate = sum(row["coal_input_pj"] for row in power["months"])
        official = sum(row["coal_demand_pj"] for row in power["months"])
        previous = power.get("coal_demand", {})
        power["coal_demand"] = {"basis": "official", "label": "EIA 단기에너지전망(STEO) 전력 부문",
                                "url": STEO_PAGE, "released": released,
                                "implied_efficiency": COAL_POWER_EFFICIENCY * estimate / official if official else None,
                                **({"reference": previous["reported"]} if previous.get("reported") else {})}
    return released


def lng_need(gas):
    """LNG each weather case calls for in a net LNG importer: the usual same-month imports plus
    the gap between that case's demand and the usual same-month demand. Pipeline contracts and
    domestic output are held at their usual level, so the swing lands on LNG (in Europe it can
    also come out of storage first)."""
    rows = gas["months"]
    imports = sum(row.get("lng_import_pj") or 0 for row in rows)
    exports = sum(row.get("lng_export_pj") or 0 for row in rows)
    if imports <= exports:
        return False
    for row in rows:
        need = {}
        for case in SCENARIOS:
            demand = row.get(case + "_pj")
            if row["actual_pj"] is not None:
                need[case] = row.get("lng_import_pj")
            elif demand is not None and row.get("seasonal_pj") is not None and row.get("lng_import_pj") is not None:
                need[case] = max(0, row["lng_import_pj"] + demand - row["seasonal_pj"])
        row["lng_need_pj"] = need
    return True


def annual_point(series, target, method):
    recent = sorted(year for year in series if year < target)[-5:]
    if not recent:
        return None
    values = [series[year] for year in recent]
    if method == "previous":
        return values[-1]
    if method == "mean":
        return mean(values[-3:])
    slope = np.polyfit([int(year) for year in recent], values, 1)[0] if len(recent) >= 3 else 0
    return max(0, float(values[-1] + slope * (int(target) - int(recent[-1]))))


def annual_outlook(flows, year):
    demand = flows["demand"]
    last = max(demand)
    methods = ("previous", "mean", "trend")
    horizon = int(year) - int(last)
    observed = [(period, {key: value for key, value in demand.items() if int(key) <= int(period) - horizon})
                for period in sorted(demand)[-10:]]
    observed = [(period, training) for period, training in observed if len(training) >= 5]
    errors = {name: mean(abs(demand[period] - annual_point(training, period, name))
                         for period, training in observed) for name in methods}
    best = min(errors, key=errors.get)
    method = best if errors[best] < 0.95 * errors["previous"] else "previous"
    return {
        "actual": list_points(demand), "latest_flows": {key: latest(series) for key, series in flows.items() if series},
        "outlook": {"year": year, "value": annual_point(demand, year, method), "method": method,
                    "years_ahead": horizon, "backtest_years": len(observed),
                    "mae_pj": errors[method], "persistence_mae_pj": errors["previous"]},
    }


def power_gas_efficiency(gas, power, as_of, minimum=12):
    """Gas-fired generation over gas burnt for power (JODI MAINTOT) in the months both report,
    per market; markets without such an overlap use the median of the others."""
    own = {}
    for code in REGIONS:
        fuel = {period: value for period, value in gas.get(code, {}).get("power_heat", {}).items() if period < as_of}
        output = power.get(code, {}).get("gas", {})
        overlap = sorted(set(fuel) & set(output))
        if len(overlap) >= minimum and sum(fuel[period] for period in overlap) > 0:
            value = sum(output[period] for period in overlap) / sum(fuel[period] for period in overlap)
            if 0.25 < value < 0.65:
                own[code] = {"efficiency": value, "months": len(overlap), "basis": "own"}
    # The fallback is the median of the South and Southeast Asian markets only: their fleets
    # (older open-cycle and steam units) run well below the US or EU combined-cycle average.
    values = [item["efficiency"] for code, item in own.items() if code not in CORE_MARKETS]
    median = float(np.median(values)) if values else None
    return own, median


def power_gas(power_region, code, own, median):
    """Gas burnt for power from Ember gas-fired generation, for markets whose gas demand series
    has stopped: generation divided by the market's own or the regional efficiency."""
    output = power_region.get("gas")
    choice = own.get(code) or ({"efficiency": median, "basis": "median"} if median else None)
    if not output or not choice:
        return None, None
    return ({"demand": {period: value / choice["efficiency"] for period, value in output.items()}},
            {**choice, "efficiency": round(choice["efficiency"], 4)})


def official_coal(code, periods, heat_content):
    """Monthly power coal from an official annual figure, spread by calendar days."""
    source = OFFICIAL_ANNUAL_COAL.get(code)
    if not source or not heat_content:
        return None
    years = source["annual_mt"]
    months = []
    for period in periods:
        year = period[:4] if period[:4] in years else max(years)
        tonnes = years[year] * days(period) / (366 if int(year) % 4 == 0 else 365)
        months.append({"period": period, "coal_demand_mt": tonnes, "coal_demand_pj": tonnes * heat_content["gj_per_t"],
                       "coal_input_pj": tonnes * heat_content["gj_per_t"], "coal_input_mt": tonnes,
                       "official_year": year,
                       **{f"coal_{case}_mt": tonnes for case in SCENARIOS},
                       **{f"coal_{case}_pj": tonnes * heat_content["gj_per_t"] for case in SCENARIOS}})
    return {"months": months, "efficiency": None, "actual_through": None,
            "coal_heat": {**heat_content, "gj_per_t": round(heat_content["gj_per_t"], 2)},
            "coal_demand": {"basis": "official", "label": source["label"], "url": source["url"],
                            "released": source["released"], "annual_mt": years,
                            "carried": sorted({row["official_year"] for row in months if row["period"][:4] != row["official_year"]})},
            "weather": {"method": "official", "cold_warm_verified": False}}


def build_balance(inputs, archive, korea, as_of, coal_heat=None, burn=None, steo=None):
    annual, gas, power, temperatures, household, nino, *rest = inputs
    extras = rest[0] if rest else {}
    own_efficiency, median_efficiency = power_gas_efficiency(gas, power, as_of[:7])
    year = int(as_of[:4]) - (int(as_of[5:7]) <= 2)
    this_month = as_of[:7]
    periods = window_periods(this_month)
    issue = released_issue(as_of)
    regions = {}
    for code, (label, _, _, _) in REGIONS.items():
        gas_region = {flow: published(series, this_month) for flow, series in gas.get(code, {}).items()}
        power_region = {flow: published(series, this_month) for flow, series in power.get(code, {}).items()}
        national = {}
        for fuel, data in annual.items():
            flows = {flow: published(series, as_of[:4]) for flow, series in data.get(code, {}).items() if series}
            national[fuel] = annual_outlook(flows, str(year + 1)) if flows else None
        heat = None
        if code == "EU27":
            heat = {"annual_final": {category: latest(values) for category, values in household.items()},
                    "kind": "eurostat"}
        elif code == "KOR" and korea and korea.get("periods") == periods and korea["as_of"] <= as_of:
            sector = {item["id"]: item for item in korea["series"]}
            heat = {"kind": "korea", "home_gas_pj": sum(row["values"]["forecast"] for row in sector["gas_heat"]["scenarios"]) * GAS_NET,
                    "nonmetal_coal_kt": sum(row["values"]["forecast"] for row in sector["coal"]["scenarios"]),
                    "actual_through": sector["gas_heat"]["actual_through"]}
        long_series = extras.get("long_power", {}).get(code, {})
        power_outlook = power_forecast(power_region, periods, this_month)
        heat_content = (coal_heat or {}).get(code)
        if power_outlook:
            if heat_content:
                for row in power_outlook["months"]:
                    row["coal_input_mt"] = row["coal_input_pj"] / heat_content["gj_per_t"]
                power_outlook["coal_heat"] = {**heat_content, "gj_per_t": round(heat_content["gj_per_t"], 2)}
            power_outlook["coal_demand"] = coal_demand(power_outlook, burn, code, periods, heat_content)
            burnt = long_series.get("coal_mt")
            if burnt and heat_content and power_outlook["coal_demand"]["basis"] == "estimate":
                calibrate_coal(power_outlook, power_region.get("coal", {}), burnt, heat_content)
        if not power_outlook:
            power_outlook = official_coal(code, periods, heat_content)
        gas_outlook = gas_forecast(gas_region, monthly_temperatures(temperatures[code]),
                                   nino, archive.get(code, {}), issue, periods, this_month)
        if gas_outlook and code in extras:
            gas_outlook["extended"] = extras[code]
        if not gas_outlook and code not in CORE_MARKETS:
            proxy, efficiency = power_gas(power_region, code, own_efficiency, median_efficiency)
            gas_outlook = gas_forecast(proxy, monthly_temperatures(temperatures[code]), nino, archive.get(code, {}),
                                       issue, periods, this_month) if proxy else None
            if gas_outlook:
                gas_outlook.update(demand_scope="power", power_proxy=efficiency)
        if code == "USA" and gas_outlook and power_outlook:
            apply_official(gas_outlook, power_outlook, steo, periods, heat_content, as_of)
        if power_outlook and "weather" not in power_outlook:
            weather_total, lengthened = power_region.get("total"), None
            if long_series.get("total") and weather_total:
                weather_total, lengthened = splice(weather_total, long_series["total"])
            power_outlook["weather"] = power_weather(power_outlook, weather_total,
                                                     monthly_temperatures(temperatures[code]), nino,
                                                     archive.get(code, {}), issue, periods)
            if lengthened:
                power_outlook["weather"]["lengthened"] = {**lengthened, "source": "india_monthly" if code == "IND" else "eppo"}
        if gas_outlook:
            gas_outlook["lng_importer"] = lng_need(gas_outlook)
        if code in CORE_MARKETS and not (gas_outlook and power_outlook):
            raise ValueError(f"{code}: gas or power outlook missing for {periods}")
        if not (gas_outlook or power_outlook):
            continue
        regions[code] = {"label": label, "group": "core" if code in CORE_MARKETS else "south_asia",
                         "annual": national, "gas": gas_outlook, "power": power_outlook, "heat": heat}
    return {
        "schema_version": "energy_balance_outlook_v1", "as_of": as_of, "periods": periods,
        "scenarios": list(SCENARIOS),
        "forecast_issue": f"{issue}-08",
        "groups": {"core": "동북아·미국·EU", "south_asia": "남·동남아시아"},
        "conversion": {"gas_ncv_ratio": GAS_NET, "coal_power_efficiency": COAL_POWER_EFFICIENCY,
                       "lng_ncv_gj_t": LNG_NCV_GJ_T, "gas_pj_per_bcf": round(GAS_PJ_PER_BCF, 5),
                       "gas_btu_per_cf": GAS_BTU_PER_CF, "cooling_base_c": COOLING_BASE,
                       "heating_base_c": BASE_TEMPERATURE},
        "regions": regions, "sources": SOURCES,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--cache", type=Path, required=True, help="Source snapshot cache, use a fresh directory to update")
    parser.add_argument("--weather-cache", type=Path, required=True, help="Monthly NMME market summaries produced by global_outlook.py")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--output", type=Path, default=ROOT / "public/data/energy_balance_outlook_v1.json")
    args = parser.parse_args()
    as_of = str(args.as_of)
    korea_file = ROOT / "public/data/energy_heat_outlook_v1.json"
    korea = json.loads(korea_file.read_text()) if korea_file.exists() else None
    burn_file = ROOT / "public/data/power_fuel_burn_v1.json"
    burn = json.loads(burn_file.read_text()) if burn_file.exists() else None
    if burn and burn.get("as_of", "") > as_of:
        burn = None
    archive = archive_issues(args.weather_cache, as_of)
    if not any(archive.values()):
        raise ValueError("No released NOAA NMME market summaries")
    inputs = load_inputs(args.cache, args.as_of, args.workers)
    write_atomic(args.output, build_balance(inputs, archive, korea, as_of, coal_heat_contents(args.cache), burn,
                                            steo_outlook(args.cache)))


if __name__ == "__main__":
    main()
