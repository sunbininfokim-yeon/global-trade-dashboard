"""Build the shared LNG and thermal coal outlook snapshot."""

import argparse
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import numpy as np

from sources import kogas_history, month_index, month_name, nmme_issue, nmme_url, power_history

SERIES = {
    "power_lng": ("발전용 LNG 소비", "한전 및 자회사", "consumption"),
    "power_coal": ("발전용 유연탄 소비", "한전 및 자회사", "consumption"),
    "city_lng": ("도시가스용 LNG 공급", "한국가스공사 9개 지역본부", "deliveries"),
}
METHODS = ("last_year", "seasonal_mean", "air", "air_sst")
MIN_EVAL = 18
MIN_TRAIN = 24
MIN_GAIN = 0.05


def released_month(series, target):
    # Conservative month-of-availability proxy for historical revised values.
    t = month_index(target)
    return ((t // 3) * 3 + 4) if series == "city_lng" else t + 3


def baselines(actual, target):
    past = [actual[month_name(month_index(target) - 12 * i)] for i in (1, 2, 3)
            if month_name(month_index(target) - 12 * i) in actual]
    if not past:
        return {}
    previous_year = actual.get(month_name(month_index(target) - 12), past[0])
    return {"last_year": previous_year, "seasonal_mean": mean(past)}


def vector(target, weather, use_ocean):
    month = int(target[-2:])
    air = weather["air_c"]
    # Monthly anomalies interact with the season. Daily degree days require submonthly data.
    values = [air * int(month in (11, 12, 1, 2, 3)), air * int(month in (6, 7, 8, 9)),
              air * int(month in (4, 5, 10))]
    if use_ocean:
        values.extend([weather["nino34_c"], weather["local_sst_c"]])
    return np.array(values)


def predict(actual, history, issue, target, weather, series, live=False):
    known = actual if live else {month: v for month, v in actual.items()
                                if released_month(series, month) <= month_index(issue)}
    base = baselines(known, target)
    predictions = {method: (point, None) for method, point in base.items()}
    if not base or not weather:
        return predictions
    for method in ("air", "air_sst"):
        ocean = method == "air_sst"
        if ocean and not {"nino34_c", "local_sst_c"} <= weather.keys():
            continue
        train = [row for row in history if row["target"] in known
                 and (not ocean or {"nino34_c", "local_sst_c"} <= row["weather"].keys())]
        if len(train) < MIN_TRAIN:
            continue
        x = np.stack([vector(row["target"], row["weather"], ocean) for row in train])
        y = np.array([known[row["target"]] - row["normal"] for row in train])
        # Fixed shrinkage, relative to training sample size. No fitted intercept on the anomalies.
        penalty = np.eye(x.shape[1]) * (0.25 * len(x))
        coef = np.linalg.solve(x.T @ x + penalty, x.T @ y)
        normal = base["seasonal_mean"]
        point = max(0, normal + float(vector(target, weather, ocean) @ coef))
        predictions[method] = (point, normal)
    return predictions


def replay(actual, weather, lead, series):
    rows = []
    for issue, targets in sorted(weather.items()):
        target = month_name(month_index(issue) + lead)
        signal = targets.get(target)
        if target not in actual or not signal:
            continue
        normal = baselines({t: v for t, v in actual.items() if released_month(series, t) <= month_index(issue)}, target)
        if not normal:
            continue
        predictions = predict(actual, rows, issue, target, signal, series)
        rows.append({"issue": issue, "target": target, "weather": signal, "normal": normal["seasonal_mean"],
                     "errors": {method: actual[target] - point for method, (point, _) in predictions.items()}})
    return rows


def errors(rows, method):
    return [row["errors"][method] for row in rows if method in row["errors"]]


def mae(values):
    return mean(abs(v) for v in values)


def preferred(rows, available):
    if not rows:
        return "seasonal_mean"
    baseline = min(("seasonal_mean", "last_year"), key=lambda method: mae(errors(rows, method)))
    winner = baseline
    for candidate in ("air", "air_sst"):
        if candidate not in available:
            continue
        paired = [row for row in rows if candidate in row["errors"] and winner in row["errors"]]
        if len(paired) < MIN_EVAL:
            continue
        # Require improvement in both time blocks on the same target months.
        midpoint = len(paired) // 2
        if all(mae(errors(block, candidate)) < (1 - MIN_GAIN) * mae(errors(block, winner))
               for block in (paired[:midpoint], paired[midpoint:])):
            winner = candidate
    return winner


def bounds(residuals):
    if len(residuals) < 12:
        return None
    low, high = np.quantile(residuals, [0.1, 0.9])
    return min(0, low), max(0, high)


def metrics(rows, method, series):
    scoring, hits = [], []
    for i, row in enumerate(rows):
        if method not in row["errors"]:
            continue
        err = row["errors"][method]
        prior = [old for old in rows[:i] if released_month(series, old["target"]) <= month_index(row["issue"])]
        interval = bounds(errors(prior, method))
        scoring.append(err)
        if interval is not None:
            hits.append(bool(interval[0] <= err <= interval[1]))
    if not scoring:
        return None
    paired = [row for row in rows if method in row["errors"]]
    return {"mae_t": round(mae(scoring)), "bias_t": round(-mean(scoring)), "n": len(scoring),
            "interval_n": len(hits), "coverage": round(mean(hits), 3) if hits else None,
            "last_year_mae_t": round(mae(errors(paired, "last_year"))),
            "same_month_mae_t": round(mae(errors(paired, "seasonal_mean")))}


def complete(series, actual, source, weather, as_of, issue, targets, usable_weather):
    actual = {month: value for month, value in actual.items() if month < as_of.isoformat()[:7]}
    latest = max(actual)
    title, scope, metric = SERIES[series]
    client_issue = as_of.isoformat()[:7]
    forecast = []
    for target in targets:
        signal = weather.get(issue, {}).get(target) if usable_weather else None
        lead = month_index(target) - month_index(issue)
        rows = replay(actual, weather, lead, series)
        evaluation = [row for row in rows if row["target"] <= latest]
        predictions = predict(actual, evaluation, issue, target, signal, series, live=True)
        method = preferred(evaluation, predictions.keys())
        if method not in predictions:
            continue
        point, normal = predictions[method]
        residuals = errors(evaluation, method)
        calibrated = bounds(residuals)
        interval = [max(0, round(point + value)) for value in calibrated] if calibrated is not None else None
        p50 = round(point)
        normal_t = round(normal) if normal is not None else None
        forecast.append({"period": target, "method": method, "p10_t": interval[0] if interval else None,
                         "p50_t": p50, "p90_t": interval[1] if interval else None,
                         "normal_t": normal_t, "weather_delta_t": p50 - normal_t if normal_t is not None else None,
                         "validation": metrics(evaluation, method, series)})
    # A seasonal baseline covers the publication gap. It is visibly identified as an estimate.
    estimates = []
    for index in range(month_index(latest) + 1, month_index(client_issue) + 1):
        period = month_name(index)
        base = baselines(actual, period)
        if base:
            estimates.append({"period": period, "tonnes": round(base["seasonal_mean"])})
    return {"id": series, "label": title, "scope": scope, "metric": metric, "unit": "tonne",
            "actual_through": latest, "actuals_source": source,
            "actuals": [{"period": key, "tonnes": actual[key]} for key in sorted(actual)[-12:]],
            "estimates": estimates, "forecast": forecast}


def snapshot(power, kogas, weather, as_of):
    coal, gas, power_source = power
    city, city_source = kogas
    now = month_index(as_of.isoformat()[:7])
    targets = [month_name(now + n) for n in (1, 2, 3)]
    good = {issue: rows for issue, rows in weather.items() if rows}
    candidates = [issue for issue, rows in good.items() if set(targets) <= rows.keys()
                  and 0 <= (as_of - date.fromisoformat(rows[targets[0]]["released_at"])).days <= 45]
    issue = max(candidates, default=month_name(now))
    climate = []
    for target in targets:
        if issue not in candidates:
            break
        signal = good[issue][target]
        climate.append({"period": target, **signal})
    return {"schema_version": "energy_demand_outlook_v1", "as_of": str(as_of),
            "valid_until": str(as_of + timedelta(days=35)),
            "countries": [{"id": "KR", "label": "한국", "periods": targets, "climate": climate,
                           "climate_issue": issue if climate else None,
                           "climate_source": nmme_url(issue, "tmp2m") if climate else None,
                           "series": [complete("power_lng", gas, power_source, good, as_of, issue, targets, bool(climate)),
                                      complete("power_coal", coal, power_source, good, as_of, issue, targets, bool(climate)),
                                      complete("city_lng", city, city_source, good, as_of, issue, targets, bool(climate))]}]}


def write_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    output = tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False)
    try:
        with output:
            os.fchmod(output.fileno(), 0o644)
            json.dump(data, output, ensure_ascii=False, indent=2, allow_nan=False)
            output.write("\n")
        os.replace(output.name, path)
    finally:
        Path(output.name).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--cache", type=Path, required=True, help="Temporary, untracked NOAA issue summaries")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "public/data/energy_demand_outlook_v1.json")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    power = power_history(args.as_of, args.workers)
    kogas = kogas_history()
    if kogas[1]["released_at"] > str(args.as_of):
        raise ValueError("KOGAS dataset was published after the requested build date")

    def read_issue(index):
        issue = month_name(index)
        path = args.cache / f"{issue}.json"
        if path.exists() and index < month_index(args.as_of.isoformat()[:7]) - 1:
            records = json.loads(path.read_text(encoding="utf-8"))
            if records and all(row["released_at"] <= str(args.as_of) for row in records.values()):
                return issue, records
        records = nmme_issue(issue, args.as_of)
        if records:
            write_atomic(path, records)
        return issue, records

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        weather = dict(pool.map(read_issue, range(month_index("2019-01"), month_index(str(args.as_of)[:7]) + 1)))
    payload = snapshot(power, kogas, weather, args.as_of)
    write_atomic(args.output, payload)
    print(f"Wrote {args.output} with {sum(bool(rows) for rows in weather.values())} NOAA issues")


if __name__ == "__main__":
    main()
