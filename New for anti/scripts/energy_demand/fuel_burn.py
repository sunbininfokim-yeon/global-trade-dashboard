"""Forecast reported monthly power-sector fuel consumption in its original reporting scope."""

import argparse
import csv
import json
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path
from statistics import mean
from zoneinfo import ZoneInfo

import fitz
import requests

from balance_outlook import daily_normal, fit_weather, hdd, monthly_temperatures, winter_periods
from balance_sources import (COAL_NET, EU_API, GAS_NET, NASA_DAILY, REGIONS, eurostat_series, jodi_monthly,
                             observation, refresh_file)
from build import bounds, mae, predict, released_month, replay, write_atomic
from market_sources import JODI_META, JODI_PAGE
from sources import get, month_index, month_name, nmme_url, power_history, read_nmme
from thermal_power import EU_MEMBERS, days, shift

DATA_DIR = Path(__file__).resolve().parents[2] / "public/data"
OUTPUT = DATA_DIR / "power_fuel_burn_v1.json"
EIA_SOURCE = "https://www.eia.gov/totalenergy/data/browser/index.php?tbl=T02.06"
EIA_CSV = "https://www.eia.gov/totalenergy/data/browser/csv.php?tbl=T02.06"
METI_SOURCE = "https://www.enecho.meti.go.jp/statistics/electric_power/ep002/results.html"
JAPAN_DATASET = "https://queria.io/datasets/queria/enecho"
JAPAN_CATALOG = "https://data.queria.io/datasets/queria/enecho/metadata.db"
TRILLION_BTU_TO_PJ = 1.05505585262
TAIWAN_SOURCE = "https://data.gov.tw/dataset/161214"
TAIWAN_API = "https://ea01.moeaea.gov.tw/a0303/02/api/v1/zone/monthly/3/5"
EGAT_SOURCE = "https://www.eppo.go.th/energy-statistics/electricity-statistic/"
EGAT_WORKBOOK = "https://www.eppo.go.th/wp-content/uploads/2026/04/T05_04_01"
MAE_MOH_SOURCE = "https://www.egat.co.th/sustainability/en/environment/climate/"
MAE_MOH_CHANGE = "2026-01"
MMSCF_TO_MILLION_M3 = 0.028316846592
CHINA_BALANCE = "https://unstats.un.org/unsd/energystats/pubs/balance/2023/bcf.pdf"
NOAA_SOURCE = "https://ftp.cpc.ncep.noaa.gov/NMME/archive/"
MIN_COMMON = 18
MIN_GAIN = 0.05
REPORTING_SERIES = "power_coal"
LIMIT = 36
# Markets whose coal burn is checked against the temperatures that actually occurred.
OBSERVED_MARKETS = ("USA", "JPN", "EU27")
OBSERVED_WINTERS = 15
OBSERVED_MIN_WINTERS = 8
OBSERVED_MIN_TRAINING = 36
NINO_SOURCE = "https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices"


def usa_consumption(stream):
    identifiers = {"CLEIBUS": ("coal", COAL_NET), "NNEIBUS": ("gas", GAS_NET)}
    result = {"coal": {}, "gas": {}}
    for row in csv.DictReader(stream):
        stamp = row["YYYYMM"]
        item = identifiers.get(row["MSN"])
        if not item or not stamp.isdigit() or len(stamp) != 6 or not "01" <= stamp[4:] <= "12" or stamp < "199001":
            continue
        if row["Unit"] != "Trillion Btu":
            raise ValueError("Unexpected EIA heat units")
        value = observation(row["Value"])
        if value is not None and value >= 0:
            fuel, ncv_ratio = item
            result[fuel][f"{stamp[:4]}-{stamp[4:]}"] = value * TRILLION_BTU_TO_PJ * ncv_ratio
    return result


def korea_consumption(as_of, cache, workers):
    cached = cache / "korea.json"
    if cached.exists():
        coal, gas, source = json.loads(cached.read_text())
        if source["released_at"] > str(as_of):
            raise ValueError("Korean fuel snapshot is newer than the selected issue")
    else:
        coal, gas, source = power_history(as_of, workers)
        write_atomic(cached, [coal, gas, source])
    return {
        "scope": "한전 및 발전자회사",
        "source": {"label": "에너지경제연구원 에너지통계월보", "url": source["url"],
                   "released_at": source["released_at"]},
        "fuels": {"coal": ("발전용 유연탄", "tonne", coal), "gas": ("발전용 LNG", "tonne", gas)},
    }


def usa_source(cache):
    path = refresh_file(cache, "eia.csv", EIA_CSV)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        values = usa_consumption(stream)
    return {
        "scope": "미국 EIA 전력 부문 · 저위발열량 환산",
        "source": {"label": "미국 EIA 월간 에너지 리뷰 2.6", "url": EIA_SOURCE},
        "fuels": {"coal": ("발전 부문 석탄", "PJ", values["coal"]), "gas": ("발전 부문 천연가스", "PJ", values["gas"])},
    }



def refresh_japan(cache):
    path = cache / "japan.csv"
    if path.exists():
        return path
    try:
        import duckdb
    except ImportError as error:
        raise RuntimeError("Install DuckDB 1.5.2+ to refresh METI's public table, or reuse the Japan cache.") from error
    extensions = cache / "extensions"
    extensions.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".download")
    try:
        with duckdb.connect(config={"extension_directory": str(extensions)}) as connection:
            connection.execute("INSTALL ducklake; LOAD ducklake; INSTALL httpfs; LOAD httpfs;")
            connection.execute(f"ATTACH 'ducklake:{JAPAN_CATALOG}' AS enecho (READ_ONLY)")
            # The publisher renamed the table once (..._by_type -> ..._by_type_monthly, 2026-12);
            # match the prefix so the next rename does not silently stop the refresh.
            tables = [name for (name,) in connection.execute("""
                SELECT table_name FROM information_schema.tables
                WHERE table_catalog = 'enecho' AND table_schema = 'electric_power'
                  AND table_name LIKE 'power_thermal_fuel_by_type%'
                ORDER BY length(table_name) DESC
            """).fetchall()]
            if not tables:
                raise RuntimeError("METI thermal fuel table not found in the enecho catalog")
            connection.sql(f"""
                SELECT year_month, fuel_name, quantity_unit, consumption_quantity, published_as_of
                FROM enecho.electric_power.{tables[0]}
                WHERE fuel_name IN ('石炭', 'ＬＮＧ')
            """).write_csv(str(temporary))
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
    return path


def japan_source(cache, as_of):
    fuel_codes = {"石炭": "coal", "ＬＮＧ": "gas"}
    values = {code: {} for code in fuel_codes.values()}
    published = []
    with refresh_japan(cache).open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            fuel = fuel_codes.get(row["fuel_name"])
            if not fuel:
                continue
            stamp = row["year_month"]
            if row["quantity_unit"] != "t" or len(stamp) != 6 or not stamp.isdigit() or not "01" <= stamp[4:] <= "12":
                raise ValueError("Unexpected Japanese thermal fuel record")
            released = row["published_as_of"]
            period = f"{stamp[:4]}-{stamp[4:]}"
            if period >= str(as_of)[:7] or (released and released > str(as_of)):
                continue
            raw = observation(row["consumption_quantity"])
            if raw is None or raw < 0:
                continue
            if period in values[fuel]:
                raise ValueError(f"Duplicate Japanese {fuel} record for {period}")
            values[fuel][period] = raw
            if released:
                published.append(released)
    return {
        "scope": "일본 전기사업자 화력발전소 · 석탄 수분 포함 중량",
        "source": {"label": "일본 자원에너지청 전력조사 표 4", "url": METI_SOURCE,
                   "mirror": {"label": "Queria 공개 정리본", "url": JAPAN_DATASET},
                   "released_at": max(published, default=None)},
        "fuels": {"coal": ("발전용 석탄", "tonne", values["coal"]), "gas": ("발전용 LNG", "tonne", values["gas"])},
    }

def taiwan_source(cache):
    path = refresh_file(cache, "taiwan.json", TAIWAN_API)
    rows = json.loads(path.read_text())["全國"]
    # The monthly report contains separate annual, monthly, and year-to-date rows.
    if not (rows[0].get("Column3") == "煤炭 Coal" and "LNG" in rows[0].get("Column9", "")
            and rows[2].get("Column3") == "Total" and rows[3].get("Column3") == "公噸(MT)"
            and rows[3].get("Column9") == "千立方公尺(103m3)"):
        raise ValueError("Unexpected Taiwan national power fuel columns")
    values = {"coal": {}, "gas": {}}
    for row in rows:
        stamp = row.get("Column11")
        if not isinstance(stamp, str) or not re.fullmatch(r"[0-9]{4}/(?:0[1-9]|1[0-2])", stamp):
            continue
        period = stamp.replace("/", "-")
        for fuel, column, scale in (("coal", "Column3", 1), ("gas", "Column9", 1000)):
            value = observation(row.get(column))
            if value is not None and value >= 0:
                if period in values[fuel]:
                    raise ValueError(f"Duplicate Taiwan {fuel} record for {period}")
                values[fuel][period] = value / scale
    return {
        "scope": "대만전력·민간 발전소 · 수입 LNG 사용량은 기체 부피 기준",
        "source": {"label": "대만 경제부 에너지서 월보 3-05", "url": TAIWAN_SOURCE},
        "short_history": True,
        "fuels": {"coal": ("발전용 석탄", "tonne", values["coal"]),
                  "gas": ("발전용 수입 LNG", "million_m3", values["gas"])},
    }


def egat_historical_daily(values, annual):
    # Some workbook rows retain the MMSCF label even though the last column is an annual daily average.
    weighted = sum(value * days(period) for period, value in values.items())
    day_sum = sum(days(period) for period in values)
    if not annual or len(values) != 12:
        raise ValueError("Cannot verify historical EGAT gas quantity basis")
    options = (sum(values.values()), weighted / day_sum)
    matching = [index for index, reference in enumerate(options) if abs(reference / annual - 1) < 0.015]
    if len(matching) != 1:
        raise ValueError(f"Cannot reconcile EGAT gas basis for {min(values)}")
    return matching[0] == 1


def egat_fuel_rows(history, current):
    if history[0][0] != "TABLE 5.4-1M" or str(current[0][0]).strip() != "TABLE 5.4-1":
        raise ValueError("Unexpected EGAT workbook")
    result = {"coal": {}, "gas": {}}
    year = None
    for row in history:
        name = " ".join(str(row[0]).split())
        if isinstance(row[0], (int, float)) and 1986 <= row[0] <= 2100:
            year = int(row[0])
        if year and name in {"LIGNITE", "NATURAL GAS"}:
            fuel, unit, multiplier = ("coal", "1000 TON", 1000) if name == "LIGNITE" else ("gas", "MMSCF", MMSCF_TO_MILLION_M3)
            if row[1] != unit:
                raise ValueError(f"Unexpected EGAT historical fuel unit: {row[1]}")
            values = {f"{year:04}-{month:02}": observation(cell) for month, cell in enumerate(row[2:14], 1)}
            values = {period: value for period, value in values.items() if value is not None and value >= 0}
            daily = fuel == "gas" and egat_historical_daily(values, observation(row[14]))
            for period, value in values.items():
                result[fuel][period] = value * multiplier * (days(period) if daily else 1)

    header = next(i for i, row in enumerate(current) if str(row[0]).strip() == "DATE")
    if str(current[header + 1][4]).strip() != "(MMSCFD)" or str(current[header + 1][5]).strip() != "(TON)":
        raise ValueError("Unexpected EGAT current fuel units")
    month_index_by_text = {name: month for month, name in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split(), 1)}
    year = None
    for row in current[header + 2:]:
        name = str(row[0]).strip()
        if name == "GROWTH  RATE (%)":
            break
        if re.fullmatch(r"20[0-9]{2}", name):
            year = int(name)
        month = month_index_by_text.get(name)
        if not year or month is None:
            continue
        period = f"{year:04}-{month:02}"
        for fuel, cell, multiplier in (("coal", row[5], 1), ("gas", row[4], days(period) * MMSCF_TO_MILLION_M3)):
            value = observation(cell)
            if value is not None and value >= 0:
                result[fuel].setdefault(period, value * multiplier)
    return result


def thailand_source(cache):
    import xlrd

    sheets = []
    for filename, variant in (("egat-1.xls", "-1"), ("egat.xls", "")):
        path = refresh_file(cache, filename, EGAT_WORKBOOK + variant + ".xls")
        sheet = xlrd.open_workbook(str(path)).sheet_by_index(0)
        sheets.append([sheet.row_values(i) for i in range(sheet.nrows)])
    values = egat_fuel_rows(*sheets)
    return {
        "scope": "태국 전력공사(EGAT) 발전소 · 갈탄 및 전체 공급원 천연가스",
        "source": {"label": "태국 EPPO 발전연료 사용량 표 5.4-1", "url": EGAT_SOURCE},
        "regime": {"coal": MAE_MOH_CHANGE},
        "operations": {"label": "EGAT 매모 발전소 설비 변경", "url": MAE_MOH_SOURCE},
        "fuels": {"coal": ("발전용 갈탄", "tonne", values["coal"]),
                  "gas": ("발전용 천연가스", "million_m3", values["gas"])},
    }


def thailand_lng(cache):
    path = cache / "jodi.zip"
    if not path.exists():
        metadata = get(JODI_META).json()
        file = next(entry["filename"] for entry in metadata["files"] if entry["format"] == "CSV" and not entry["ignore"])
        path = refresh_file(cache, "jodi.zip", f"https://www.jodidata.org/jodi-publisher/gas/{metadata['publicationId']}/{file}")
    series = jodi_monthly(path, {"THA": ("태국", None, "TH", ())})["THA"]["lng_import"]
    return {period: value for period, value in series.items() if period >= "2015-01"}


def eu_fuel_market(coal, gas, geo, label):
    common = {"geo": geo, "nrg_bal": "TI_EHG_MAP"}
    hard = eurostat_series(coal, **common, siec="C0100")
    brown = eurostat_series(coal, **common, siec="C0200")
    # Keep only months for which both coal grades were reported.
    solid = {period: (hard[period] + brown[period]) * 1000
             for period in sorted(hard.keys() & brown.keys()) if min(hard[period], brown[period]) >= 0}
    natural_gas = {period: value * GAS_NET / 1000 for period, value in eurostat_series(
        gas, **common, siec="G3000").items() if value >= 0}
    return {
        "label": label,
        "scope": f"{label} · 주사업 전력·열 생산자 · 석탄 인도량과 가스 전환 투입",
        "source": {"label": "Eurostat 월별 고체연료",
                   "url": "https://ec.europa.eu/eurostat/databrowser/view/nrg_cb_sffm/default/table?lang=en",
                   "additional": {"label": "Eurostat 월별 가스",
                                  "url": "https://ec.europa.eu/eurostat/databrowser/view/nrg_cb_gasm/default/table?lang=en"}},
        "fuels": {"coal": ("경탄·갈탄 인도량", "tonne", solid),
                  "gas": ("천연가스 투입", "PJ", natural_gas)},
    }


def eu_source(cache):
    geo = "EU27_2020"
    common = {"geo": geo, "nrg_bal": "TI_EHG_MAP"}
    coal = refresh_file(cache, "eu_fuel_coal.json", EU_API + "nrg_cb_sffm", {**common, "unit": "THS_T"})
    gas = refresh_file(cache, "eu_fuel_gas.json", EU_API + "nrg_cb_gasm", {**common, "unit": "TJ_GCV"})
    return eu_fuel_market(json.loads(coal.read_text()), json.loads(gas.read_text()), geo, "EU 27개국")


def eu_member_sources(cache):
    common = {"geo": [geo for geo, _ in EU_MEMBERS.values()], "nrg_bal": "TI_EHG_MAP"}
    coal_file = refresh_file(cache, "eu_members_coal.json", EU_API + "nrg_cb_sffm",
                             {**common, "unit": "THS_T", "siec": ["C0100", "C0200"]})
    gas_file = refresh_file(cache, "eu_members_gas.json", EU_API + "nrg_cb_gasm",
                            {**common, "unit": "TJ_GCV", "siec": "G3000"})
    coal, gas = json.loads(coal_file.read_text()), json.loads(gas_file.read_text())
    return {code: eu_fuel_market(coal, gas, geo, label) for code, (geo, label) in EU_MEMBERS.items()}


def china_annual_input(cache):
    path = refresh_file(cache, "un_energy_balances_2023.pdf", CHINA_BALANCE)
    rows = {}
    with fitz.open(str(path)) as report:
        for page in report:
            lines = [line.strip() for line in page.get_text(sort=True).splitlines() if line.strip()]
            if lines[:2] != ["China", "Terajoules"]:
                continue
            year = next(line for line in lines if re.fullmatch(r"20[0-9]{2}", line))
            row = next(line.split()[2:] for line in lines if line.startswith("Electricity plants "))
            if len(row) != 11 or not all(re.fullmatch(r"-[0-9]+", row[i]) for i in (0, 4)):
                raise ValueError("Unexpected UN China generating-plant input columns")
            rows[year] = {"year": year, "primary_coal_pj": -int(row[0]) / 1000, "natural_gas_pj": -int(row[4]) / 1000}
    if set(rows) != {"2022", "2023"}:
        raise ValueError("Incomplete UN China power-sector energy balance")
    return {"source": {"label": "UN 2023 에너지밸런스 · 중국", "url": CHINA_BALANCE + "#page=12"},
            "years": [rows[year] for year in sorted(rows)]}


def archive_temperature(cache, as_of, workers):
    today = str(as_of)[:7]
    latest = shift(today, -int(as_of.day < 8))
    offset = month_index(today) - month_index(latest)
    directory = cache / "noaa"

    def load(issue):
        file = directory / f"{issue}.json"
        if not file.exists():
            try:
                data = read_nmme(get(nmme_url(issue, "tmp2m")).content, issue, "tmp2m")
            except requests.HTTPError as error:
                if error.response.status_code == 404:
                    return issue, {}
                raise
            write_atomic(file, data)
        else:
            data = json.loads(file.read_text())
        return shift(issue, offset), {month: {**signal, "released_at": f"{issue}-08"} for month, signal in data.items()}

    sequence = (month_name(i) for i in range(month_index("2019-09"), month_index(latest) + 1))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(load, sequence))


def baseline_candidates(known, target):
    prior = [shift(target, -12 * i) for i in range(1, 4)]
    available = [stamp for stamp in prior if stamp in known]
    if len(available) < 2:
        return {}
    values = {"seasonal": mean(known[stamp] / days(stamp) for stamp in available) * days(target)}
    if prior[0] not in known:
        return values
    last_year = known[prior[0]] * days(target) / days(prior[0])
    values["last_year"] = last_year
    newest = max(known)
    recent = [shift(newest, -i) for i in range(12)]
    previous = [shift(stamp, -12) for stamp in recent]
    if all(stamp in known for stamp in recent + previous):
        old = sum(known[stamp] for stamp in previous)
        if old > 0:
            ratio = sum(known[stamp] for stamp in recent) / old
            values["recent_change"] = last_year * min(1.25, max(0.75, ratio))
    return values


def trained(actual, issue):
    return {period: value for period, value in actual.items()
            if released_month(REPORTING_SERIES, period) <= month_index(issue)}


def comparison(rows, candidate, baseline, stable=False):
    paired = [(period, errors) for period, errors in rows if candidate in errors and baseline in errors]
    if len(paired) < MIN_COMMON:
        return None
    first = len(paired) // 2
    groups = (paired[:first], paired[first:]) if stable else (paired,)
    gains = []
    for group in groups:
        ref = mae([row[1][baseline] for row in group])
        if ref <= 0:
            return None
        gains.append(1 - mae([row[1][candidate] for row in group]) / ref)
    return {
        "candidate": candidate, "reference": baseline, "win": min(gains) >= MIN_GAIN,
        "months": len(paired), "from": paired[0][0], "through": paired[-1][0],
        "reference_mae": mae([row[1][baseline] for row in paired]),
        "candidate_mae": mae([row[1][candidate] for row in paired]),
    }


def evaluated_residuals(actual, lead, replay_weather):
    weather_errors = {row["target"]: row["errors"]["air"] for row in replay_weather if "air" in row["errors"]}
    rows = []
    for period in sorted(actual)[-LIMIT:]:
        origin = shift(period, -lead)
        points = baseline_candidates(trained(actual, origin), period)
        errors = {candidate: actual[period] - value for candidate, value in points.items()}
        if period in weather_errors:
            errors["air"] = weather_errors[period]
        if errors:
            rows.append((period, errors))
    return rows


def recent_regime_point(actual, target, regime_start):
    known = {period: value for period, value in actual.items() if period >= regime_start}
    if len(known) < 3:
        return None
    return sum(known.values()) / sum(days(period) for period in known) * days(target)


def regime_forecast(actual, issue, target, regime_start):
    point = recent_regime_point(actual, target, regime_start)
    if point is None:
        return None
    lead = month_index(target) - month_index(issue)
    errors = []
    for month, value in sorted(actual.items()):
        if month >= regime_start:
            known = trained(actual, shift(month, -lead))
            candidate = recent_regime_point(known, month, regime_start)
            if candidate is not None:
                errors.append(value - candidate)
    return {"period": target, "point": point, "normal": point, "method": "recent_regime",
            "validation_months": len(errors), "mae": mae(errors) if len(errors) >= 3 else None}


def fuel_history(actual):
    periods = sorted(actual)
    return {"actual_from": periods[0] if periods else None, "actual_through": periods[-1] if periods else None,
            "observations": len(periods), "actual": [{"period": period, "value": actual[period]} for period in periods[-12:]]}


def fuel_outlook(actual, weather, issue, targets, short_history=False, regime_start=None, winter_reference=False):
    actual = {period: value for period, value in actual.items() if period < issue}
    short = len(actual) < 42
    if short and (not short_history or len(actual) < 18):
        raise ValueError("Insufficient monthly fuel consumption observations")
    months = []
    for target in targets:
        regime = regime_forecast(actual, issue, target, regime_start) if regime_start else None
        if regime:
            months.append(regime)
            continue
        if short:
            prior = shift(target, -12)
            point = actual[prior] * days(target) / days(prior)
            months.append({"period": target, "point": point, "normal": point,
                           "method": "short_last_year", "validation_months": 0})
            continue
        lead = month_index(target) - month_index(issue)
        past_weather = replay(actual, weather, lead, REPORTING_SERIES)
        tests = evaluated_residuals(actual, lead, past_weather)
        points = baseline_candidates(actual, target)
        if "seasonal" not in points:
            raise ValueError(f"Missing seasonal fuel forecast for {target}")
        signal = weather.get(issue, {}).get(target)
        weather_point = predict(actual, past_weather, issue, target, signal, REPORTING_SERIES, live=True).get("air")

        baseline = "seasonal"
        winning_gain = MIN_GAIN
        for candidate in ("last_year", "recent_change"):
            evaluation = comparison(tests, candidate, "seasonal")
            if candidate in points and evaluation and evaluation["win"]:
                gain = 1 - evaluation["candidate_mae"] / evaluation["reference_mae"]
                if gain >= winning_gain:
                    baseline, winning_gain = candidate, gain

        weather_score = comparison(tests, "air", baseline, stable=True)
        use_weather = bool(weather_point and weather_score and weather_score["win"])
        method = "last_year" if winter_reference else ("air" if use_weather else baseline)
        point, normal = weather_point if method == "air" else (points[method], points[method])
        residuals = [row[1][method] for row in tests if method in row[1]]
        interval = bounds(residuals)
        months.append({
            "period": target, "point": float(point), "normal": float(normal), "method": method,
            "lo": float(max(0, point + interval[0])) if interval else None,
            "hi": float(point + interval[1]) if interval else None,
            "mae": mae(residuals) if residuals else None, "validation_months": len(residuals),
            "weather_validation": weather_score,
            "weather_issue": signal["released_at"] if signal else None,
            "air_anomaly_c": signal["air_c"] if signal else None,
        })
    return {**fuel_history(actual), "months": months}


def eu_fuel_targets(actual, issue, targets):
    if len(actual) < 42:
        return [], "월별 실적 42개월 미만"
    latest = max(actual)
    if month_index(issue) - month_index(latest) > 5:
        return [], f"최근 실적 {latest} · 최신 월별 실적 부족"
    if all(actual.get(shift(latest, -step)) == 0 for step in range(12)):
        return [], "최근 12개월 연속 0으로 공표"
    available = [target for target in targets if baseline_candidates(actual, target)]
    return available, "일부 대상월의 과거 동월 실적 부족" if len(available) < len(targets) else None


def winter_validation(actual, issue):
    """Replay December issues on revised values using the existing release lag."""
    folds = []
    for year in range(int(issue[:4]) - 7, int(issue[:4])):
        origin = f"{year}-12"
        targets = [shift(origin, step) for step in range(3)]
        previous = [shift(target, -12) for target in targets]
        if targets[-1] >= issue or not all(period in actual for period in targets + previous):
            continue
        known = trained(actual, origin)
        if len(known) < 42 or not all(baseline_candidates(known, target) for target in targets):
            continue
        points = fuel_outlook(known, {}, origin, targets)["months"]
        folds.append((origin, [(actual[target], point["point"], actual[prior] * days(target) / days(prior))
                               for target, point, prior in zip(targets, points, previous)]))

    def measure(indexes):
        sums = [tuple(sum(rows[index][column] for index in indexes) for column in range(3))
                for _, rows in folds]
        actual_total = sum(row[0] for row in sums)
        return {name: 100 * sum(abs(row[0] - row[index]) for row in sums) / actual_total
                if actual_total > 0 else None for index, name in enumerate(("model_wape", "last_year_wape"), 1)}

    if not folds:
        return None
    return {"winters": len(folds), "from": folds[0][0], "through": folds[-1][0],
            "winter": measure(range(3)), "january": measure((1,))}


def observed_temperatures(cache, as_of, codes=OBSERVED_MARKETS):
    """NASA POWER daily temperature at the balance outlook's five points per market, and the
    observed Nino 3.4 anomaly, for the observed-temperature coal check."""
    jobs = [(code, index, latitude, longitude) for code in codes
            for index, (latitude, longitude) in enumerate(REGIONS[code][3])]

    def fetch(job):
        code, index, latitude, longitude = job
        path = refresh_file(cache, f"weather_{code}_{index}", NASA_DAILY, {
            "parameters": "T2M", "community": "RE", "latitude": latitude, "longitude": longitude,
            "start": "19900101", "end": as_of.strftime("%Y%m%d"), "format": "JSON"})
        return code, json.loads(path.read_text())["properties"]["parameter"]["T2M"]

    with ThreadPoolExecutor(max_workers=5) as pool:
        stations = list(pool.map(fetch, jobs))
    nino = {}
    for line in refresh_file(cache, "noaa_sst", NINO_SOURCE).read_text().splitlines()[1:]:
        if line.strip():
            year, month, *values = line.split()
            anomaly = observation(values[-1])
            if anomaly is not None and abs(anomaly) < 10:
                nino[f"{int(year):04}-{int(month):02}"] = anomaly
    result = {}
    for code in codes:
        temperatures = monthly_temperatures([series for name, series in stations if name == code])
        result[code] = {"hdd": {period: hdd(values) for period, values in temperatures.items()},
                        "climate": daily_normal(temperatures), "nino": nino}
    return result


def reference_months(known, target, baseline):
    """Months whose actual burn the baseline restates, so their temperature can be netted out."""
    if baseline == "seasonal":
        return [stamp for stamp in (shift(target, -12 * i) for i in range(1, 4)) if stamp in known]
    return [shift(target, -12)]


def temperature_adjusted(known, observed, rate, target, baseline, degree_days):
    """The market's baseline plus the burn implied by the temperature gap between the target
    month and the months the baseline repeats. Anchoring on the baseline keeps US coal's
    structural decline in the level: an HDD model on a 3-year mean over-forecast 14 of 15 winters."""
    point = baseline_candidates(known, target).get(baseline)
    months = reference_months(known, target, baseline)
    if point is None or not months or not all(stamp in observed for stamp in months):
        return None
    return max(0, point + rate * days(target) * (degree_days - mean(observed[stamp] for stamp in months)))


def observed_winter_check(actual, weather, issue, baseline, count=OBSERVED_WINTERS):
    """Replay December issues of the last winters with the temperatures that actually occurred.

    Each winter is fitted only on months released by its December (three-month lag) and
    compared, as a Dec-Feb total, with the baseline the market uses today."""
    observed, nino = weather["hdd"], weather["nino"]
    winters, errors = [], []
    for year in range(int(issue[:4]) - count, int(issue[:4])):
        targets = winter_periods(year)
        if targets[-1] >= issue or not all(target in actual and target in observed for target in targets):
            continue
        known = trained(actual, f"{year}-12")
        if not known:
            continue
        rate = fit_weather(known, observed, nino, max(known), minimum=OBSERVED_MIN_TRAINING).get("hdd", (None,))[0]
        if rate is None:
            continue
        model = [temperature_adjusted(known, observed, rate, target, baseline, observed[target]) for target in targets]
        base = [baseline_candidates(known, target).get(baseline) for target in targets]
        if None in model or None in base:
            continue
        winters.append((str(year), sum(actual[target] for target in targets), sum(model), sum(base)))
        errors.extend(actual[target] - point for target, point in zip(targets, model))
    if not winters:
        return None, []
    candidate = mean(abs(row[2] - row[1]) for row in winters)
    reference = mean(abs(row[3] - row[1]) for row in winters)
    return {"winters": len(winters), "from": winters[0][0], "through": winters[-1][0], "baseline": baseline,
            "baseline_mae": reference, "candidate_mae": candidate,
            "adopted": len(winters) >= OBSERVED_MIN_WINTERS and reference > 0
            and candidate <= reference * (1 - MIN_GAIN)}, errors


def observed_hdd_outlook(outlook, actual, weather, issue):
    """Correct a statistical coal baseline for normal temperatures when the market's own
    observed winters favour it. NOAA's forecast is not used: it has not been replayed for
    coal burn."""
    baseline = outlook["months"][0]["method"] if outlook["months"] else None
    if baseline not in ("seasonal", "last_year", "recent_change") or not issue.endswith("-12"):
        return outlook, None
    actual = {period: value for period, value in actual.items() if period < issue}
    check, errors = observed_winter_check(actual, weather, issue, baseline)
    if not check or not check["adopted"]:
        return outlook, check
    rate = fit_weather(actual, weather["hdd"], weather["nino"], max(actual)).get("hdd", (None,))[0]
    interval = bounds(errors)
    months = []
    for row in outlook["months"]:
        normal = hdd(weather["climate"][row["period"][-2:]])
        point = None if rate is None or row["method"] != baseline else \
            temperature_adjusted(actual, weather["hdd"], rate, row["period"], baseline, normal)
        if point is None:
            return outlook, {**check, "adopted": False}
        months.append({**row, "point": point, "normal": point, "method": "observed_hdd", "baseline": baseline,
                       "lo": max(0, point + interval[0]) if interval else None,
                       "hi": point + interval[1] if interval else None,
                       "mae": mae(errors), "validation_months": len(errors)})
    return {**outlook, "months": months}, check


def build_burn(inputs, weather, as_of, national_lng=None, china_reference=None, eu_members=None, observed=None):
    issue = as_of[:7]
    periods = [shift(issue, step) for step in range(3)]

    def build_market(code, market):
        fuels = {}
        for fuel, (label, unit, actual) in market["fuels"].items():
            targets, note = periods, None
            if code in EU_MEMBERS:
                actual = {period: value for period, value in actual.items() if period < issue}
                targets, note = eu_fuel_targets(actual, issue, periods)
            validation = winter_validation(actual, issue) if targets and (code == "EU27" or code in EU_MEMBERS) else None
            use_reference = bool(code in EU_MEMBERS and issue.endswith("-12") and validation and
                                 validation["winters"] >= 5 and
                                 all(validation[window]["last_year_wape"] is not None and
                                     validation[window]["last_year_wape"] < validation[window]["model_wape"]
                                     for window in ("winter", "january")) and
                                 all(shift(period, -12) in actual for period in targets))
            if targets:
                outlook = fuel_outlook(actual, weather.get(code, {}), issue, targets,
                                       market.get("short_history", False), market.get("regime", {}).get(fuel),
                                       winter_reference=use_reference)
            else:
                outlook = {**fuel_history(actual), "months": []}
            observed_check = None
            if fuel == "coal" and code in (observed or {}) and outlook["months"]:
                outlook, observed_check = observed_hdd_outlook(outlook, actual, observed[code], issue)
            if code in EU_MEMBERS:
                for row in outlook["months"]:
                    for field in ("weather_validation", "weather_issue", "air_anomaly_c"):
                        if field in row and row[field] is None:
                            del row[field]
            fuels[fuel] = {"label": label, "unit": unit, **outlook}
            if note:
                fuels[fuel]["outlook_note"] = note
            if validation:
                fuels[fuel].update(winter_validation=validation, winter_baseline_adopted=use_reference)
            if observed_check:
                fuels[fuel]["observed_weather_validation"] = observed_check
        return {**market, "fuels": fuels}

    markets = {code: build_market(code, market) for code, market in inputs.items()}
    if national_lng and "THA" in markets:
        markets["THA"]["national_lng"] = {
            "source": {"label": "JODI 태국 LNG 수입", "url": JODI_PAGE},
            **fuel_outlook(national_lng, {}, issue, periods),
        }
    return {"schema_version": "power_fuel_burn_v1", "as_of": as_of, "periods": periods, "markets": markets,
            "annual_references": {"CHN": china_reference} if china_reference else {},
            "weather_source": {"label": "NOAA NMME 계절예보", "url": NOAA_SOURCE},
            "observed_weather_source": {"label": "NASA POWER 일별 기온 · NOAA CPC Niño 3.4",
                                        "url": "https://power.larc.nasa.gov/"},
            "eu_members": {code: build_market(code, market) for code, market in (eu_members or {}).items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--as-of", type=date.fromisoformat, default=datetime.now(ZoneInfo("Asia/Seoul")).date())
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    actual = {"KOR": korea_consumption(args.as_of, args.cache, args.workers),
              "JPN": japan_source(args.cache, args.as_of), "USA": usa_source(args.cache),
              "TWN": taiwan_source(args.cache), "THA": thailand_source(args.cache),
              "EU27": eu_source(args.cache)}
    weather = {"KOR": archive_temperature(args.cache, args.as_of, args.workers)}
    eu_members = eu_member_sources(args.cache)
    observed = observed_temperatures(args.cache, args.as_of)
    write_atomic(args.output, build_burn(actual, weather, str(args.as_of),
                                         thailand_lng(args.cache), china_annual_input(args.cache), eu_members,
                                         observed))


if __name__ == "__main__":
    main()
