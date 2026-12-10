"""Forecast each market and reconcile like-for-like totals."""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from build import bounds, errors, mae, predict, preferred, replay, write_atomic
from market_sources import MARKETS, METRICS, WEATHER_POINTS, market_actuals, market_weather
from sources import month_index, month_name, nmme_issue


def interval(point, residuals):
    band = bounds(residuals)
    return {"p10": round(max(0, point + band[0]), 3) if band is not None else None,
            "p50": round(point, 3),
            "p90": round(point + band[1], 3) if band is not None else None,
            "mae": round(mae(residuals), 3) if residuals else None, "sample": len(residuals)}


def forecast_market(actual, weather, periods, as_of, metric):
    latest = max(actual, default="")
    if not latest or month_index(as_of[:7]) - month_index(latest) > 4:
        return []
    fresh = [issued for issued, observations in weather.items()
             if all(target in observations for target in periods)
             and all(0 <= (date.fromisoformat(as_of) - date.fromisoformat(observations[target]["released_at"])).days <= 45
                     for target in periods)]
    issued = max(fresh, default=as_of[:7])
    result = []
    for target in periods:
        signal = weather[issued][target] if fresh else None
        lead = month_index(target) - month_index(issued)
        sample = replay(actual, weather, lead, metric)
        predictions = predict(actual, sample, issued, target, signal, metric, live=True)
        if not predictions:
            return []
        method = preferred(sample, predictions)
        if method not in predictions:
            return []
        point, normal = predictions[method]
        result.append({
            "period": target, "method": method, "actual_through": latest,
            **interval(point, errors(sample, method)),
            "weather_delta": round(point - normal, 3) if normal is not None else None,
            "temperature_anomaly_c": signal["air_c"] if signal else None,
            "nino34_c": signal.get("nino34_c") if signal else None,
            "climate_issued_at": signal["released_at"] if signal else None,
            "residuals": {row["target"]: row["errors"][method] for row in sample if method in row["errors"]},
        })
    return result


def total_period(rows, period):
    # Do not sum each market's uncertainty bounds. Match the error dates so shared shocks count.
    paired = set.intersection(*(set(row["residuals"]) for row in rows))
    residuals = [sum(row["residuals"][key] for row in rows) for key in sorted(paired)]
    point = round(sum(row["p50"] for row in rows), 3)
    weather_rows = [row for row in rows if row["weather_delta"] is not None]
    return {"period": period, **interval(point, residuals), "weather_markets": len(weather_rows),
            "weather_delta": round(sum(row["weather_delta"] for row in weather_rows), 3) if weather_rows else None}


def comparison_history(actual, members):
    common = sorted(set.intersection(*(set(actual[key]) for key in members)))
    world = actual.get("World", {})
    history = [{"period": period, "value": round(sum(actual[key][period] for key in members), 3)}
               for period in common[-12:]]
    if not history:
        return history, None
    last = month_index(history[-1]["period"])
    full_year = [month_name(last - lag) for lag in range(11, -1, -1)]
    if all(period in world for period in full_year) and [p["period"] for p in history] == full_year:
        denominator = sum(world[period] for period in full_year)
        covered = sum(point["value"] for point in history)
        if 0 <= covered <= denominator and denominator > 0:
            return history, {"percent": round(covered / denominator * 100, 1),
                             "from": full_year[0], "through": full_year[-1]}
    return history, None


def build_global(actual, weather, as_of):
    base_index = month_index(as_of[:7])
    periods = [month_name(base_index + step) for step in (1, 2, 3)]
    metrics = {}
    for metric, (label, unit, source) in METRICS.items():
        observations = {key: {period: value for period, value in values.items() if period < as_of[:7]}
                        for key, values in actual[metric].items()}
        countries, excluded = [], []
        for code, (iso2, country, _) in MARKETS.items():
            actuals = observations.get(code, {})
            if not actuals:
                excluded.append({"id": iso2, "label": country, "reason": "공개 월간 자료 없음"})
                continue
            forecasts = forecast_market(actuals, weather[code], periods, as_of, metric)
            if not forecasts:
                excluded.append({"id": iso2, "label": country, "reason": "최신 자료 또는 학습 이력 부족",
                                 "actual_through": max(actuals)})
                continue
            countries.append({"code": code, "id": iso2, "label": country, "forecast": forecasts,
                              "actuals": [{"period": p, "value": actuals[p]} for p in sorted(actuals)[-12:]]})
        if not countries:
            raise ValueError(f"No publishable markets for {metric}")
        aggregate = [total_period([country["forecast"][i] for country in countries], period)
                     for i, period in enumerate(periods)]
        history, coverage = comparison_history(observations, [country["code"] for country in countries])
        for country in countries:
            for forecast in country["forecast"]:
                del forecast["residuals"]
        metrics[metric] = {"label": label, "unit": unit, "source": source, "countries": countries,
                           "excluded": excluded, "forecast": aggregate, "actuals": history, "coverage": coverage}
    return {"schema_version": "energy_demand_global_v1", "as_of": as_of, "periods": periods, "metrics": metrics}


def load_weather(cache, market_cache, as_of, workers):
    def issue_data(index):
        issue = month_name(index)
        local_file = cache / f"{issue}.json"
        market_file = market_cache / f"{issue}.json"
        stable = index < month_index(str(as_of)[:7]) - 1
        if stable and market_file.exists():
            saved = json.loads(market_file.read_text())
            # A summary written before a market joined WEATHER_POINTS is rebuilt once.
            if saved and set(WEATHER_POINTS) <= set(saved) and all(
                    signal["released_at"] <= str(as_of) for data in saved.values() for signal in data.values()):
                return issue, saved
        korean = json.loads(local_file.read_text()) if stable and local_file.exists() else nmme_issue(issue, as_of)
        korean = {period: row for period, row in korean.items() if row["released_at"] <= str(as_of)}
        market = market_weather(issue, as_of, korean)
        if market:
            write_atomic(market_file, market)
        return issue, market

    with ThreadPoolExecutor(max_workers=workers) as pool:
        issues = dict(pool.map(issue_data, range(month_index("2019-01"), month_index(str(as_of)[:7]) + 1)))
    return {country: {issue: data[country] for issue, data in issues.items() if data.get(country)}
            for country in MARKETS}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[2] / "public/data/energy_demand_global_v1.json")
    args = parser.parse_args()
    inputs = market_actuals()
    weather = load_weather(args.cache / "korea", args.cache / "markets", args.as_of, args.workers)
    payload = build_global(inputs, weather, str(args.as_of))
    write_atomic(args.output, payload)
    print({key: len(value["countries"]) for key, value in payload["metrics"].items()})


if __name__ == "__main__":
    main()
