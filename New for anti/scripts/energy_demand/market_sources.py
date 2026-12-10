"""Comparable monthly series for major coal and LNG markets."""

import csv
import io
import math
import zipfile
from datetime import date

import numpy as np
import requests
from scipy.io import netcdf_file

from sources import get, month_index, month_name, nmme_url

EMBER_PAGE = "https://ember-energy.org/data/monthly-electricity-data/"
EMBER_CSV = "https://files.ember-energy.org/public-downloads/generation/outputs/release_generation_monthly_global.csv"
JODI_PAGE = "https://www.jodidata.org/gas/database/data-downloads.aspx"
JODI_META = "https://api.publisher.jodidata.org/web/files/gas"
MARKETS = {
    "KOR": ("KR", "한국", [(37.6, 127), (35.9, 128.6), (35.2, 129)]),
    "CHN": ("CN", "중국", [(39.9, 116.4), (31.2, 121.5), (23.1, 113.3), (30.6, 104.1), (34.8, 113.6)]),
    "JPN": ("JP", "일본", [(35.7, 139.7), (34.7, 135.5), (35.2, 136.9), (33.6, 130.4), (43.1, 141.4)]),
    "TWN": ("TW", "대만", [(25, 121.5), (24.1, 120.7), (22.6, 120.3)]),
    "IND": ("IN", "인도", [(28.6, 77.2), (19.1, 72.9), (22.6, 88.4), (13.1, 80.3), (23, 72.6)]),
    "IDN": ("ID", "인도네시아", [(-6.2, 106.8), (-7.3, 112.8), (3.6, 98.7)]),
    "VNM": ("VN", "베트남", [(21, 105.8), (10.8, 106.7), (16.1, 108.2)]),
    "USA": ("US", "미국", [(40.7, -74), (41.9, -87.6), (34.1, -118.2), (29.8, -95.4), (33.7, -84.4)]),
    "DEU": ("DE", "독일", [(52.5, 13.4), (50.9, 7), (48.1, 11.6), (53.6, 10)]),
    "GBR": ("GB", "영국", [(51.5, -0.1), (52.5, -1.9), (53.5, -2.2), (55.9, -3.2)]),
    "FRA": ("FR", "프랑스", [(48.9, 2.4), (45.8, 4.8), (43.3, 5.4), (50.6, 3.1)]),
    "ITA": ("IT", "이탈리아", [(45.5, 9.2), (41.9, 12.5), (40.9, 14.3)]),
    "ESP": ("ES", "스페인", [(40.4, -3.7), (41.4, 2.2), (37.4, -6)]),
    "NLD": ("NL", "네덜란드", [(52.4, 4.9), (51.9, 4.5), (52.1, 5.1)]),
    "TUR": ("TR", "튀르키예", [(41, 29), (39.9, 32.9), (38.4, 27.1)]),
}
# Markets that only need NOAA temperature forecasts (the supply balance), not the country
# comparison: their gas or power series are too thin to rank there.
WEATHER_ONLY = {
    "THA": [(13.75, 100.5), (18.8, 98.98), (7.0, 100.47)],
    "PHL": [(14.6, 121.0), (10.3, 123.9), (7.07, 125.6)],
    "MYS": [(3.14, 101.69), (5.4, 100.3), (1.55, 110.35)],
    "BGD": [(23.8, 90.4), (22.36, 91.8), (22.8, 89.55)],
    "PAK": [(24.86, 67.0), (31.55, 74.35), (33.7, 73.05)],
    "SGP": [(1.35, 103.82)],
    "LKA": [(6.93, 79.85), (7.29, 80.63), (9.66, 80.02)],
}
WEATHER_POINTS = {**{code: places for code, (_, _, places) in MARKETS.items()}, **WEATHER_ONLY}
METRICS = {
    "coal_power": ("석탄 발전량", "TWh", EMBER_PAGE),
    "gas_power": ("가스 발전량", "TWh", EMBER_PAGE),
    "lng_import": ("LNG 수입량", "PJ", JODI_PAGE),
    "gas_input": ("발전·열생산용 천연가스 투입량", "PJ", JODI_PAGE),
}


def number(value):
    try:
        result = float(value)
    except (TypeError, ValueError):
        return None
    return result if math.isfinite(result) and result >= 0 else None


def parse_ember(text):
    reader = csv.DictReader(text)
    fields = {"ISO 3 code", "Area", "Date", "Electricity source", "Generation (TWh)"}
    if not fields <= set(reader.fieldnames or []):
        raise ValueError(f"Unrecognized Ember schema: {reader.fieldnames}")
    result = {metric: {} for metric in ("coal_power", "gas_power")}
    names = {"coal": "coal_power", "gas": "gas_power"}
    for row in reader:
        code = "World" if row["Area"] == "World" else row["ISO 3 code"]
        metric = names.get(row["Electricity source"].lower())
        if metric and (code in MARKETS or code == "World"):
            value = number(row["Generation (TWh)"])
            if value is not None:
                put(result[metric].setdefault(code, {}), row["Date"][:7], value)
    return result


def put(series, month, value):
    if month in series and series[month] != value:
        raise ValueError(f"Conflicting source rows for {month}")
    series[month] = value


def parse_jodi(payload):
    codes = {iso2: iso3 for iso3, (iso2, _, _) in MARKETS.items()}
    flows = {"IMPLNG": "lng_import", "MAINTOT": "gas_input"}
    result = {metric: {} for metric in flows.values()}
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        filename = next(name for name in archive.namelist() if name.lower().endswith(".csv"))
        with io.TextIOWrapper(archive.open(filename), encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            for row in reader:
                country = codes.get(row["REF_AREA"])
                metric = flows.get(row["FLOW_BREAKDOWN"])
                if not country or not metric or row["UNIT_MEASURE"] != "TJ":
                    continue
                if row["ENERGY_PRODUCT"] != "NATGAS" or row["ASSESSMENT_CODE"] not in {"1", "2", "3"}:
                    continue
                value = number(row["OBS_VALUE"])
                if value is not None:
                    raw = row["TIME_PERIOD"]
                    period = raw[:7] if "-" in raw else f"{raw[:4]}-{raw[4:6]}"
                    put(result[metric].setdefault(country, {}), period, value / 1000)
    return result


def market_actuals():
    with get(EMBER_CSV, stream=True) as response:
        lines = (line.decode("utf-8-sig") for line in response.iter_lines())
        power = parse_ember(lines)
    metadata = get(JODI_META).json()
    filename = next(item["filename"] for item in metadata["files"] if item["format"] == "CSV" and not item.get("ignore"))
    download = f"https://www.jodidata.org/jodi-publisher/gas/{metadata['publicationId']}/{filename}"
    return {**power, **parse_jodi(get(download).content)}


def market_weather(issue, as_of, korean):
    release = issue + "-08"
    if date.fromisoformat(release) > as_of or not korean:
        return {}
    try:
        response = get(nmme_url(issue, "tmp2m"))
    except requests.HTTPError as error:
        if error.response.status_code == 404:
            return {}
        raise
    result = {country: {} for country in WEATHER_POINTS}
    with netcdf_file(io.BytesIO(response.content), mmap=False) as dataset:
        fields = dataset.variables
        if fields["fcst"].dimensions != ("target", "lat", "lon"):
            raise ValueError("Unexpected NMME grid")
        times = fields["target"].data
        origin = month_index(issue) - int(fields["initial_time"].data[0])
        latitude, longitude = fields["lat"].data, fields["lon"].data % 360
        for country, places in WEATHER_POINTS.items():
            samples = [fields["fcst"].data[:, np.abs(latitude - y).argmin(),
                                          np.abs(longitude - x % 360).argmin()] for y, x in places]
            for value, target in zip(np.mean(samples, axis=0), times):
                period = month_name(origin + int(target))
                if period not in korean or not np.isfinite(value) or abs(value) > 20:
                    continue
                context = korean[period]
                result[country][period] = {"air_c": round(float(value), 3), "released_at": context["released_at"]}
                if "nino34_c" in context:
                    result[country][period]["nino34_c"] = context["nino34_c"]
    return result
