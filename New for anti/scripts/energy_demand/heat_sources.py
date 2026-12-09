"""Monthly Korean sector loads, annual cooking split and observed weather."""

import calendar
import csv
import io
import re
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

import fitz

from sources import KOREA_POINTS, get, month_index, portal_csv, semiannual_publications

NASA = "https://power.larc.nasa.gov/api/temporal/monthly/point"
NASA_INFO = "https://power.larc.nasa.gov/docs/services/api/temporal/monthly/"
SST = "https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices"
COOKING = "https://www.data.go.kr/data/3053099/fileData.do"
GAS_GCV_MJ_PER_NM3 = 42.7  # Published conversion on the ministry dataset.


def heat_rows(pdf_bytes):
    sections = {"coal": ("유연탄 소비", "Bituminous Coal Consumption", "Non-metallic", 6),
                "residential": ("도시가스 수급", "City Gas Overview", "Residential", 10)}
    tables = {}
    with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
        for page in pdf:
            text = page.get_text(sort=True)
            compact = re.sub(r"\s+", "", text)
            for key, (title, english, column, count) in sections.items():
                if key in tables or not all(token.replace(" ", "") in compact for token in (title, english, column)):
                    continue
                entries = parse_month_block(text, count, key)
                if len(entries) >= 12:
                    tables[key] = entries
            if len(tables) == len(sections):
                break
    return tables


def parse_month_block(text, count, key):
    result = {}
    year = None
    for line in text.splitlines():
        cols = re.sub(r"(20\d{2})[pPᵖ]", r"\1 p", line.strip()).split()
        if not cols:
            continue
        if re.fullmatch(r"20\d{2}", cols[0]):
            period = int(cols[0])
            fields = [c for c in cols[1:] if c.lower() != "p"]
            if len(fields) == count + 1 and fields[0].isdigit() and 1 <= int(fields[0]) <= 12:
                year = period
                cols = fields
            else:
                year = None
        if not year or len(cols) != count + 1 or not (cols[0].isdigit() and 1 <= int(cols[0]) <= 12):
            continue
        if not all(re.fullmatch(r"[\d,]+|[-–—]", value) for value in cols[1:]):
            continue
        values = [int(v.replace(",", "")) if v[0].isdigit() else 0 for v in cols[1:]]
        if key == "coal":
            total, transform, industry, steel, target, other = values
            valid = abs(total - transform - industry) <= 2 and abs(industry - steel - target - other) <= 2
        else:
            target = values[8]
            valid = abs(values[5] - sum(values[6:])) <= 2
        if valid and target > 0:
            stamp = f"{year}-{int(cols[0]):02}"
            if stamp in result:
                raise ValueError(f"Duplicate {key} row {stamp}")
            result[stamp] = target
    return result


def heat_histories(as_of, workers):
    def issue(entry):
        release, urls = entry
        for url in urls:
            reports = heat_rows(get(url).content)
            if reports:
                return release, url, reports
        return release, urls[0], {}

    with ThreadPoolExecutor(max_workers=workers) as pool:
        issues = list(pool.map(issue, semiannual_publications(as_of)))
    aggregate = {"coal": {}, "residential": {}}
    sources = {}
    for release, url, tables in issues:
        for key, data in tables.items():
            sources.setdefault(key, {"released_at": str(release), "url": url})
            for stamp, value in data.items():
                if stamp >= str(release)[:7]:
                    raise ValueError(f"Future sector consumption row {stamp}")
                aggregate[key].setdefault(stamp, value)
    if any(len(series) < 60 for series in aggregate.values()):
        raise ValueError("Insufficient Korean monthly sector observations")
    return aggregate, sources


def cooking_amounts(raw):
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        content = raw.decode("cp949")
    rows = csv.DictReader(io.StringIO(content))
    return {int(row["연도"]): (int(row["가정용_취사(천제곱미터)"]), int(row["가정용_난방(천제곱미터)"]))
            for row in rows if row["가정용_취사(천제곱미터)"] and row["가정용_난방(천제곱미터)"]}


def residential_heat(residential_tj, cooking):
    # Convert annual cooking from thousand Nm³ to TJ and allocate it by day.
    daily_cooking = {year: volume * GAS_GCV_MJ_PER_NM3 / 1000 / (365 + calendar.isleap(year))
                     for year, (volume, _) in cooking.items()}
    if not daily_cooking:
        raise ValueError("No official cooking history")
    output = {}
    for stamp, measured in residential_tj.items():
        year, month = map(int, stamp.split("-"))
        # Use prior completed years in all periods, including retrospective tests.
        previous = sorted((y for y in daily_cooking if y < year), reverse=True)[:3]
        if previous:
            days = calendar.monthrange(year, month)[1]
            output[stamp] = max(0, measured - mean(daily_cooking[y] for y in previous) * days) / 1000
    return output


def point_temperatures(data):
    return {f"{stamp[:4]}-{stamp[4:]}": value
            for stamp, value in data["properties"]["parameter"]["T2M"].items()
            if len(stamp) == 6 and "01" <= stamp[4:] <= "12" and -60 < value < 60}


def observed_weather(as_of, workers):
    def point(location):
        latitude, longitude = location
        response = get(NASA, params={"parameters": "T2M", "community": "RE", "latitude": latitude,
                                     "longitude": longitude, "start": 1991, "end": as_of.year, "format": "JSON"})
        return point_temperatures(response.json())

    with ThreadPoolExecutor(max_workers=workers) as pool:
        stations = list(pool.map(point, KOREA_POINTS))
    common = set.intersection(*(set(rows) for rows in stations))
    temperature = {stamp: mean(rows[stamp] for rows in stations) for stamp in common if stamp < str(as_of)[:7]}
    normal = {}
    for month in range(1, 13):
        sample = [value for stamp, value in temperature.items() if 1991 <= int(stamp[:4]) <= 2020 and int(stamp[-2:]) == month]
        if len(sample) >= 20:
            normal[month] = mean(sample)
    if len(normal) != 12:
        raise ValueError("Incomplete 1991–2020 climatology")
    nino = {}
    for line in get(SST).text.splitlines()[1:]:
        if not line.strip():
            continue
        year, month, *values = line.split()
        stamp = f"{int(year):04}-{int(month):02}"
        value = float(values[-1])
        if month_index(stamp) < month_index(str(as_of)[:7]) and abs(value) < 10:
            nino[stamp] = value
    return temperature, normal, nino


def load_heat_inputs(as_of, workers):
    sectors, receipts = heat_histories(as_of, workers)
    raw, cooking_source = portal_csv("3053099")
    if cooking_source["released_at"] > str(as_of):
        raise ValueError("Cooking split was released after the build date")
    actuals = {"coal": sectors["coal"], "gas_heat": residential_heat(sectors["residential"], cooking_amounts(raw))}
    return actuals, receipts, observed_weather(as_of, workers)
