"""Backtest January thermal generation against archived, actually issued temperatures."""

from datetime import date
from statistics import mean

from requests import HTTPError

from balance_sources import TWH_TO_PJ, refresh_file
from sources import month_index, nmme_url, read_nmme


def temperature_archive(cache, as_of, sites, target):
    initial = month_index(str(as_of)[:7])
    for recent in (initial, initial - 1):
        start_year, start_month = divmod(recent, 12)
        published = date(start_year, start_month + 1, 8)
        if published > as_of:
            continue
        forecasts = {code: {} for code in sites}
        for year in range(start_year, max(2013, start_year - 13), -1):
            issue = f"{year}-{published.month:02d}"
            period = f"{int(target[:4]) - (start_year - year)}{target[4:]}"
            try:
                path = refresh_file(cache, issue + ".nc", nmme_url(issue, "tmp2m"))
            except HTTPError as error:
                if error.response.status_code != 404:
                    raise
                if year == start_year:
                    break
                continue
            raw = path.read_bytes()
            for code, points in sites.items():
                anomaly = read_nmme(raw, issue, "tmp2m", air_points=points).get(period, {}).get("air_c")
                if anomaly is not None:
                    forecasts[code][period] = anomaly
        if any(target in items for items in forecasts.values()):
            return str(published), forecasts
    return None, {}


def slope(samples):
    return sum(air * generation for air, generation in samples) / (1 + sum(air ** 2 for air, _ in samples))


def temperature_validation(actual, temperatures, target):
    outcomes = []
    training = []
    for period in sorted(temperatures):
        if period >= target:
            continue
        prior = str(int(period[:4]) - 1) + period[4:]
        if prior not in temperatures or period not in actual or prior not in actual:
            continue
        difference = temperatures[period] - temperatures[prior]
        if len(training) >= 4:
            reference = actual[prior]
            predicted = max(0, reference + slope(training) * difference)
            outcomes.append((abs(actual[period] - reference), abs(actual[period] - predicted)))
        training.append((difference, actual[period] - actual[prior]))
    baseline = mean(row[0] for row in outcomes) if outcomes else None
    weather = mean(row[1] for row in outcomes) if outcomes else None
    accepted = len(outcomes) >= 5 and baseline > 0 and weather <= 0.95 * baseline
    prior = str(int(target[:4]) - 1) + target[4:]
    forecast = None
    if accepted and target in temperatures and prior in temperatures and prior in actual:
        forecast = max(0, actual[prior] + slope(training) * (temperatures[target] - temperatures[prior]))
    return {"test_years": len(outcomes), "baseline_mae_twh": baseline, "weather_mae_twh": weather,
            "generation_twh": forecast}


def monthly_weather(power, forecasts, target, released):
    return {
        "period": target, "released": released, "air_c": forecasts.get(target),
        "fuels": {fuel: temperature_validation({period: value / TWH_TO_PJ for period, value in power[fuel].items()},
                                              forecasts, target) for fuel in ("coal", "gas")},
    }
