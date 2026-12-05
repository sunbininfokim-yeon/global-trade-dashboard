"""Build Korean winter heating and industrial process-heat scenarios."""

import argparse
import calendar
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import numpy as np

from build import mae, write_atomic
from heat_sources import COOKING, NASA_INFO, SST, load_heat_inputs
from sources import month_index, month_name, nmme_issue, nmme_url

WINTER = (12, 1, 2)
MIN_SCORE = 8
SERIES = {
    "gas_heat": ("가정 난방용 도시가스", "PJ", "가정용 월별 실적에서 취사분을 뺀 추정치"),
    "coal": ("비금속광물 공정열용 연료탄", "천 톤", "시멘트 등 비금속광물 업종의 유연탄 사용량 · 아역청탄 포함"),
}


def month_days(stamp):
    return calendar.monthrange(*map(int, stamp.split("-")))[1]


def features(temperature, normal, nino):
    # Monthly mean temperature proxy for heating degree days per day.
    hdd = max(0, 18 - temperature) - max(0, 18 - normal)
    return [hdd, max(-3, min(3, nino))]


def model_features(inputs, stamp):
    return [*inputs, (month_index(stamp) - month_index("2020-01")) / 12]


def fit(history, target):
    calendar_month = int(target[-2:])
    same_month = [row for row in history if row["month"] == calendar_month][-4:]
    if len(same_month) < 2:
        return None
    daily = mean(row["daily"] for row in same_month)
    result = {"baseline": (daily, np.zeros(3))}
    previous_period = month_name(month_index(target) - 12)
    previous = next((row for row in same_month if row["period"] == previous_period), None)
    if previous:
        result["last_year"] = (previous["daily"], np.zeros(3))
    if len(history) < 24:
        return result
    design, demand = [], []
    # Remove recurring monthly differences before estimating weather effects.
    for month in range(1, 13):
        subset = [row for row in history if row["month"] == month]
        if len(subset) < 2:
            continue
        x = np.array([model_features(row["x"], row["period"]) for row in subset])
        y = np.array([row["daily"] for row in subset])
        design.extend(x - x.mean(axis=0))
        demand.extend(y - y.mean())
    if not design:
        return result
    x, y = np.array(design), np.array(demand)
    typical = np.mean([model_features(row["x"], row["period"]) for row in same_month], axis=0)
    combinations = {
        "weather": [0], "weather_enso": [0, 1], "trend": [2],
        "weather_trend": [0, 2], "weather_enso_trend": [0, 1, 2],
    }
    for mode, columns in combinations.items():
        inputs = x[:, columns]
        coeff = np.linalg.solve(inputs.T @ inputs + np.eye(len(columns)), inputs.T @ y)
        if columns[0] == 0 and coeff[0] <= 0:
            continue
        beta = np.zeros(3)
        beta[columns] = coeff
        result[mode] = (daily - typical @ beta, beta)
    return result


def point(model, inputs, target):
    level, coefficients = model
    return max(0.0, float(level + coefficients @ model_features(inputs, target)) * month_days(target))


def historical_rows(consumption, temperature, normal, nino):
    result = []
    for period, value in sorted(consumption.items()):
        if period not in temperature or period not in nino:
            continue
        month = int(period[-2:])
        temp = temperature[period]
        result.append({"period": period, "month": month, "value": value, "daily": value / month_days(period),
                       "air_c": temp - normal[month], "nino34": nino[period],
                       "x": features(temp, normal[month], nino[period])})
    return result


def historical_tests(rows, normal, weather):
    results = []
    for row in rows:
        month = row["month"]
        if month not in WINTER:
            continue
        target = row["period"]
        year = int(target[:4]) - (month < 12)
        issue = f"{year}-11"
        cutoff = month_name(month_index(issue) - 3)
        first = month_name(month_index(issue) - 75)
        training = [old for old in rows if first <= old["period"] <= cutoff]
        models = fit(training, target)
        if not models:
            continue
        actual_errors = {method: row["value"] - point(model, row["x"], target) for method, model in models.items()}
        signal = weather.get(issue, {}).get(target)
        archive_errors = {}
        if signal and "nino34_c" in signal:
            projected = features(normal[month] + signal["air_c"], normal[month], signal["nino34_c"])
            archive_errors = {method: row["value"] - point(model, projected, target) for method, model in models.items()}
        results.append((actual_errors, archive_errors, target))
    return results


def scoring(replay, mode, reference, vintage):
    pairs = [(row[vintage][mode], row[vintage][reference], row[2]) for row in replay
             if mode in row[vintage] and reference in row[vintage]]
    if not pairs:
        return None
    chosen, baseline, periods = zip(*pairs)
    midpoint = len(pairs) // 2
    blocks = [{"from": periods[sl][0], "through": periods[sl][-1],
               "mae": round(mae(chosen[sl]), 2), "reference_mae": round(mae(baseline[sl]), 2)}
              for sl in (slice(0, midpoint), slice(midpoint, None)) if periods[sl]]
    return {"months": len(pairs), "from": periods[0], "through": periods[-1],
            "mae": round(mae(chosen), 2), "reference_mae": round(mae(baseline), 2), "blocks": blocks}


def pick_model(replay, models):
    comparison = scoring(replay, "last_year", "baseline", 0)
    reference = "last_year" if "last_year" in models and comparison and comparison["mae"] < comparison["reference_mae"] else "baseline"
    method = reference
    for candidate in ("weather", "weather_enso"):
        score = scoring(replay, candidate, method, 0)
        if candidate in models and score and score["months"] >= MIN_SCORE and score["mae"] < score["reference_mae"] * 0.95:
            method = candidate
    return method, reference


def winter_periods(as_of):
    year = as_of.year - int(as_of.month <= 2)
    return [f"{year}-12", f"{year + 1}-01", f"{year + 1}-02"]


def seasonal_signal(weather, periods, as_of):
    latest = {}
    for issue, targets in sorted(weather.items()):
        for target in periods:
            signal = targets.get(target)
            if signal and issue <= target and 0 <= (as_of - date.fromisoformat(signal["released_at"])).days <= 45:
                latest[target] = {**signal, "issue": issue, "url": nmme_url(issue, "tmp2m")}
    return latest


def build_heat(as_of, actual, receipts, observed, weather):
    temperatures, normal, nino = observed
    normal = {int(month): value for month, value in normal.items()}
    periods = winter_periods(as_of)
    signals = seasonal_signal(weather, periods, as_of)
    sectors = []
    for key, (label, unit, scope) in SERIES.items():
        values = {target: value for target, value in actual[key].items() if target < str(as_of)[:7]}
        rows = historical_rows(values, temperatures, normal, nino)
        replay = historical_tests(rows, normal, weather)
        selected = []
        for stamp in periods:
            month = int(stamp[-2:])
            training = [row for row in rows if month_index(stamp) - 72 <= month_index(row["period"]) < month_index(stamp)]
            models = fit(training, stamp)
            if not models:
                raise ValueError(f"Insufficient history for {key} {stamp}")
            method, reference = pick_model(replay, models)
            model = models[method]
            signal = signals.get(stamp)
            inputs = {"cold": features(normal[month] - 2, normal[month], 0), "normal": [0, 0],
                      "warm": features(normal[month] + 2, normal[month], 0)}
            inputs["forecast"] = features(normal[month] + signal["air_c"], normal[month], signal.get("nino34_c", 0)) if signal else None
            trend_method = f"{method}_trend" if method.startswith("weather") else "trend"
            trend = models.get(trend_method)
            trend_input = inputs["forecast"] if method.startswith("weather") else inputs["normal"]
            selected.append({"period": stamp, "method": method, "reference": reference,
                             "fit": {"from": training[0]["period"], "through": training[-1]["period"], "months": len(training)},
                             "values": {name: round(point(model, x, stamp), 2) if x is not None else None
                                        for name, x in inputs.items()},
                             "trend_sensitivity": round(point(trend, trend_input, stamp), 2)
                             if trend is not None and trend_input is not None else None,
                             "trend_validation": scoring(replay, trend_method, method, 1),
                             "with_observed_weather": scoring(replay, method, reference, 0),
                             "with_archived_forecast": scoring(replay, method, reference, 1),
                             "nino_comparison": scoring(replay, "weather_enso", "weather", 0)})
        data_key = "residential" if key == "gas_heat" else key
        historical = [{name: round(row[name], 2) if name != "period" else row[name]
                       for name in ("period", "air_c", "nino34", "value")}
                      for row in rows if row["month"] in WINTER]
        sectors.append({"id": key, "label": label, "unit": unit, "scope": scope, "scenarios": selected,
                        "history": historical, "source": receipts[data_key], "actual_through": max(values),
                        "dataset": {"from": rows[0]["period"], "through": rows[-1]["period"], "months": len(rows)}})
    return {"schema_version": "energy_heat_outlook_v1", "country": "KR", "as_of": str(as_of),
            "valid_until": str(as_of + timedelta(days=35)), "periods": periods, "signals": signals, "series": sectors,
            "observed_weather": NASA_INFO, "enso_source": SST, "cooking_source": COOKING}


def weather_inputs(cache, as_of):
    index = month_index(str(as_of)[:7])
    rows = {}
    for month in range(month_index("2019-11"), index + 1):
        issue = month_name(month)
        if issue[-2:] != "11" and month < index - 1:
            continue
        path = cache / f"{issue}.json"
        if path.exists():
            signal = json.loads(path.read_text())
        else:
            signal = nmme_issue(issue, as_of)
            if signal:
                write_atomic(path, signal)
        rows[issue] = {stamp: v for stamp, v in signal.items() if v["released_at"] <= str(as_of)}
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "public/data/energy_heat_outlook_v1.json")
    args = parser.parse_args()
    if args.as_of.month not in (11, 12, 1, 2):
        raise ValueError("Build the winter scenarios from November to February")
    actual, receipts, observed = load_heat_inputs(args.as_of, args.workers)
    payload = build_heat(args.as_of, actual, receipts, observed, weather_inputs(args.cache, args.as_of))
    write_atomic(args.output, payload)
    print(f"Wrote {args.output}")


if __name__ == "__main__":
    main()
