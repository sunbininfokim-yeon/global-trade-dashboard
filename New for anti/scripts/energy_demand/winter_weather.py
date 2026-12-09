"""Backtest January thermal generation against archived, actually issued temperatures."""

from datetime import date
from statistics import mean

from requests import HTTPError

from balance_sources import TWH_TO_PJ, refresh_file
from sources import month_index, month_name, nmme_url, read_nmme

FIRST_ARCHIVED_ISSUE = "2018-11"


def read_issue(cache, issue, sites, target):
    try:
        path = refresh_file(cache, issue + ".nc", nmme_url(issue, "tmp2m"))
    except HTTPError as error:
        if error.response.status_code == 404:
            return {}
        raise
    raw = path.read_bytes()
    return {code: air for code, locations in sites.items()
            if (air := read_nmme(raw, issue, "tmp2m", air_points=locations).get(target, {}).get("air_c")) is not None}


def temperature_archive(cache, as_of, sites, target):
    initial = month_index(str(as_of)[:7])
    for recent in (initial, initial - 1):
        issue = month_name(recent)
        published = date.fromisoformat(issue + "-08")
        if published > as_of:
            continue
        current = read_issue(cache, issue, sites, target)
        if not current:
            continue
        forecasts = {code: {target: current[code]} if code in current else {} for code in sites}
        lead = month_index(target) - recent
        for index in range(month_index(FIRST_ARCHIVED_ISSUE) + lead, month_index(target)):
            period = month_name(index)
            if period[-2:] not in {"12", "01", "02"}:
                continue
            for code, value in read_issue(cache, month_name(index - lead), sites, period).items():
                forecasts[code][period] = value
        return str(published), forecasts
    return None, {}


def slope(samples):
    return sum(air * generation for air, generation in samples) / (1 + sum(air ** 2 for air, _ in samples))


def temperature_validation(actual, temperatures, target):
    winters = {}
    for period in sorted(temperatures):
        if period >= target:
            continue
        prior = str(int(period[:4]) - 1) + period[4:]
        if prior not in temperatures or period not in actual or prior not in actual:
            continue
        winter = int(period[:4]) + (period.endswith("-12"))
        winters.setdefault(winter, []).append((period, temperatures[period] - temperatures[prior], actual[prior]))
    outcomes = []
    training = []
    for index, (_, entries) in enumerate(sorted(winters.items())):
        if index >= 3 and len(training) >= 4:
            beta = slope(training)
            for month, difference, reference in entries:
                predicted = max(0, reference + beta * difference)
                outcomes.append((month, abs(actual[month] - reference), abs(actual[month] - predicted)))
        training.extend((difference, actual[month] - reference) for month, difference, reference in entries)
    same_month = [row for row in outcomes if row[0][-2:] == target[-2:]]
    baseline = mean(row[1] for row in same_month) if same_month else None
    weather = mean(row[2] for row in same_month) if same_month else None
    winter_improves = bool(outcomes) and sum(row[2] for row in outcomes) <= 0.95 * sum(row[1] for row in outcomes)
    accepted = len(same_month) >= 5 and baseline > 0 and weather <= 0.95 * baseline and winter_improves
    prior = str(int(target[:4]) - 1) + target[4:]
    forecast = None
    if accepted and target in temperatures and prior in temperatures and prior in actual:
        forecast = max(0, actual[prior] + slope(training) * (temperatures[target] - temperatures[prior]))
    return {"test_years": len(same_month), "test_winter_months": len(outcomes),
            "baseline_mae_twh": baseline, "weather_mae_twh": weather, "generation_twh": forecast}


def monthly_weather(power, forecasts, target, released):
    return {
        "period": target, "released": released, "air_c": forecasts.get(target),
        "fuels": {fuel: temperature_validation({period: value / TWH_TO_PJ for period, value in power[fuel].items()},
                                              forecasts, target) for fuel in ("coal", "gas")},
    }
