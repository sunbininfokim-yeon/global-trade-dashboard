"""Collect public EU power and gas observations with standard-library dependencies."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from math import isfinite
from statistics import mean
from zoneinfo import ZoneInfo

ENTSOG = "https://transparency.entsog.eu/api/v1/operationalData"
CBPF = "https://api.energy-charts.info/v2/cbpf"
ATC_ROOT = "https://publicationtool.jao.eu/coreID/api/data/"
CORE_TZ = ZoneInfo("Europe/Amsterdam")
GAS_MARKETS = {"DEU": "DE", "FRA": "FR", "POL": "PL", "NLD": "NL", "ESP": "ES", "ITA": "IT"}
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


def observation(raw):
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if isfinite(value) else None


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


def sidc_capacity(raw, day, updates=None):
    midnight = datetime.combine(day, datetime.min.time(), CORE_TZ)
    first, last = midnight.timestamp(), (midnight + timedelta(days=1)).timestamp()
    expected = set(range(int(first), int(last), 900))
    slots = {}
    rounds = [("A", 0, raw), *updates] if updates else [("A", 0, raw)]
    for stage, earliest_hour, report in rounds:
        for row in report.get("data", []):
            delivery = datetime.fromisoformat(row["dateTimeUtc"])
            stamp = delivery.timestamp()
            if stamp in expected and delivery.astimezone(CORE_TZ).hour >= earliest_hour:
                slot = slots.setdefault(stamp, {})
                for key, value in row.items():
                    if key.startswith("border_") and (capacity := observation(value)) is not None:
                        slot[key] = (capacity, stage)
    result = {}
    for key in sorted(set().union(*(row.keys() for row in slots.values()))):
        if any(stamp not in slots or key not in slots[stamp] for stamp in expected):
            continue
        entries = [slots[stamp][key] for stamp in sorted(expected)]
        values = [item[0] for item in entries]
        sender, receiver = key.removeprefix("border_").split("_", 1)
        border = {
            "from": sender, "average_mw": round(mean(values), 1), "minimum_mw": min(values),
            "energy_gwh": round(sum(max(0, value) for value in values) / 4000, 3),
            "positive_slots": sum(value > 0 for value in values),
        }
        if updates:
            border["stages"] = sorted({item[1] for item in entries})
        result.setdefault(receiver, []).append(border)
    return {geo: {"period": str(day), "slots": len(expected), "borders": rows} for geo, rows in result.items()}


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


def retain(previous, new):
    """Keep each last observation independently when a provider is late."""
    merged = {}
    for key in previous.keys() | new.keys():
        prior, updated = previous.get(key) or {}, new.get(key) or {}
        old_date = prior.get("period") or prior.get("through", "")
        new_date = updated.get("period") or updated.get("through", "")
        if key == "atc" and new_date == old_date:
            old_stages = {stage for border in prior.get("borders", []) for stage in border.get("stages", [])}
            new_stages = {stage for border in updated.get("borders", []) for stage in border.get("stages", [])}
            if not old_stages <= new_stages:
                updated = {}
        if updated and new_date >= old_date:
            merged[key] = updated
        elif prior:
            merged[key] = prior
    return merged


def parse_source(parser, fallback, *args):
    try:
        return parser(*args)
    except (KeyError, TypeError, ValueError) as error:
        print(f"{parser.__name__} rejected payload: {type(error).__name__}")
        return fallback


def live_observations(fetch, storage, as_of, previous=None):
    end = as_of - timedelta(days=1)
    start = end - timedelta(days=6)
    midnight = datetime.combine(end, datetime.min.time(), CORE_TZ)

    def utc_stamp(value):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")

    atc_params = {"FromUTC": utc_stamp(midnight), "ToUTC": utc_stamp(midnight.replace(hour=23, minute=59))}
    jobs = {
        f"jao_{stage}_{end}.json": (ATC_ROOT + f"IDCC{stage}_intradayAtc", atc_params)
        for stage in "ABCDE"
    }
    jobs[f"jao_initial_{end}.json"] = (ATC_ROOT + "IDCCA_initialAtc", atc_params)
    for code, geo in GAS_MARKETS.items():
        jobs[f"cbpf_{code}_{end}.json"] = (CBPF, {"country": geo.lower(), "start": str(start), "end": str(end)})
        for role, (operator, point) in POINTS.get(code, {}).items():
            jobs[f"{code}_{role}_{end}.json"] = (ENTSOG, {
                "indicator": ",".join(INDICATORS.values()), "periodType": "day", "from": str(start),
                "to": str(end), "pointDirection": f"{operator}{point}entry", "limit": -1})
    with ThreadPoolExecutor(max_workers=4) as pool:
        tasks = {name: pool.submit(fetch, name, url, params) for name, (url, params) in jobs.items()}
        raw = {name: task.result() for name, task in tasks.items()}
    initial = parse_source(sidc_capacity, {}, raw[f"jao_initial_{end}.json"], end)
    stages = [(stage, hour, raw[f"jao_{stage}_{end}.json"]) for stage, hour in zip("BCDE", (0, 6, 12, 18))]
    final = parse_source(sidc_capacity, {}, raw[f"jao_A_{end}.json"], end, stages)
    current = {}
    for code, geo in GAS_MARKETS.items():
        row = {"power": parse_source(cross_border_power, None, raw[f"cbpf_{code}_{end}.json"], start, end)}
        for role, (operator, point) in POINTS.get(code, {}).items():
            row[role] = parse_source(point_snapshot, None, raw[f"{code}_{role}_{end}.json"],
                                     operator, point, start, end)
        current[geo] = row
    prior = (previous or {}).get("markets", {})
    regions = set(current) | set(initial) | set(final) | set(prior) | {"EU27_2020"}
    regions |= {row["country"] for row in storage.get("series", []) if row.get("provider") in ("agsi", "alsi")
                and len(row["country"]) == 2 and row["country"] != "EU"}
    markets = {}
    for geo in sorted(regions):
        operational = {**current.get(geo, {}), "atc": final.get(geo), "atc_initial": initial.get(geo)}
        previous_market = prior.get(geo, {})
        latest = retain({key: value for key, value in previous_market.items() if key != "gie"}, operational)
        latest["gie"] = retain(previous_market.get("gie", {}), gie_observations(storage, geo, as_of))
        if any(latest.values()):
            markets[geo] = latest
    return {"as_of": str(as_of), "markets": markets}
