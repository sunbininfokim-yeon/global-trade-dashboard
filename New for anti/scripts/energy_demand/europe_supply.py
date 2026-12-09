"""Build European coal procurement and observed gas and power supply evidence."""

import argparse
import json
from datetime import date, datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import requests

from balance_sources import EU_API, eurostat_series, refresh_file
from build import bounds, write_atomic
from europe_observations import live_observations
from fuel_burn import baseline_candidates, eu_fuel_targets, fuel_outlook, trained
from thermal_power import EU_MEMBERS, shift

DATA_DIR = Path(__file__).resolve().parents[2] / "public/data"
REGIONS = {"EU27": ("EU27_2020", "유럽연합 27개국"), **EU_MEMBERS}
COAL = EU_API + "nrg_cb_sffm"
BALANCE = {"production": "IPRD", "imports": "IMP", "exports": "EXP",
           "opening": "STKOP_NAT", "closing": "STKCL_NAT", "draw": "STK_CHG"}
GRADES = {"hard": "C0100", "brown": "C0200"}
INDICATORS = {"physical": "Physical Flow", "technical": "Firm Technical", "available": "Firm Available"}
def grade_histories(raw, geo, issue):
    return {name: {period: value for period, value in eurostat_series(
        raw, geo=geo, siec=siec, nrg_bal="TI_EHG_MAP").items() if period < issue and value >= 0}
        for name, siec in GRADES.items()}


def grade_share(history, target):
    hard, brown = (history[name] for name in GRADES)
    joint = {month: hard[month] + brown[month] for month in hard.keys() & brown.keys()}
    same = [month for year in range(1, 4) if (month := shift(target, -12 * year)) in joint and joint[month] > 0]
    if len(same) < 2:
        return None
    return sum(hard[month] for month in same) / sum(joint[month] for month in same)


def grade_model(history, issue, target):
    points = [fuel_outlook(actual, {}, issue, [target])["months"][0]["point"]
              if len(actual) >= 42 and baseline_candidates(actual, target) else None for actual in history.values()]
    if all(point is not None for point in points) and sum(points) > 0:
        return points[0] / sum(points)
    return None


def reconciliation(history, issue, target, anchor):
    hard, brown = (history[name] for name in GRADES)
    joint = {month: hard[month] + brown[month] for month in hard.keys() & brown.keys()}
    methods = {"previous_mix": grade_share(history, target), "modeled_mix": grade_model(history, issue, target)}
    if methods["previous_mix"] is None:
        return None
    errors = {method: [] for method in methods}
    mix_errors = {method: [] for method in methods}
    for period in sorted(joint)[-240:]:
        if period[-2:] != target[-2:] or not joint[period]:
            continue
        origin = shift(period, -1)
        known = {name: trained(actual, origin) for name, actual in history.items()}
        total = trained(joint, origin)
        prior = grade_share(known, period)
        modeled = grade_model(known, origin, period)
        if prior is None or modeled is None or len(total) < 42 or not baseline_candidates(total, period):
            continue
        point = fuel_outlook(total, {}, origin, [period])["months"][0]["point"]
        for method, share in (("previous_mix", prior), ("modeled_mix", modeled)):
            errors[method].append((hard[period] - point * share, brown[period] - point * (1 - share)))
            mix_errors[method].append(abs(hard[period] / joint[period] - share))
    folds = len(errors["previous_mix"])
    scores = {method: round(mean(values) * 100, 3) for method, values in mix_errors.items() if values}
    selected = "previous_mix"
    if (methods["modeled_mix"] is not None and folds >= 5 and scores["previous_mix"] > 0
            and mean(mix_errors["modeled_mix"]) <= 0.95 * mean(mix_errors["previous_mix"])):
        selected = "modeled_mix"
    anchor = round(anchor, 3)
    hard_point = round(anchor * methods[selected], 3)
    return {"total_kt": anchor, "method": selected, "same_month_folds": folds,
            "share_mae_pp": scores}, (hard_point, round(anchor - hard_point, 3)), errors[selected]


def coal_grades(raw, geo, issue, target, total_forecast=None):
    history = grade_histories(raw, geo, issue)
    grades = {}
    for name, actual in history.items():
        targets, reason = eu_fuel_targets(actual, issue, [target]) if actual else ([], "월별 인도량 미보고")
        previous = shift(target, -12)
        latest = max(actual, default=None)
        result = {"observations": len(actual), "latest": latest, "actual_kt": actual.get(latest),
                  "previous_kt": actual.get(previous)}
        if targets:
            forecast = fuel_outlook(actual, {}, issue, targets)["months"][0]
            result.update({f"{key}_kt": round(forecast[key], 3) if forecast[key] is not None else None
                           for key in ("point", "lo", "hi", "mae")})
            result["validation_months"] = forecast["validation_months"]
        else:
            result["reason"] = reason
        grades[name] = result
    if total_forecast is None:
        return grades, None
    anchor = total_forecast["point"] / 1000
    inactive = [name for name, grade in grades.items() if grade.get("reason") == "최근 12개월 연속 0으로 공표"]
    if len(inactive) == 1:
        active = next(name for name in GRADES if name not in inactive)
        if "point_kt" in grades[active]:
            for name, point in ((active, round(anchor, 3)), (inactive[0], 0)):
                grades[name].update(point_kt=point, lo_kt=None, hi_kt=None, mae_kt=None, validation_months=0)
            for key in ("lo", "hi"):
                if total_forecast.get(key) is not None:
                    grades[active][f"{key}_kt"] = round(total_forecast[key] / 1000, 3)
            return grades, {"total_kt": round(anchor, 3), "method": "reported_zero", "same_month_folds": 0}
    eligible = all("point_kt" in grade for grade in grades.values())
    reconciled = reconciliation(history, issue, target, anchor) if eligible else None
    if reconciled:
        audit, points, errors = reconciled
        for index, (name, grade) in enumerate(grades.items()):
            residuals = [row[index] for row in errors]
            window = bounds(residuals, minimum=8)
            point = points[index]
            grade.update(point_kt=point, lo_kt=round(max(0, point + window[0]), 3) if window else None,
                         hi_kt=round(point + window[1], 3) if window else None,
                         mae_kt=round(mean(map(abs, residuals)), 3) if residuals else None,
                         validation_months=len(residuals))
            grade.pop("reason", None)
        return grades, audit
    return grades, None


def national_balance(raw, geo, issue):
    series = {name: eurostat_series(raw, geo=geo, siec="C0100", nrg_bal=source)
              for name, source in BALANCE.items()}
    periods = {period for values in series.values() for period in values if period < issue}
    if not periods:
        return None
    period = max(periods)
    items = {name: values.get(period) for name, values in series.items()}
    imports, exports = items["imports"], items["exports"]
    if imports is not None and exports is not None:
        items["net_imports"] = round(imports - exports, 3)
    return {"period": period, "kt": items}


def read_json(path):
    return json.loads(path.read_text())


def optional_source(cache, name, url, params):
    try:
        return read_json(refresh_file(cache, name, url, params))
    except requests.RequestException as error:
        print(f"{name} unavailable: {type(error).__name__}")
        return {}


def build(cache, storage_path, as_of, burn_path=DATA_DIR / "power_fuel_burn_v1.json"):
    issue = str(as_of)[:7]
    target = shift(issue, 1)
    common = {"unit": "THS_T", "nrg_bal": "TI_EHG_MAP"}
    coal = read_json(refresh_file(cache, "eu_fuel_coal.json", COAL, {**common, "geo": "EU27_2020"}))
    members = read_json(refresh_file(cache, "eu_members_coal.json", COAL, {
        **common, "siec": list(GRADES.values()), "geo": [geo for geo, _ in EU_MEMBERS.values()]}))
    balance = read_json(refresh_file(cache, "hard_coal_balance.json", COAL, {
        "unit": "THS_T", "siec": "C0100", "sinceTimePeriod": shift(issue, -35),
        "nrg_bal": list(BALANCE.values()), "geo": [geo for geo, _ in REGIONS.values()]}))
    gie = read_json(storage_path) if storage_path.is_file() else {}
    burn = read_json(burn_path)
    burn_markets = {**burn["markets"], **burn["eu_members"]} if burn["as_of"][:7] == issue else {}
    observed = live_observations(lambda name, url, params: optional_source(cache, name, url, params), gie, as_of)
    markets = {}
    for code, (geo, label) in REGIONS.items():
        coal_forecast = burn_markets.get(code, {}).get("fuels", {}).get("coal", {}).get("months", [])
        total = next((item for item in coal_forecast if item["period"] == target), None)
        grades, audit = coal_grades(coal if code == "EU27" else members, geo, issue, target, total)
        row = {"label": label, "geo": geo, "grades": grades,
               "hard_coal": national_balance(balance, geo, issue), **observed["markets"].get(geo, {})}
        if audit:
            row["grade_reconciliation"] = audit
        markets[code] = row
    return {"schema_version": "europe_supply_v1", "as_of": str(as_of), "observed_as_of": observed["as_of"],
            "period": target, "markets": markets,
            "sources": {
                "coal": "https://ec.europa.eu/eurostat/databrowser/view/nrg_cb_sffm/default/table?lang=en",
                "pipe": "https://transparency.entsog.eu/",
                "withdrawal": "https://agsi.gie.eu/",
                "sendout": "https://alsi.gie.eu/",
                "power": "https://api.energy-charts.info/",
                "capacity": "https://publicationtool.jao.eu/coreID/",
            }}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--storage", type=Path, default=DATA_DIR / "gas_storage_v1.json")
    parser.add_argument("--burn", type=Path, default=DATA_DIR / "power_fuel_burn_v1.json")
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--output", type=Path, default=DATA_DIR / "europe_supply_v1.json")
    args = parser.parse_args()
    write_atomic(args.output, build(args.cache, args.storage, args.as_of, args.burn))


if __name__ == "__main__":
    main()
