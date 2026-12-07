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
from mix_transition import transition_data
from supply_stress import JANUARY_2027, supply_limits
from sources import month_index, month_name

MARKETS = {
    "KOR": "한국", "JPN": "일본", "CHN": "중국", "USA": "미국", "EU27": "유럽연합 27개국",
    "TWN": "대만", "IND": "인도", "IDN": "인도네시아", "VNM": "베트남", "THA": "태국",
    "MYS": "말레이시아", "PHL": "필리핀", "TUR": "튀르키예", "AUS": "호주",
    "BGD": "방글라데시", "PAK": "파키스탄", "MEX": "멕시코",
}
EU_MEMBERS = {
    "DEU": ("DE", "독일"), "POL": ("PL", "폴란드"), "GRC": ("EL", "그리스"),
    "NLD": ("NL", "네덜란드"), "DNK": ("DK", "덴마크"), "LVA": ("LV", "라트비아"),
    "ROU": ("RO", "루마니아"), "LUX": ("LU", "룩셈부르크"), "LTU": ("LT", "리투아니아"),
    "MLT": ("MT", "몰타"), "BEL": ("BE", "벨기에"), "BGR": ("BG", "불가리아"),
    "SWE": ("SE", "스웨덴"), "ESP": ("ES", "스페인"), "SVK": ("SK", "슬로바키아"),
    "SVN": ("SI", "슬로베니아"), "IRL": ("IE", "아일랜드"), "EST": ("EE", "에스토니아"),
    "AUT": ("AT", "오스트리아"), "ITA": ("IT", "이탈리아"), "CZE": ("CZ", "체코"),
    "HRV": ("HR", "크로아티아"), "CYP": ("CY", "키프로스"), "PRT": ("PT", "포르투갈"),
    "FRA": ("FR", "프랑스"), "FIN": ("FI", "핀란드"), "HUN": ("HU", "헝가리"),
}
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
CHINA_NEA_HALF = "https://www.nea.gov.cn/20260730/6c60113d8ba5471eb0045cb7b314dee8/c.html"
CHINA_NEA_QUARTER = "https://www.nea.gov.cn/20261102/d8cfa4e095234d54b2858da7d8e29fe6/c.html"
CHINA_NEA_GAS = "https://www.nea.gov.cn/20260724/e7b76d5c25e54353b2ac5d00e3c66725/c.html"
CHINA_EMBER_METHOD = "https://files.ember-energy.org/public-downloads/ember_electricity_data_methodology.pdf#page=32"
CHINA_NDRC_WINTER = "https://finance.people.com.cn/n1/2026/1106/c1004-40829051.html"


def shift(period, months):
    return month_name(month_index(period) + months)


def days(period):
    return monthrange(*map(int, period.split("-")))[1]


def observations(power, current_month, fuels=FUELS):
    keys = ("total", *fuels)
    common = set.intersection(*(set(power[key]) for key in keys))
    result = {}
    for period in sorted(common):
        total, *generation = (power[key][period] / TWH_TO_PJ for key in keys)
        if period < current_month and total > 0 and sum(generation) <= total + 0.002:
            result[period] = (total, *generation)
    return result


def shares(annual):
    total, *generation = annual
    if total <= 0:
        raise ValueError("Zero total generation")
    return tuple(value / total for value in generation)


def forecast(total, *fuel_shares):
    fractions = [min(1.0, max(0, share)) for share in fuel_shares]
    covered = max(1.0, sum(fractions))
    return (total, *(total * value / covered for value in fractions))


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
    prior_shares = shares(row)
    output["last_year"] = forecast(baseline, *prior_shares)

    recent_window = [shift(through, -offset) for offset in range(12)]
    prior_window = [shift(period, -12) for period in recent_window]
    if all(period in history for period in recent_window + prior_window):
        new_total = np.sum([history[period] for period in recent_window], axis=0)
        old_total = np.sum([history[period] for period in prior_window], axis=0)
        growth = min(1.2, max(0.8, new_total[0] / old_total[0]))
        drift = np.subtract(shares(new_total), shares(old_total))
        output["recent_trend"] = forecast(baseline * growth, *np.add(prior_shares, drift))
    return output


def performance(rows, model, fuels=FUELS):
    result = {}
    for index, fuel in enumerate(fuels, 1):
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


def select_model(history, target, issue, available, fuels=FUELS):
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
        best_skill = performance(paired_baseline, baseline, fuels)
        best_count = len(paired_baseline)
    for model in (name for name in MODELS if name != baseline and name in available):
        paired = [(actual, outputs) for actual, outputs in trials if model in outputs and baseline in outputs]
        if len(paired) < MIN_TEST_MONTHS:
            continue
        base_score = mean_wape(performance(paired, baseline, fuels))
        skill = performance(paired, model, fuels)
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


def market_outlook(series, issue, periods, fuels=FUELS):
    if not all(series.get(key) for key in ("total", *fuels)):
        return None, "연료별 월 실적 부족"
    history = observations(series, issue, fuels)
    if len(history) < 36:
        return None, "공통 월 실적 36개월 미만"
    latest = max(history)
    if month_index(issue) - month_index(latest) > 5:
        return None, f"최근 공통 실적 {latest}"

    train = shift(issue, -REPORTING_LAG)
    rows = []
    for target in periods:
        options = candidates(history, target, train)
        method, count, skill, improvement = select_model(history, target, issue, options, fuels)
        if not method:
            return None, "전망에 필요한 동월 실적 부족"
        total, *generation = options[method]
        row = {"period": target, "generation_twh": float(total), "method": method,
               "backtest_months": count, "relative_improvement": improvement}
        for fuel, value in zip(fuels, generation):
            row[fuel] = fuel_point(value, fuel, skill[fuel] if skill else None)
        rows.append(row)

    return {
        "latest": {"period": latest, **dict(zip(("total", *fuels), history[latest]))},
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


def china_generation_checks(power, as_of):
    coal = power.get("coal", {})
    gas = power.get("gas", {})
    total = power.get("total", {})
    rows = []
    sources = []
    levels = {}
    first_half = [f"2026-{month:02d}" for month in range(1, 7)]
    if as_of >= "2026-07-30" and all(month in coal and total.get(month, 0) > 0 for month in first_half):
        coal_pj = sum(coal[month] for month in first_half)
        levels["coal"] = {"period": "2026-01~06", "through": "2026-06",
                          "official_twh": 2500, "ember_twh": coal_pj / TWH_TO_PJ}
        rows.extend([
            {"period": "2026-01~06", "metric": "석탄 발전량", "unit": "TWh",
             "official": 2500, "ember": round(coal_pj / TWH_TO_PJ, 2), "approximate": True},
            {"period": "2026-01~06", "metric": "석탄 발전 비중", "unit": "%",
             "official": 49.7, "ember": round(100 * coal_pj / sum(total[month] for month in first_half), 3)},
        ])
        sources.append({"label": "중국 국가에너지국 상반기 발표", "url": CHINA_NEA_HALF})
    gas_year = [f"2025-{month:02d}" for month in range(1, 13)]
    if as_of >= "2026-07-24" and all(month in gas for month in gas_year):
        gas_twh = sum(gas[month] for month in gas_year) / TWH_TO_PJ
        levels["gas"] = {"period": "2025", "through": "2025-12",
                         "official_twh": 360, "ember_twh": gas_twh}
        rows.append({"period": "2025", "metric": "천연가스 발전량", "unit": "TWh",
                     "official": 360, "ember": round(gas_twh, 2), "approximate": True})
        sources.append({"label": "중국 천연가스 산업 보고서 2026", "url": CHINA_NEA_GAS})
    if as_of >= "2026-11-02":
        monthly = {"2026-07": -4.0, "2026-08": -4.6, "2026-09": -1.9}
        for period, official in monthly.items():
            previous = coal.get(shift(period, -12), 0)
            if period in coal and previous > 0:
                rows.append({"period": period, "metric": "석탄 발전 전년 동월 대비", "unit": "%",
                             "official": official, "ember": round(100 * (coal[period] / previous - 1), 2)})
        if any(row["period"] in monthly for row in rows):
            sources.append({"label": "중국 국가에너지국 3분기 발표", "url": CHINA_NEA_QUARTER})
    if not rows:
        return None
    sources.append({"label": "Ember 중국 발전량 추계 방법", "url": CHINA_EMBER_METHOD})
    return {"rows": rows, "sources": sources, "levels": levels}


def china_source_scenarios(levels, baseline):
    result = {}
    for fuel, level in levels.items():
        elapsed = month_index(baseline["period"]) - month_index(level["through"])
        if level["ember_twh"] <= 0 or not 0 < elapsed <= 18:
            continue
        factor = level["official_twh"] / level["ember_twh"]
        result[fuel] = {
            "reference_period": level["period"], "factor": factor,
            "generation_twh": baseline[fuel]["generation_twh"] * factor,
            "input_pj": baseline[fuel]["input_pj"] * factor,
        }
    return result


def china_annual_input_checks(power):
    result = {}
    for year in ("2022", "2023"):
        months = [f"{year}-{month:02d}" for month in range(1, 13)]
        result[year] = {
            fuel: round(sum(power[fuel][period] for period in months) / EFFICIENCY[fuel], 2)
            for fuel in FUELS if all(period in power.get(fuel, {}) for period in months)
        }
    return result


def build_power_outlook(power, annual, as_of):
    issue = as_of[:7]
    periods = [shift(issue, offset) for offset in range(3)]
    markets, annual_markets, unavailable = {}, {}, {}
    for code, label in MARKETS.items():
        row, reason = market_outlook(power.get(code, {}), issue, periods)
        if row:
            markets[code] = {"label": label, **row}
            if code == "CHN":
                checks = china_generation_checks(power[code], as_of)
                if checks:
                    checks["next_month"] = china_source_scenarios(checks.pop("levels"), row["months"][1])
                    markets[code]["generation_reference"] = checks
                markets[code]["annual_input_checks_pj"] = china_annual_input_checks(power[code])
                if as_of >= "2026-11-02":
                    markets[code]["coal_inventory"] = {
                        "period": "2026-10-25", "million_tonnes": 210, "days": 35,
                        "source": {"label": "중국 국가에너지국 통합급전 대상 발전소 재고", "url": CHINA_NEA_QUARTER},
                    }
                if as_of >= "2026-11-06":
                    markets[code]["coal_inventory"] = {
                        "period": "2026-10-31", "million_tonnes": 210, "days": 36, "lower_bound": True,
                        "source": {"label": "중국 국가발전개혁위원회 동절기 수급 발표", "url": CHINA_NDRC_WINTER},
                    }
                    markets[code]["gas_peak_supply"] = {"published": "2026-11-06", "bcm_day_floor": 1.75}
        else:
            yearly = annual_market_outlook(annual.get(code, {}), issue[:4])
            if yearly:
                annual_markets[code] = {"label": label, "monthly_gap": reason, **yearly}
            else:
                unavailable[code] = {"label": label, "reason": reason}
    if "KOR" not in markets:
        raise ValueError("Korean reference market could not be built")
    def add_previous_year(row, series, fuels):
        history = observations(series, issue, fuels)
        if fuels == FUELS:
            limits = supply_limits(history, periods[1], shift)
            if limits:
                row["next_month_supply"] = limits
        for month in row["months"]:
            previous = history.get(shift(month["period"], -12))
            if previous is not None:
                for fuel, value in zip(fuels, previous[1:]):
                    month[fuel]["previous_year_twh"] = float(value)

    for code in ("EU27", "CHN"):
        if code in markets:
            add_previous_year(markets[code], power[code], FUELS)
    eu_members = {}
    for code, (_, label) in EU_MEMBERS.items():
        series = power.get(code, {})
        row, reason = market_outlook(series, issue, periods)
        fuels = FUELS
        if not row:
            for fuel in FUELS:
                row, _ = market_outlook(series, issue, periods, (fuel,))
                if row:
                    fuels = (fuel,)
                    break
        if row:
            add_previous_year(row, series, fuels)
            eu_members[code] = {"label": label, "forecast_fuels": list(fuels), **row}
        else:
            latest_total = max((period for period in series.get("total", {}) if period < issue), default=None)
            eu_members[code] = {"label": label, "reason": reason, "latest_total": latest_total}
    for code, market in {**markets, **eu_members}.items():
        if market.get("forecast_fuels", list(FUELS)) != list(FUELS):
            continue
        if "months" in market:
            mix = transition_data(power[code], market, issue, code, shift, TWH_TO_PJ)
            if mix:
                market["transition"] = mix
    return {
        "schema_version": "thermal_power_outlook_v1", "as_of": as_of, "periods": periods,
        "source": {"label": "Ember 월별 발전량", "url": EMBER_PAGE},
        "annual_source": {"label": "Ember 연간 발전량", "url": EMBER_YEARLY_PAGE},
        "efficiency": EFFICIENCY, "markets": markets, "annual_markets": annual_markets, "unavailable": unavailable,
        "eu_members": eu_members,
        **({"supply_context": JANUARY_2027} if periods[1] == JANUARY_2027["period"] else {}),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    path = refresh_file(args.cache, "ember", EMBER_CSV)
    yearly = refresh_file(args.cache, "ember_yearly", EMBER_YEARLY)
    data = build_power_outlook(ember_power(path, MARKETS.keys() | EU_MEMBERS.keys(), include_mix=True),
                               ember_power(yearly, MARKETS, "Year"), str(args.as_of))
    write_atomic(args.output, data)
    print("published:", ", ".join(data["markets"]))
    print("annual:", ", ".join(data["annual_markets"]))
    print("unavailable:", data["unavailable"])


if __name__ == "__main__":
    main()
