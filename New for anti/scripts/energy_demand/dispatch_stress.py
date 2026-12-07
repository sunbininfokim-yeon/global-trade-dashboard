"""Validate European winter dispatch sensitivities against hourly observations."""

import argparse
import csv
import json
import math
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timezone
from pathlib import Path
from statistics import mean
from time import sleep
from zoneinfo import ZoneInfo

import numpy as np
from requests import HTTPError

from balance_sources import EMBER_CSV, ember_power, refresh_file
from build import write_atomic
from thermal_power import shift
from winter_weather import monthly_weather, temperature_archive

OUTPUT = Path(__file__).resolve().parents[2] / "public/data/dispatch_stress_v1.json"
ENERGY_API = "https://api.energy-charts.info"
NASA_API = "https://power.larc.nasa.gov/api/temporal/daily/point"
RTE_PAGE = "https://www.data.gouv.fr/datasets/donnees-eco2mix-nationales-consolidees-et-definitives"
RTE_API = "https://odre.opendatasoft.com/api/explore/v2.1/catalog/datasets/eco2mix-national-cons-def/exports/csv"
EDF_PAGE = "https://opendata.edf.fr/datasets/historique-des-indisponibilites-des-moyens-de-production-de-edf-sa-depuis-2015"
EDF_API = ("https://opendata.edf.fr/api/explore/v2.1/catalog/datasets/"
           "historique-des-indisponibilites-des-moyens-de-production-de-edf-sa-depuis-2015/exports/csv")
EDF_UNITS = tuple("BELLEVILLE BLAYAIS BUGEY CATTENOM CHINON CHOOZ CIVAUX CRUAS DAMPIERRE FESSENHEIM "
                  "FLAMANVILLE GOLFECH GRAVELINES NOGENT PALUEL PENLY SAINTALBAN SAINTLAURENT TRICASTIN".split())
MARKETS = {
    "DEU": ("de", "Europe/Berlin", [(53.55, 9.99), (52.52, 13.41), (50.11, 8.68)]),
    "POL": ("pl", "Europe/Warsaw", [(52.23, 21.01), (52.41, 16.93), (50.26, 19.02)]),
    "FRA": ("fr", "Europe/Paris", [(48.86, 2.35), (45.76, 4.84), (50.63, 3.06)]),
    "NLD": ("nl", "Europe/Amsterdam", [(52.37, 4.90), (53.22, 6.57), (51.44, 5.48)]),
    "ITA": ("it", "Europe/Rome", [(45.46, 9.19), (41.90, 12.50), (40.85, 14.27)]),
    "ESP": ("es", "Europe/Madrid", [(40.42, -3.70), (41.39, 2.17), (37.39, -5.99)]),
}
SOUTH = ("ITA", "ESP")
SERIES = {
    "coal": ("Fossil brown coal / lignite", "Fossil hard coal"),
    "gas": ("Fossil gas",), "wind": ("Wind offshore", "Wind onshore"), "load": ("Load",),
}
MIN_TEST_WINTERS = 3


def complete_winters(as_of):
    last = as_of.year - (1 if as_of >= date(as_of.year, 3, 1) else 2)
    return list(range(last - 4, last + 1))


def utc_window(year, zone):
    return tuple(datetime.combine(day, time(), ZoneInfo(zone)).astimezone(timezone.utc)
                 for day in (date(year, 12, 1), date(year + 1, 3, 1)))


def power_rows(payload, start, end, allow_partial=False):
    stamps = payload["unix_seconds"]
    paths = {entry["name"]: entry["data"] for entry in payload["production_types"]}
    grouped = {fuel: [paths[name] for name in names if name in paths] for fuel, names in SERIES.items()}
    if not all(grouped.values()):
        raise ValueError("Power source missing a required production or load series")
    return hourly_power(stamps, grouped, start, end, allow_partial)


def rte_series(stream):
    fields = {"coal": "charbon", "gas": "gaz", "wind": "eolien", "load": "consommation"}
    stamps = []
    data = {fuel: [] for fuel in fields}
    for row in csv.DictReader(stream, delimiter=";"):
        raw = {fuel: row[column] for fuel, column in fields.items()}
        # RTE includes empty quarter-hours in periods natively reported every 30 minutes.
        if not any(raw.values()):
            continue
        stamps.append(int(datetime.fromisoformat(row["date_heure"]).timestamp()))
        for fuel, value in raw.items():
            data[fuel].append(float(value) if value else None)
    return stamps, {fuel: [values] for fuel, values in data.items()}


def hourly_power(stamps, grouped, start, end, allow_partial=False):
    """Average the complete 15-, 30- or 60-minute MW samples within each UTC hour."""
    groups = defaultdict(list)
    for index, stamp in enumerate(stamps):
        if start.timestamp() <= stamp < end.timestamp():
            groups[stamp // 3600 * 3600].append(index)
    for hour, indexes in groups.items():
        if len(indexes) not in (1, 2, 4):
            continue
        step = 3600 // len(indexes)
        if [stamps[i] for i in indexes] != list(range(hour, hour + 3600, step)):
            continue
        first, last = indexes[0], indexes[-1]
        nearby = [stamps[i + 1] - stamps[i] for i in range(max(0, first - 2), min(len(stamps) - 1, last + 2))]
        if nearby and min(nearby) < step:
            continue
        values = {}
        for fuel, components in grouped.items():
            selected = [component[i] for component in components for i in indexes]
            if any(value is None or not math.isfinite(value) or value < 0 for value in selected):
                continue
            values[fuel] = sum(selected) / len(indexes) / 1000
        if values and (allow_partial or len(values) == len(grouped)):
            yield datetime.fromtimestamp(hour, timezone.utc), values


def installed_capacity(payload, as_of):
    paths = {entry["name"]: entry["data"] for entry in payload["production_types"]}
    for index in reversed(range(len(payload["time"]))):
        year = int(payload["time"][index])
        if year >= as_of.year:
            continue
        values = {}
        for fuel in ("coal", "gas", "wind"):
            names = [name for name in SERIES[fuel] if name in paths]
            if names and all(paths[name][index] is not None for name in names):
                values[fuel] = round(sum(paths[name][index] for name in names), 3)
        if len(values) == 3:
            return {"year": year, "gw": values}
    return None


def weather_days(payloads):
    points = [payload["properties"]["parameter"] for payload in payloads]
    common = set.intersection(*(set(point["T2M"]) & set(point["WS50M"]) for point in points))
    return {day: (mean(point["T2M"][day] for point in points), mean(point["WS50M"][day] for point in points))
            for day in common if all(point["T2M"][day] > -100 and point["WS50M"][day] >= 0 for point in points)}


def matched_winter(power, weather, zone, outages):
    """Compare hours to the same local month, hour and weekday/weekend stratum."""
    entries = [(stamp, values, weather[stamp.strftime("%Y%m%d")])
               for stamp, values in power if stamp.strftime("%Y%m%d") in weather]
    if len(entries) < 24 * 70:
        return {"reason": "발전·기상 공통 실측 부족", "valid_hours": len(entries)}
    dates = {stamp.date(): conditions for stamp, _, conditions in entries}
    cold, mild, warm = np.quantile([row[0] for row in dates.values()], [0.25, 0.35, 0.80])
    low_wind = float(np.quantile([row[1] for row in dates.values()], 0.50))
    small, normal, high = np.quantile([row[1]["wind"] for row in entries], [0.25, 0.35, 0.85])
    reference = defaultdict(list)
    stressed = []
    timezone_local = ZoneInfo(zone)
    for stamp, values, (air, wind_speed) in entries:
        local = stamp.astimezone(timezone_local)
        key = (local.month, local.hour, local.weekday() >= 5)
        values = {**values, **({"nuclear_unavailable": outages.get(stamp, 0.0)} if outages is not None else {})}
        if mild <= air <= warm and normal <= values["wind"] <= high:
            reference[key].append(values)
        if air <= cold and wind_speed <= low_wind and values["wind"] <= small:
            stressed.append((stamp, key, values))
    benchmarks = {key: {field: mean(row[field] for row in rows) for field in rows[0]}
                  for key, rows in reference.items() if len(rows) >= 3}
    matched = [(stamp, row, benchmarks[key]) for stamp, key, row in stressed if key in benchmarks]
    days = len({stamp.date() for stamp, _, _ in matched})
    if len(matched) < 36 or days < 4:
        return {"reason": "같은 조건의 비교 시간대 부족", "hours": len(matched), "days": days, "valid_hours": len(entries)}
    return {"hours": len(matched), "days": days, "valid_hours": len(entries), "cold_c": float(cold), "low_wind_gw": float(small),
            "actual_gw": {field: mean(row[field] for _, row, _ in matched) for field in matched[0][1]},
            "reference_gw": {field: mean(ref[field] for _, _, ref in matched) for field in matched[0][2]}}


def year_comparison(winters, fuels=("coal", "gas"), training_window=None):
    output = {}
    for fuel in fuels:
        contrasts = [row["actual_gw"][fuel] - row["reference_gw"][fuel] for row in winters]
        errors = [abs(contrasts[i] - mean(contrasts[max(0, i - (training_window or i)):i]))
                  for i in range(2, len(contrasts))]
        mae = mean(errors) if errors else None
        baseline = mean(map(abs, contrasts[2:])) if errors else None
        accepted = len(errors) >= MIN_TEST_WINTERS and baseline > 0 and mae <= baseline * 0.95
        current = contrasts[-training_window:] if training_window else contrasts
        output[fuel] = {"model_mae_gw": mae, "zero_delta_mae_gw": baseline, "tested_winters": len(errors),
                        "applied_delta_gw": mean(current) if accepted else None}
    return output


def southern_winter(power, weather, zone, fuel, cold_only):
    """Match a fuel's reported hours to comparable hours up to three weeks away."""
    timezone_local = ZoneInfo(zone)
    entries = []
    for stamp, values in power:
        condition = weather.get(stamp.strftime("%Y%m%d"))
        if condition is not None and "wind" in values:
            local = stamp.astimezone(timezone_local)
            entries.append((local, condition[0], values))
    if len(entries) < 24 * 70:
        return None
    days = {stamp.date(): air for stamp, air, _ in entries}
    cold, mild, warm = np.quantile(list(days.values()), [0.25, 0.35, 0.80])
    small, normal, high = np.quantile([values["wind"] for _, _, values in entries], [0.25, 0.35, 0.85])
    reference = defaultdict(list)
    stress = []
    valid_hours = 0
    for stamp, air, values in entries:
        if fuel not in values:
            continue
        valid_hours += 1
        day = stamp.date()
        key = stamp.hour, stamp.weekday() >= 5
        output = values[fuel]
        normal_wind = normal <= values["wind"] <= high
        if mild <= air <= warm and normal_wind:
            reference[key].append((day, output))
        if air <= cold and (normal_wind if cold_only else values["wind"] <= small):
            stress.append((day, key, output))
    if valid_hours < 24 * 70:
        return None
    matches = []
    for day, key, output in stress:
        sample = [value for other, value in reference[key] if abs((day - other).days) <= 21]
        if len(sample) >= 3:
            matches.append((day, output, mean(sample)))
    matched_days = len({day for day, _, _ in matches})
    if len(matches) < 36 or matched_days < 4:
        return None
    return {"hours": len(matches), "days": matched_days, "valid_hours": valid_hours,
            "actual_gw": {fuel: mean(row[1] for row in matches)},
            "reference_gw": {fuel: mean(row[2] for row in matches)}}


def southern_validation(rows):
    return {case: {fuel: {**year_comparison(winters, (fuel,), training_window=5)[fuel],
                          "matched_hours": sum(row["hours"] for row in winters),
                          "matched_winters": [row["winter"] for row in winters]}
                   for fuel, winters in samples.items()} for case, samples in rows.items()}


def edf_events(stream):
    """Use the latest revision of every event, including cancelled revisions."""
    latest = {}
    for row in csv.DictReader(stream, delimiter=";"):
        uid, version = row["identifiant"], int(row["numero_de_version"])
        if uid and (uid not in latest or version > int(latest[uid]["numero_de_version"])):
            latest[uid] = row
    for row in latest.values():
        unit = "".join(c for c in row["nom"].upper() if c.isalnum())
        if row["status"] != "Active" or row["type"] not in ("Planifiée", "Fortuite") or not unit.startswith(EDF_UNITS):
            continue
        maximum, available = row["puissance_maximale_mw"], row["puissance_disponible_mw"]
        if not maximum or not available:
            continue
        lost_gw = (float(maximum) - float(available)) / 1000
        if lost_gw > 0 and row["date_de_debut"] and row["date_de_fin"]:
            yield unit, datetime.fromisoformat(row["date_de_debut"]), datetime.fromisoformat(row["date_de_fin"]), lost_gw


def outage_hours(events, start, end):
    bins = defaultdict(dict)
    for unit, opened, closed, lost in events:
        # Hourly samples use the status at the start of the interval.
        first = max(start.timestamp(), math.ceil(opened.timestamp() / 3600) * 3600)
        stop = min(end.timestamp(), closed.timestamp())
        for stamp in range(int(first), math.ceil(stop), 3600):
            bins[stamp][unit] = max(bins[stamp].get(unit, 0), lost)
    return {datetime.fromtimestamp(stamp, timezone.utc): sum(units.values()) for stamp, units in bins.items()}


def collect(cache, as_of, years, forecast_cache=None):
    jobs = {}
    southern_years = list(range(max(2015, years[-1] - 10), years[-1] + 1))
    market_years = {code: southern_years if code in SOUTH else years for code in MARKETS}
    for code, (country, zone, sites) in MARKETS.items():
        jobs[f"{code}-capacity"] = (f"{ENERGY_API}/installed_power", {"country": country, "time_step": "yearly"})
        window = market_years[code]
        if code != "FRA":
            for year in window:
                start, end = utc_window(year, zone)
                jobs[f"{code}-{year}"] = (f"{ENERGY_API}/public_power", {"country": country, "start": start.isoformat(), "end": end.isoformat()})
        for index, (lat, lon) in enumerate(sites):
            name = f"{code}-weather-{index}-{window[0]}-{window[-1]}" if code in SOUTH else f"{code}-weather-{index}-{window[-1]}"
            jobs[name] = (NASA_API, {"parameters": "T2M,WS50M", "community": "RE",
                "latitude": lat, "longitude": lon, "time-standard": "UTC", "format": "JSON",
                "start": f"{window[0]}1130", "end": f"{window[-1] + 1}0301"})

    def download(item):
        name, (url, params) = item
        for attempt in range(5):
            try:
                path = refresh_file(cache, name + ".json", url, params)
                return name, json.loads(path.read_text())
            except HTTPError as error:
                if error.response.status_code != 429 or attempt == 4:
                    raise
                retry_after = error.response.headers.get("Retry-After", "")
                sleep(max(1, int(retry_after)) if retry_after.isdigit() else 30)

    edf_params = {
        "select": "identifiant,numero_de_version,nom,status,type,date_de_debut,date_de_fin,puissance_maximale_mw,puissance_disponible_mw",
        "where": ("filiere = 'Nucléaire' AND type IN ('Planifiée','Fortuite')"
                  f" AND date_de_publication < date'{as_of}'"), "delimiter": ";",
    }
    rte_params = {
        "select": "date_heure,charbon,gaz,eolien,consommation", "order_by": "date_heure", "delimiter": ";",
        "where": " OR ".join(f"(date_heure >= date'{year}-11-30T23:00:00Z' AND date_heure < date'{year + 1}-03-01T00:00:00Z')"
                             for year in years),
    }
    with ThreadPoolExecutor(max_workers=4) as pool:
        archive_job = pool.submit(refresh_file, cache, f"edf-nuclear-notices-{as_of}.csv", EDF_API, edf_params)
        rte_job = pool.submit(refresh_file, cache, f"rte-france-{years[0]}-{years[-1]}.csv", RTE_API, rte_params)
        others = pool.map(download, (job for job in jobs.items() if not job[1][0].endswith("/public_power")))
        raw = dict(download(job) for job in jobs.items() if job[1][0].endswith("/public_power"))
        raw.update(others)
        archive = archive_job.result()
        rte_path = rte_job.result()
    with archive.open(encoding="utf-8-sig", newline="") as stream:
        events = list(edf_events(stream))
    if not events:
        raise ValueError("No usable EDF outage notifications")
    with rte_path.open(encoding="utf-8-sig", newline="") as stream:
        france = rte_series(stream)
    markets = {}
    for code, (_, zone, sites) in MARKETS.items():
        window = market_years[code]
        suffix = f"{window[0]}-{window[-1]}" if code in SOUTH else str(window[-1])
        weather = weather_days([raw[f"{code}-weather-{i}-{suffix}"] for i in range(len(sites))])
        winters, insufficient = [], []
        southern = {case: {"coal": [], "gas": []} for case in ("cold", "compound")}
        for year in window:
            start, end = utc_window(year, zone)
            outages = outage_hours(events, start, end) if code == "FRA" else None
            power = (hourly_power(*france, start, end) if code == "FRA"
                     else power_rows(raw[f"{code}-{year}"], start, end, allow_partial=code in SOUTH))
            power = list(power)
            term = f"{year}–{str(year + 1)[-2:]}"
            if year in years:
                complete = [(stamp, values) for stamp, values in power if SERIES.keys() <= values.keys()]
                result = matched_winter(complete, weather, zone, outages)
                row = {"winter": term, **result}
                (insufficient if "reason" in row else winters).append(row)
            if code in SOUTH:
                for case, fuel_rows in southern.items():
                    for fuel, samples in fuel_rows.items():
                        sample = southern_winter(power, weather, zone, fuel, cold_only=case == "cold")
                        if sample:
                            samples.append({"winter": term, **sample})
        if not winters:
            raise ValueError(f"{code}: no winter with a matched hourly sample")
        markets[code] = {"winters": winters, "insufficient_winters": insufficient, "fuel_validation": year_comparison(winters),
                         "installed_capacity": installed_capacity(raw[f"{code}-capacity"], as_of)}
        if code in SOUTH:
            markets[code]["scenario_validation"] = southern_validation(southern)
    target = shift(str(as_of)[:7], 1)
    if target.endswith("-01"):
        locations = {code: MARKETS[code][2] for code in SOUTH}
        source = forecast_cache or cache / "noaa"
        released, air = temperature_archive(source, as_of, locations, target)
        power = ember_power(refresh_file(cache, "ember", EMBER_CSV), SOUTH)
        for code in SOUTH:
            markets[code]["monthly_weather"] = monthly_weather(power[code], air.get(code, {}), target, released)
    return {"schema_version": "dispatch_stress_v1", "as_of": str(as_of), "markets": markets,
            "sources": {"generation": {"label": "Fraunhofer ISE Energy-Charts · CC BY 4.0", "url": ENERGY_API},
                        "france": {"label": "RTE éCO₂mix 통합·확정 실적", "url": RTE_PAGE},
                        "weather": {"label": "NASA POWER 일별 재분석", "url": "https://power.larc.nasa.gov/docs/services/api/temporal/daily/"},
                        "forecast": {"label": "NOAA NMME 발행 예보", "url": "https://ftp.cpc.ncep.noaa.gov/NMME/archive/"},
                        "outages": {"label": "프랑스 EDF 정지 공시 · Licence Ouverte 2.0", "url": EDF_PAGE}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", required=True, type=Path)
    parser.add_argument("--forecast-cache", type=Path)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    write_atomic(args.output, collect(args.cache, args.as_of, complete_winters(args.as_of), args.forecast_cache))


if __name__ == "__main__":
    main()
