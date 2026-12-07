"""Build European coal procurement and observed gas and power supply evidence."""

import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import requests

from balance_sources import EU_API, eurostat_series, observation, refresh_file
from build import bounds, write_atomic
from fuel_burn import baseline_candidates, eu_fuel_targets, fuel_outlook, trained
from thermal_power import EU_MEMBERS, shift

DATA_DIR = Path(__file__).resolve().parents[2] / "public/data"
REGIONS = {"EU27": ("EU27_2020", "유럽연합 27개국"), **EU_MEMBERS}
COAL = EU_API + "nrg_cb_sffm"
ENTSOG = "https://transparency.entsog.eu/api/v1/operationalData"
CBPF = "https://api.energy-charts.info/v2/cbpf"
ATC = "https://publicationtool.jao.eu/coreID/api/data/IDCCA_intradayAtc"
CORE_TZ = ZoneInfo("Europe/Amsterdam")
GAS_MARKETS = ("DEU", "FRA", "POL", "NLD", "ESP", "ITA")
BALANCE = {"production": "IPRD", "imports": "IMP", "exports": "EXP",
           "opening": "STKOP_NAT", "closing": "STKCL_NAT", "draw": "STK_CHG"}
GRADES = {"hard": "C0100", "brown": "C0200"}
INDICATORS = {"physical": "Physical Flow", "technical": "Firm Technical", "available": "Firm Available"}
# One receiving network point per row. These are neither corridor totals nor national totals.
POINTS = {
    "DEU": {"pipe": ("DE-TSO-0009", "ITP-00126"), "storage": ("DE-TSO-0005", "UGS-00341")},
    "FRA": {"pipe": ("FR-TSO-0003", "ITP-00045"), "storage": ("FR-TSO-0002", "UGS-00017")},
    "POL": {"pipe": ("PL-TSO-0002", "ITP-10009"), "storage": ("PL-TSO-0002", "UGS-00424")},
    "NLD": {"pipe": ("NL-TSO-0001", "ITP-00160"), "storage": ("NL-TSO-0001", "UGS-00149")},
    "ESP": {"pipe": ("ES-TSO-0006", "ITP-00048")},
    "ITA": {"pipe": ("IT-TSO-0001", "ITP-00093")},
}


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


def point_snapshot(raw, operator, point, start, end):
    days = [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]
    records = {key: {} for key in INDICATORS}
    by_indicator = {label: name for name, label in INDICATORS.items()}
    label = None
    for row in raw.get("operationalData", []):
        if (row["operatorKey"], row["pointKey"], row["directionKey"], row["unit"]) != (operator, point, "entry", "kWh/d"):
            continue
        key = by_indicator.get(row["indicator"])
        value = observation(row["value"])
        if key is None or value is None or value < 0 or str(row.get("isNA")).lower() in {"1", "true"}:
            continue
        first, last = row["periodFrom"][:10], row["periodTo"][:10]
        for day in days:
            if first <= day < last:
                stamp = row["lastUpdateDateTime"]
                prior = records[key].get(day)
                if prior is None or stamp > prior["updated"]:
                    records[key][day] = {"value": value / 1_000_000, "updated": stamp,
                                         "status": row.get("flowStatus") or None}
        label = row["pointLabel"].strip()
    if not any(records.values()):
        return None
    # Use the same gas day for physical flow and capacities.
    day = max(records["physical"] or set().union(*records.values()))
    values = {key: rows[day]["value"] if day in rows else None for key, rows in records.items()}
    return {"label": label, "period": day, "gwh_day": values,
            "flow_status": records["physical"].get(day, {}).get("status"),
            "observed_days": len(records["physical"])}


def cross_border_power(raw, start, end):
    if raw.get("unit") != "GW" or raw.get("attributes", {}).get("sign_convention") != "positive = import, negative = export":
        return None
    minutes = observation(raw.get("interval_minutes"))
    if not minutes or minutes <= 0:
        return None
    step = timedelta(minutes=minutes)
    zone = ZoneInfo(raw["timezone"])
    first = datetime.combine(start, datetime.min.time(), zone)
    last = datetime.combine(end + timedelta(days=1), datetime.min.time(), zone)
    # Validate by UTC timestamp so offset changes and repeated local hours retain their duration.
    first = first.timestamp()
    last = last.timestamp()
    points = {}
    for row in raw.get("data", []):
        stamp = datetime.fromisoformat(row["timestamp"]).timestamp()
        if first <= stamp < last and (stamp - first) % step.total_seconds() == 0:
            points[stamp] = row["values"]
    expected = round((last - first) / step.total_seconds())
    aggregate = {}
    for name in raw.get("series", []):
        key = name["id"]
        samples = [observation(row.get(key)) for row in points.values()]
        if len(samples) == expected and all(value is not None for value in samples):
            aggregate[key] = round(sum(samples) * minutes / 60_000, 4)
    if not aggregate:
        return None
    total = aggregate.pop("sum", None)
    neighbors = [{"label": item["name"], "net_twh": aggregate[item["id"]]}
                 for item in raw["series"] if item["id"] in aggregate]
    return {"from": str(start), "through": str(end), "net_twh": total, "neighbors": neighbors}


def sidc_capacity(raw, day):
    midnight = datetime.combine(day, datetime.min.time(), CORE_TZ)
    first, last = midnight.timestamp(), (midnight + timedelta(days=1)).timestamp()
    expected = set(range(int(first), int(last), 900))
    slots = {}
    for row in raw.get("data", []):
        stamp = datetime.fromisoformat(row["dateTimeUtc"]).timestamp()
        if stamp in expected:
            slots[stamp] = row
    if slots.keys() != expected:
        return {}
    result = {}
    for key in sorted(set().union(*(row.keys() for row in slots.values()))):
        if not key.startswith("border_"):
            continue
        values = [observation(row.get(key)) for row in slots.values()]
        if any(value is None or value < 0 for value in values):
            continue
        sender, receiver = key.removeprefix("border_").split("_", 1)
        result.setdefault(receiver, []).append({
            "from": sender, "average_mw": round(mean(values), 1), "minimum_mw": min(values),
            "energy_gwh": round(sum(values) / 4000, 3), "positive_slots": sum(value > 0 for value in values),
        })
    return {geo: {"period": str(day), "slots": len(slots), "borders": rows} for geo, rows in result.items()}


def gie_observations(raw, geo, as_of):
    result = {}
    for provider, metric in (("agsi", "withdrawal"), ("alsi", "sendout")):
        country = "EU" if geo == "EU27_2020" else geo
        series = next((row for row in raw.get("series", []) if row["id"] == f"{provider}:{country}"), {})
        key = f"{metric}_gwh_day"
        history = {row["period"]: row for row in series.get("observations", [])
                   if row["period"] < str(as_of) and observation(row.get(key)) is not None}
        if not history:
            continue
        latest = max(history)
        since = str(date.fromisoformat(latest) - timedelta(days=6))
        values = [row[key] for day, row in history.items() if day >= since]
        result[metric] = {"period": latest, "gwh_day": history[latest][key], "quality": history[latest].get("source_quality"),
                          "week_average": round(mean(values), 2), "days": len(values)}
    return result


def atc_snapshot(cache, day):
    def utc_stamp(value):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    midnight = datetime.combine(day, datetime.min.time(), CORE_TZ)
    raw = optional_source(cache, f"jao_atc_{day}.json", ATC, {
        "FromUTC": utc_stamp(midnight), "ToUTC": utc_stamp(midnight.replace(hour=23, minute=59))})
    return sidc_capacity(raw, day)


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
    end = as_of - timedelta(days=1)
    start = end - timedelta(days=6)
    atc = atc_snapshot(cache, end)
    markets = {}
    for code, (geo, label) in REGIONS.items():
        coal_forecast = burn_markets.get(code, {}).get("fuels", {}).get("coal", {}).get("months", [])
        total = next((item for item in coal_forecast if item["period"] == target), None)
        grades, audit = coal_grades(coal if code == "EU27" else members, geo, issue, target, total)
        row = {"label": label, "grades": grades,
               "hard_coal": national_balance(balance, geo, issue), "gie": gie_observations(gie, geo, as_of)}
        if audit:
            row["grade_reconciliation"] = audit
        if geo in atc:
            row["atc"] = atc[geo]
        for role, (operator, point) in POINTS.get(code, {}).items():
            raw = optional_source(cache, f"{code}_{role}_{end}.json", ENTSOG, {
                "indicator": ",".join(INDICATORS.values()), "periodType": "day", "from": str(start),
                "to": str(end), "pointDirection": f"{operator}{point}entry", "limit": -1})
            signal = point_snapshot(raw, operator, point, start, end)
            if signal:
                row[role] = signal
        if code in GAS_MARKETS:
            raw = optional_source(cache, f"cbpf_{code}_{end}.json", CBPF, {
                "country": geo.lower(), "start": str(start), "end": str(end)})
            row["power"] = cross_border_power(raw, start, end)
        markets[code] = row
    return {"schema_version": "europe_supply_v1", "as_of": str(as_of), "period": target, "markets": markets,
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
