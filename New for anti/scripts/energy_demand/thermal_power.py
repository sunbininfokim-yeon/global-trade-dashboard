"""Three-month coal and gas power outlook for markets with comparable generation data."""

import argparse
from calendar import monthrange
from datetime import date, datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import numpy as np

from balance_sources import EMBER_CSV, TWH_TO_PJ, ember_power, refresh_file
from build import write_atomic
from sources import month_index, month_name

MARKETS = {
    "KOR": "한국", "JPN": "일본", "CHN": "중국", "USA": "미국", "EU27": "유럽연합 27개국",
    "TWN": "대만", "IND": "인도", "IDN": "인도네시아", "VNM": "베트남", "THA": "태국",
    "MYS": "말레이시아", "PHL": "필리핀", "TUR": "튀르키예", "AUS": "호주",
    "BGD": "방글라데시", "PAK": "파키스탄", "MEX": "멕시코",
}
EU_MEMBERS = {"DEU": ("DE", "독일"), "POL": ("PL", "폴란드")}
FUELS = ("coal", "gas")
EFFICIENCY = {"coal": 0.36, "gas": 0.50}
MODELS = ("last_year", "seasonal", "recent_trend")
REPORTING_LAG = 2
MIN_TEST_MONTHS = 18
MAX_HISTORICAL_MONTHS = 36
OUTPUT = Path(__file__).resolve().parents[2] / "public/data/thermal_power_outlook_v1.json"
EMBER_PAGE = "https://ember-energy.org/data/monthly-electricity-data/"
EMBER_YEARLY = EMBER_CSV.replace("monthly", "yearly")
EMBER_YEARLY_PAGE = "https://ember-energy.org/data/yearly-electricity-data/"


def shift(period, months):
    return month_name(month_index(period) + months)


def days(period):
    return monthrange(*map(int, period.split("-")))[1]


def observations(power, current_month):
    common = power["total"].keys() & power["coal"].keys() & power["gas"].keys()
    result = {}
    for period in sorted(common):
        total, coal, gas = (power[key][period] / TWH_TO_PJ for key in ("total", "coal", "gas"))
        if period < current_month and total > 0 and coal + gas <= total + 0.002:
            result[period] = (total, coal, gas)
    return result


def shares(annual):
    total, coal, gas = annual
    if total <= 0:
        raise ValueError("Zero total generation")
    return coal / total, gas / total


def forecast(total, coal_share, gas_share):
    coal_share = min(1.0, max(0, coal_share))
    gas_share = min(1.0, max(0, gas_share))
    covered = max(1.0, coal_share + gas_share)
    return (total, total * coal_share / covered, total * gas_share / covered)


def candidates(history, target, through):
    years = [shift(target, -12 * lag) for lag in range(1, 5)]
    reference = [(stamp, history[stamp]) for stamp in years if stamp <= through and stamp in history]
    output = {}
    if len(reference) >= 2:
        recent = reference[:3]
        seasonal_total = mean(row[0] / days(stamp) for stamp, row in recent) * days(target)
        output["seasonal"] = forecast(seasonal_total, *shares(np.sum([row for _, row in recent], axis=0)))

    if not reference or reference[0][0] != years[0]:
        return output
    previous, row = reference[0]
    baseline = row[0] / days(previous) * days(target)
    coal_share, gas_share = shares(row)
    output["last_year"] = forecast(baseline, coal_share, gas_share)

    recent_window = [shift(through, -offset) for offset in range(12)]
    prior_window = [shift(period, -12) for period in recent_window]
    if all(period in history for period in recent_window + prior_window):
        new_total = np.sum([history[period] for period in recent_window], axis=0)
        old_total = np.sum([history[period] for period in prior_window], axis=0)
        growth = min(1.2, max(0.8, new_total[0] / old_total[0]))
        coal_drift, gas_drift = np.subtract(shares(new_total), shares(old_total))
        output["recent_trend"] = forecast(baseline * growth, coal_share + coal_drift, gas_share + gas_drift)
    return output


def performance(rows, model):
    result = {}
    for index, fuel in enumerate(FUELS, 1):
        residuals = [actual[index] - outputs[model][index] for actual, outputs in rows]
        demand = sum(actual[index] for actual, _ in rows)
        result[fuel] = {
            "mae_twh": float(mean(abs(value) for value in residuals)),
            "wape_pct": float(100 * sum(abs(value) for value in residuals) / demand) if demand > 0 else None,
            "residuals": residuals,
        }
    return result


def mean_wape(performance_row):
    values = [row["wape_pct"] for row in performance_row.values() if row["wape_pct"] is not None]
    return mean(values) if values else float("inf")


def select_model(history, target, issue, available):
    baseline = "seasonal" if "seasonal" in available else "last_year"
    if baseline not in available:
        return None, 0, None, None
    lead = month_index(target) - month_index(issue)
    trials = []
    for period in sorted(history)[-MAX_HISTORICAL_MONTHS:]:
        past_issue = shift(period, -lead)
        past_cutoff = shift(past_issue, -REPORTING_LAG)
        trials.append((history[period], candidates(history, period, past_cutoff)))
    best, best_skill, best_count, best_improvement = baseline, None, 0, 0.05
    paired_baseline = [(actual, outputs) for actual, outputs in trials if baseline in outputs]
    if len(paired_baseline) >= MIN_TEST_MONTHS:
        best_skill = performance(paired_baseline, baseline)
        best_count = len(paired_baseline)
    for model in (name for name in MODELS if name != baseline and name in available):
        paired = [(actual, outputs) for actual, outputs in trials if model in outputs and baseline in outputs]
        if len(paired) < MIN_TEST_MONTHS:
            continue
        base_score = mean_wape(performance(paired, baseline))
        skill = performance(paired, model)
        improvement = 1 - mean_wape(skill) / base_score if 0 < base_score < float("inf") else 0
        if improvement >= best_improvement:
            best, best_skill, best_count, best_improvement = model, skill, len(paired), improvement
    return best, best_count, best_skill, best_improvement if best != baseline else None


def fuel_point(generation, fuel, error):
    point = {"generation_twh": float(generation), "input_pj": float(generation * TWH_TO_PJ / EFFICIENCY[fuel])}
    if error:
        low, high = np.quantile(error["residuals"], [0.10, 0.90])
        point.update({
            "low_twh": float(max(0, min(generation, generation + low))),
            "high_twh": float(max(generation, generation + high)),
            "mae_twh": error["mae_twh"], "wape_pct": error["wape_pct"],
        })
    return point


def market_outlook(series, issue, periods):
    if not all(series.get(key) for key in ("total", *FUELS)):
        return None, "연료별 월 실적 부족"
    history = observations(series, issue)
    if len(history) < 36:
        return None, "공통 월 실적 36개월 미만"
    latest = max(history)
    if month_index(issue) - month_index(latest) > 5:
        return None, f"최근 공통 실적 {latest}"

    train = shift(issue, -REPORTING_LAG)
    rows = []
    for target in periods:
        options = candidates(history, target, train)
        method, count, skill, improvement = select_model(history, target, issue, options)
        if not method:
            return None, "전망에 필요한 동월 실적 부족"
        total, coal, gas = options[method]
        row = {"period": target, "generation_twh": float(total), "method": method,
               "backtest_months": count, "relative_improvement": improvement}
        for fuel, value in zip(FUELS, (coal, gas)):
            row[fuel] = fuel_point(value, fuel, skill[fuel] if skill else None)
        rows.append(row)

    return {
        "latest": {"period": latest, **dict(zip(("total", *FUELS), history[latest]))},
        "history_from": min(history), "history_months": len(history), "train_through": min(train, latest),
        "months": rows,
    }, None


def annual_candidates(history, through):
    periods = [period for period in sorted(history) if period <= through][-3:]
    if len(periods) < 3:
        return {}
    recent = [history[period] for period in periods]
    aggregate = np.sum(recent, axis=0)
    return {
        "last_year": recent[-1],
        "seasonal": forecast(mean(row[0] for row in recent), *shares(aggregate)),
    }


def annual_market_outlook(series, year):
    if not all(series.get(key) for key in ("total", *FUELS)):
        return None
    history = observations(series, year)
    if len(history) < 12:
        return None
    latest = max(history)
    target = str(int(year) + 1)
    horizon = int(target) - int(latest)
    backtests = []
    for period in sorted(history)[-10:]:
        candidate = annual_candidates(history, str(int(period) - horizon))
        if candidate:
            backtests.append((history[period], candidate))
    if len(backtests) < 5:
        return None
    scores = {method: performance(backtests, method) for method in ("last_year", "seasonal")}
    model = "last_year"
    if mean_wape(scores["seasonal"]) < 0.95 * mean_wape(scores[model]):
        model = "seasonal"
    total, coal, gas = annual_candidates(history, latest)[model]
    return {
        "year": target, "latest": {"period": latest, **dict(zip(("total", *FUELS), history[latest]))},
        "history_from": min(history), "method": model, "backtest_years": len(backtests),
        "coal": fuel_point(coal, "coal", scores[model]["coal"]),
        "gas": fuel_point(gas, "gas", scores[model]["gas"]),
        "generation_twh": float(total),
    }


def build_power_outlook(power, annual, as_of):
    issue = as_of[:7]
    periods = [shift(issue, offset) for offset in range(3)]
    markets, annual_markets, unavailable = {}, {}, {}
    for code, label in MARKETS.items():
        row, reason = market_outlook(power.get(code, {}), issue, periods)
        if row:
            markets[code] = {"label": label, **row}
        else:
            yearly = annual_market_outlook(annual.get(code, {}), issue[:4])
            if yearly:
                annual_markets[code] = {"label": label, "monthly_gap": reason, **yearly}
            else:
                unavailable[code] = {"label": label, "reason": reason}
    if "KOR" not in markets:
        raise ValueError("Korean reference market could not be built")
    eu_members = {}
    for code, (_, label) in EU_MEMBERS.items():
        series = power.get(code, {})
        row, _ = market_outlook(series, issue, periods)
        if row:
            eu_members[code] = {"label": label, **row}
    for code, row in {"EU27": markets.get("EU27"), **eu_members}.items():
        if row is None:
            continue
        history = observations(power[code], issue)
        for month in row["months"]:
            previous = history.get(shift(month["period"], -12))
            if previous is not None:
                for index, fuel in enumerate(FUELS, 1):
                    month[fuel]["previous_year_twh"] = float(previous[index])
    return {
        "schema_version": "thermal_power_outlook_v1", "as_of": as_of, "periods": periods,
        "source": {"label": "Ember 월별 발전량", "url": EMBER_PAGE},
        "annual_source": {"label": "Ember 연간 발전량", "url": EMBER_YEARLY_PAGE},
        "efficiency": EFFICIENCY, "markets": markets, "annual_markets": annual_markets, "unavailable": unavailable,
        "eu_members": eu_members,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    path = refresh_file(args.cache, "ember", EMBER_CSV)
    yearly = refresh_file(args.cache, "ember_yearly", EMBER_YEARLY)
    data = build_power_outlook(ember_power(path, MARKETS.keys() | EU_MEMBERS.keys()),
                               ember_power(yearly, MARKETS, "Year"), str(args.as_of))
    write_atomic(args.output, data)
    print("published:", ", ".join(data["markets"]))
    print("annual:", ", ".join(data["annual_markets"]))
    print("unavailable:", data["unavailable"])


if __name__ == "__main__":
    main()
