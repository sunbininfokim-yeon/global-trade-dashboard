"""Build winter fuel scenarios and an annual energy balance for five markets."""

import argparse
import json
from calendar import monthrange
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import numpy as np

from balance_sources import (EU_SIGNAL_MARKETS, GAS_NET, REGIONS, SOURCES, STEO_PAGE, coal_heat_contents, load_inputs,
                             steo_outlook)
from build import write_atomic
from sources import month_index, month_name

BASE_TEMPERATURE = 18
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
SCENARIOS = ("forecast", "noaa", "normal", "cold10", "cold20")


def days(period):
    return monthrange(*map(int, period.split("-")))[1]


def winter_periods(year):
    return [f"{year}-12", f"{year + 1}-01", f"{year + 1}-02"]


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


def daily_normal(temperatures, last_year="2020"):
    return {month: np.concatenate([values for period, values in temperatures.items()
                                  if period[-2:] == month and "1991" <= period[:4] <= last_year])
            for month in (f"{m:02}" for m in range(1, 13))}


def comparable(series, target, training_through, count=3):
    return sorted(period for period in series if period <= training_through and period[-2:] == target[-2:])[-count:]


def seasonal(series, target, training_through):
    periods = comparable(series, target, training_through)
    return mean(series[period] / days(period) for period in periods) * days(target) if len(periods) >= 2 else None


def fit_weather(series, observed_hdd, nino, through, minimum=60):
    # Monthly fixed effects and a linear nuisance trend prevent secular growth loading on HDD.
    groups = defaultdict(list)
    start = cutoff(through, 120)
    for period in sorted(series.keys() & observed_hdd.keys() & nino.keys()):
        if start < period <= through:
            groups[period[-2:]].append([observed_hdd[period], np.clip(nino[period], -3, 3),
                                        (month_index(period) - month_index(start)) / 12,
                                        series[period] / days(period)])
    centered = [np.array(rows) - np.mean(rows, axis=0) for rows in groups.values() if len(rows) >= 3]
    if not centered or sum(map(len, centered)) < minimum:
        return {}
    sample = np.concatenate(centered)
    result = {}
    for model, columns in (("hdd", [0, 2]), ("hdd_enso", [0, 1, 2])):
        rates = np.linalg.lstsq(sample[:, columns], sample[:, 3], rcond=None)[0]
        if rates[0] > 0:
            result[model] = (float(rates[0]), float(rates[1]) if model == "hdd_enso" else 0)
    return result


def weather_cases(climate, target, signal=None, cold=None):
    """Daily-mean HDD and Nino 3.4 for each weather case of one month."""
    normal_days = climate[target[-2:]]
    cases = {"normal": (hdd(normal_days), 0)}
    for name, anomaly in (cold or {}).items():
        cases[name] = (hdd(normal_days, anomaly), 0)
    if signal:
        cases["forecast"] = (hdd(normal_days, signal["air_c"]), float(np.clip(signal.get("nino34_c", 0), -3, 3)))
    return cases


def weather_row(series, observed_hdd, nino, coefficients, target, through, cases):
    history = comparable(series.keys() & observed_hdd.keys() & nino.keys(), target, through)
    if len(history) < 2:
        return {}
    base = mean(series[period] / days(period) for period in history)
    history_hdd = mean(observed_hdd[period] for period in history)
    history_enso = mean(np.clip(nino[period], -3, 3) for period in history)
    result = {"seasonal": {"normal": base * days(target)}}
    for name, (hdd_rate, sst_rate) in coefficients.items():
        result[name] = {case: float(max(0, base + hdd_rate * (degree_days - history_hdd)
                                        + sst_rate * (sst - history_enso)) * days(target))
                        for case, (degree_days, sst) in cases.items()}
    return result


def winter_hdd_totals(temperatures, first="1991", last="2020"):
    totals = {}
    for year in range(int(first) - 1, int(last)):
        periods = winter_periods(year)
        if all(period in temperatures for period in periods):
            totals[str(year)] = sum(hdd(temperatures[period]) * days(period) for period in periods)
    return totals


def return_period_cold(temperatures, climate, year):
    """Uniform temperature shifts whose Dec-Feb HDD equals the 1-in-10 and 1-in-20 cold winter
    of the 1991-2020 record; the normal is the same 1991-2020 daily climate."""
    totals = winter_hdd_totals(temperatures)
    if len(totals) < 25:
        return {}, None
    periods = winter_periods(year)

    def winter(anomaly):
        return sum(hdd(climate[period[-2:]], anomaly) * days(period) for period in periods)

    result = {}
    for name, quantile in (("cold10", 0.9), ("cold20", 0.95)):
        goal = float(np.quantile(list(totals.values()), quantile))
        low, high = -20.0, 10.0
        for _ in range(60):
            middle = (low + high) / 2
            low, high = (middle, high) if winter(middle) > goal else (low, middle)
        result[name] = round((low + high) / 2, 3)
    summary = {"winters": len(totals), "from": min(totals), "through": max(totals),
               "normal_hdd": round(winter(0), 1),
               **{name: {"anomaly_c": anomaly, "winter_hdd": round(winter(anomaly), 1)}
                  for name, anomaly in result.items()}}
    return result, summary


def archive_issues(directory, as_of):
    # Every November issue from 2019 on must be present. A partial cache (global_outlook
    # timed out half way) once validated HDD on 2 winters instead of 7 and dropped the
    # forecast HDD, yet the file was written as if nothing had happened.
    last = int(as_of[:4]) if f"{as_of[:4]}-11-08" <= as_of else int(as_of[:4]) - 1
    missing = [f"{year}-11" for year in range(2019, last + 1)
               if not (directory / f"{year}-11.json").exists()]
    if missing:
        raise RuntimeError(f"NMME market summaries missing for {', '.join(missing)} in {directory}; "
                           "rerun global_outlook.py before the balance outlook")
    output = {region: {} for region in REGIONS}
    for source in sorted(directory.glob("*-11.json")):
        issue = source.stem
        if f"{issue}-08" > as_of:
            continue
        countries = json.loads(source.read_text())
        for region in REGIONS:
            if region != "EU27":
                output[region][issue] = countries.get(region, {})
                continue
            output[region][issue] = {}
            for period in winter_periods(int(issue[:4])):
                rows = [countries.get(code, {}).get(period) for code in EU_SIGNAL_MARKETS]
                if all(rows):
                    output[region][issue][period] = {
                        **rows[0], "air_c": mean(row["air_c"] for row in rows)}
    return output


def validation(series, observed_hdd, nino, temperatures, climate, archived, use_issue):
    winters = []
    for issue, signals in sorted(archived.items()):
        if issue >= use_issue:
            break
        periods = winter_periods(int(issue[:4]))
        if not all(period in series and period in signals for period in periods):
            continue
        through = cutoff(issue, 3)
        reference = daily_normal(temperatures, str(int(issue[:4]) - 1)) if issue[:4] <= "2020" else climate
        rates = fit_weather(series, observed_hdd, nino, through)
        predictions = [weather_row(series, observed_hdd, nino, rates, period, through,
                                   weather_cases(reference, period, signals[period]))
                       for period in periods]
        if not all(predictions):
            continue
        possible = set.intersection(*(set(result) for result in predictions))
        actual = sum(series[period] for period in periods)
        results = {model: sum(row[model]["normal" if model == "seasonal" else "forecast"] for row in predictions)
                   for model in possible}
        winters.append((issue[:4], actual, results))
    return winters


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


def observed_validation(series, observed_hdd, nino, issue, count=OBSERVED_WINTERS):
    """Replay the last completed winters with the temperatures that actually occurred.

    Each winter is fitted only on months published by its November (three-month lag), so
    this measures whether a market's demand follows heating degree days at all, separately
    from whether NOAA's forecast of the temperature was right."""
    winters = []
    for year in range(int(issue[:4]) - count, int(issue[:4])):
        periods = winter_periods(year)
        if not all(period in series and period in observed_hdd and period in nino for period in periods):
            continue
        through = cutoff(f"{year}-11", 3)
        rates = fit_weather(series, observed_hdd, nino, through, minimum=OBSERVED_MIN_TRAINING)
        predictions = [weather_row(series, observed_hdd, nino, rates, period, through,
                                   {"observed": (observed_hdd[period], float(np.clip(nino[period], -3, 3)))})
                       for period in periods]
        if not all(predictions):
            continue
        possible = set.intersection(*(set(result) for result in predictions))
        results = {model: sum(row[model]["normal" if model == "seasonal" else "observed"] for row in predictions)
                   for model in possible}
        winters.append((str(year), sum(series[period] for period in periods), results))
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


def gas_forecast(gas, weather, nino, archived, issue, periods, as_of):
    demand = gas.get("demand") or gas["calculated_demand"]
    normal = daily_normal(weather)
    observed = {period: hdd(values) for period, values in weather.items()}
    chosen, weather_score, enso_score = market_method(observed_validation(demand, observed, nino, issue))
    noaa_score = score(validation(demand, observed, nino, weather, normal, archived, issue), chosen, "seasonal") \
        if chosen != "seasonal" else None
    forecast_verified = improves(noaa_score, FORECAST_MIN_WINTERS)
    through = cutoff(min(issue, as_of), 3)
    coefficients = fit_weather(demand, observed, nino, through)
    if chosen not in coefficients:
        chosen, forecast_verified = "seasonal", False
    structure = chosen if chosen != "seasonal" else "hdd"
    cold, cold_summary = return_period_cold(weather, normal, int(issue[:4]))
    signals = archived.get(issue, {})
    rows = []
    for period in periods:
        signal = signals.get(period)
        forecast = weather_row(demand, observed, nino, coefficients, period, through,
                               weather_cases(normal, period, signal, cold))
        baseline = seasonal(demand, period, through)
        adopted = forecast.get(chosen, {})
        structural = forecast.get(structure, {})
        actual = demand.get(period)
        reference = adopted.get("normal", baseline)
        shifted = {case: max(0, reference + structural[case] - structural["normal"])
                   for case in ("forecast", *cold) if reference is not None and case in structural}
        outlook = shifted.get("forecast") if forecast_verified else reference
        rows.append({
            "period": period, "actual_pj": actual, "normal_pj": reference, "seasonal_pj": baseline,
            "forecast_pj": actual if actual is not None else outlook,
            "noaa_pj": shifted.get("forecast"), "cold10_pj": shifted.get("cold10"), "cold20_pj": shifted.get("cold20"),
            "normal_hdd": hdd(normal[period[-2:]]) * days(period),
            "projected_hdd": hdd(normal[period[-2:]], signal["air_c"]) * days(period) if signal else None,
            "air_c": signal["air_c"] if signal else None,
            "nino34_c": signal.get("nino34_c") if signal else None,
            "weather_issue": signal["released_at"] if signal else None,
            "lng_import_pj": gas.get("lng_import", {}).get(period, seasonal(gas.get("lng_import", {}), period, through)),
            "lng_export_pj": gas.get("lng_export", {}).get(period, seasonal(gas.get("lng_export", {}), period, through)),
        })
    split = {flow: gas.get(flow, {}) for flow in ("power_heat", "industry", "other")}
    return {
        "method": chosen, "weather_verified": forecast_verified and all(signals.get(p) for p in periods),
        "demand_scope": "observed" if gas.get("demand") else "calculated",
        "cold_warm_verified": chosen != "seasonal",
        "verified": {"observed": {"weather": weather_score, "enso": enso_score}, "noaa": noaa_score},
        "cold_return": cold_summary,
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


def power_forecast(power, periods, issue, as_of):
    training_through = cutoff(min(issue, as_of), 2)
    coal, total = power["coal"], power["total"]
    months = []
    for period in periods:
        aligned = comparable(coal.keys() & total.keys(), period, training_through)
        generation = seasonal(total, period, training_through)
        share = sum(coal[key] for key in aligned) / sum(total[key] for key in aligned) if aligned else None
        if generation is None or share is None:
            raise ValueError(f"Insufficient forecast data for {period}")
        if period in coal and period in total and total[period] > 0:
            generation = total[period]
            share = coal[period] / generation
        months.append({"period": period, "electricity_pj": generation, "coal_share": share,
                       "coal_input_pj": generation * share / COAL_POWER_EFFICIENCY, "observed_output": period in coal})
    previous = [month_name(month_index(period) - 12) for period in periods]
    last_same = sum(coal[key] for key in previous) / COAL_POWER_EFFICIENCY if all(key in coal for key in previous) else None
    return {"months": months, "efficiency": COAL_POWER_EFFICIENCY, "actual_through": max(coal),
            "last_winter_input_pj": last_same}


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
            for case in ("normal", "noaa", "cold10", "cold20"):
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


def build_balance(inputs, archive, korea, as_of, coal_heat=None, burn=None, steo=None):
    annual, gas, power, temperatures, household, nino = inputs
    year = int(as_of[:4]) - (int(as_of[5:7]) <= 2)
    issue = f"{year}-11"
    periods = winter_periods(year)
    this_month = as_of[:7]
    regions = {}
    for code, (label, _, _, _) in REGIONS.items():
        gas_region = {flow: published(series, this_month) for flow, series in gas[code].items()}
        power_region = {flow: published(series, this_month) for flow, series in power[code].items()}
        national = {}
        for fuel, data in annual.items():
            flows = {flow: published(series, as_of[:4]) for flow, series in data[code].items() if series}
            national[fuel] = annual_outlook(flows, str(year + 1))
        heat = None
        if code == "EU27":
            heat = {"annual_final": {category: latest(values) for category, values in household.items()},
                    "kind": "eurostat"}
        elif code == "KOR" and korea and korea.get("periods") == periods and korea["as_of"] <= as_of:
            sector = {item["id"]: item for item in korea["series"]}
            heat = {"kind": "korea", "home_gas_pj": sum(row["values"]["forecast"] for row in sector["gas_heat"]["scenarios"]) * GAS_NET,
                    "nonmetal_coal_kt": sum(row["values"]["forecast"] for row in sector["coal"]["scenarios"]),
                    "actual_through": sector["gas_heat"]["actual_through"]}
        power_outlook = power_forecast(power_region, periods, issue, this_month)
        heat_content = (coal_heat or {}).get(code)
        if heat_content:
            for row in power_outlook["months"]:
                row["coal_input_mt"] = row["coal_input_pj"] / heat_content["gj_per_t"]
            power_outlook["coal_heat"] = {**heat_content, "gj_per_t": round(heat_content["gj_per_t"], 2)}
        power_outlook["coal_demand"] = coal_demand(power_outlook, burn, code, periods, heat_content)
        gas_outlook = gas_forecast(gas_region, monthly_temperatures(temperatures[code]),
                                   nino, archive[code], issue, periods, this_month)
        if code == "USA":
            apply_official(gas_outlook, power_outlook, steo, periods, heat_content, as_of)
        gas_outlook["lng_importer"] = lng_need(gas_outlook)
        regions[code] = {"label": label, "annual": national, "gas": gas_outlook, "power": power_outlook, "heat": heat}
    return {
        "schema_version": "energy_balance_outlook_v1", "as_of": as_of, "periods": periods,
        "scenarios": list(SCENARIOS),
        "forecast_issue": f"{issue}-08",
        "conversion": {"gas_ncv_ratio": GAS_NET, "coal_power_efficiency": COAL_POWER_EFFICIENCY,
                       "lng_ncv_gj_t": LNG_NCV_GJ_T, "gas_pj_per_bcf": round(GAS_PJ_PER_BCF, 5),
                       "gas_btu_per_cf": GAS_BTU_PER_CF},
        "regions": regions, "sources": SOURCES,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--cache", type=Path, required=True, help="Source snapshot cache, use a fresh directory to update")
    parser.add_argument("--weather-cache", type=Path, required=True, help="November NMME market summaries produced by global_outlook.py")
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
        raise ValueError("No released November NOAA NMME market summaries")
    inputs = load_inputs(args.cache, args.as_of, args.workers)
    write_atomic(args.output, build_balance(inputs, archive, korea, as_of, coal_heat_contents(args.cache), burn,
                                            steo_outlook(args.cache)))


if __name__ == "__main__":
    main()
