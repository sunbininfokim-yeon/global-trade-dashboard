"""Public inputs and unit conversions for the five-market energy outlook."""

import csv
import io
import json
import math
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor

import requests

from market_sources import EMBER_CSV, JODI_META, MARKETS, WEATHER_ONLY, put
from sources import KOREA_POINTS, get

REGIONS = {
    "KOR": ("한국", "KS", "KR", KOREA_POINTS),
    "JPN": ("일본", "JA", "JP", MARKETS["JPN"][2]),
    "CHN": ("중국", "CH", "CN", MARKETS["CHN"][2]),
    "USA": ("미국", "US", "US", MARKETS["USA"][2]),
    "EU27": ("유럽연합 27개국", None, None,
             [(52.5, 13.4), (48.9, 2.4), (41.9, 12.5), (40.4, -3.7), (52.1, 5.1)]),
    # South and Southeast Asia: coal-heavy power systems and LNG importers. EIA (FIPS) and
    # JODI codes; cities weighted to where demand is, not by area.
    "IND": ("인도", "IN", "IN", MARKETS["IND"][2]),
    "IDN": ("인도네시아", "ID", "ID", MARKETS["IDN"][2]),
    "THA": ("태국", "TH", "TH", WEATHER_ONLY["THA"]),
    "PHL": ("필리핀", "RP", "PH", WEATHER_ONLY["PHL"]),
    "VNM": ("베트남", "VM", "VN", MARKETS["VNM"][2]),
    "MYS": ("말레이시아", "MY", "MY", WEATHER_ONLY["MYS"]),
    "BGD": ("방글라데시", "BG", "BD", WEATHER_ONLY["BGD"]),
    "PAK": ("파키스탄", "PK", "PK", WEATHER_ONLY["PAK"]),
    "SGP": ("싱가포르", "SN", "SG", WEATHER_ONLY["SGP"]),
    "LKA": ("스리랑카", "CE", "LK", WEATHER_ONLY["LKA"]),
}
# Official annual power-sector coal where no monthly generation mix exists. Indonesia: the
# ESDM 2026 Domestic Market Obligation ring-fences 154 Mt for PLN's coal plants (with IPPs).
# Months of a year without an announced figure run at the latest announced year's rate.
OFFICIAL_ANNUAL_COAL = {
    "IDN": {"label": "인도네시아 에너지광물자원부(ESDM) 국내공급의무 중 PLN 석탄발전소 배정량",
            "url": "https://en.antaranews.com/news/422309/govt-steps-up-oversight-on-domestic-coal-quotas",
            "released": "2026-07-11", "annual_mt": {"2026": 154.0}},
}
PPAC_GAS = "https://ppac.gov.in/AjaxController/getGasConsumption"
PPAC_PAGE = "https://ppac.gov.in/natural-gas/consumption"
PPAC_ROWS = {"Total Consumption": "demand", "LNG import": "lng_import"}
EU_PARTNERS = frozenset("AT BE BG HR CY CZ DK EE FI FR DE EL HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())
EU_SIGNAL_MARKETS = ("DEU", "FRA", "ITA", "ESP", "NLD")
GAS_NET = 0.90
COAL_NET = 0.95
TWH_TO_PJ = 3.6
EU_API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
EIA_API = "https://www.eia.gov/international/data/csv/"
NASA_DAILY = "https://power.larc.nasa.gov/api/temporal/daily/point"
SOURCES = {
    "india_monthly": ("인도 전력당국(CEA) 발전소 석탄 소비 · 전력망 운영사(Grid-India) 월별 전력 수요 (R. Andrew, CICERO 정리본)",
                      "https://robbieandrew.github.io/india/"),
    "eppo": ("태국 에너지정책청(EPPO) 월별 연료별 발전량 표 5.2-2", "https://www.eppo.go.th/index.php/en/en-energystatistics/electricity-statistic"),
    "ppac": ("인도 석유계획분석국(PPAC) 월별 가스 소비", "https://ppac.gov.in/natural-gas/consumption"),
    "esdm": ("인도네시아 ESDM 2026 석탄 DMO 배정(Antara 보도)", "https://en.antaranews.com/news/422309/govt-steps-up-oversight-on-domestic-coal-quotas"),
    "steo": ("EIA 단기에너지전망(STEO) 월별 표", "https://www.eia.gov/outlooks/steo/"),
    "iea": ("IEA Global Energy and Climate Model 2026", "https://www.iea.org/files/cb7f1712-aad9-41c8-b80f-dcd37219cb72/GlobalEnergyandClimateModelDocumentation2026.pdf#page=29"),
    "eurostat": ("Eurostat 에너지밸런스 방법론", "https://ec.europa.eu/eurostat/statistics-explained/index.php?title=Energy_balance_-_new_methodology"),
    "annual_eu": ("Eurostat 연간 에너지밸런스", "https://ec.europa.eu/eurostat/databrowser/view/nrg_bal_c/default/table?lang=en"),
    "annual_eia": ("EIA 국제 에너지 통계", "https://www.eia.gov/international/data/"),
    "eu_monthly": ("Eurostat 월별 가스 수급", "https://ec.europa.eu/eurostat/databrowser/view/nrg_cb_gasm/default/table?lang=en"),
    "eu_lng": ("Eurostat 원산지별 가스 수입", "https://ec.europa.eu/eurostat/databrowser/view/nrg_ti_gasm/default/table?lang=en"),
    "eu_heating": ("Eurostat 가정 난방 최종에너지", "https://ec.europa.eu/eurostat/databrowser/view/nrg_d_hhq/default/table?lang=en"),
    "jodi": ("JODI 월별 가스", "https://www.jodidata.org/gas/database/data-downloads.aspx"),
    "ember": ("Ember 월별 발전량", "https://ember-energy.org/data/monthly-electricity-data/"),
    "nasa": ("NASA POWER 일별 기온", "https://power.larc.nasa.gov/docs/services/api/temporal/daily/"),
    "nmme": ("NOAA NMME 계절예보 보관소", "https://ftp.cpc.ncep.noaa.gov/NMME/archive/"),
    "gcca": ("GCCA 소성로 열 원단위·연료 비중", "https://gccassociation.org/list-of-data-available-on-the-gnr/"),
    "conversion": ("IEA 발열량 환산 방법", "https://iea.blob.core.windows.net/assets/6ccac193-a401-4730-b2c6-394304d06fac/EnergyProjections_Documentation-2023edition.pdf#page=25"),
}
EIA_FLOWS = {"production": "production", "consumption": "demand", "imports": "imports", "exports": "exports"}
EU_FLOWS = {"PPRD": "production", "IMP": "imports", "EXP": "exports", "STK_CHG": "stock_draw",
            "GIC": "demand", "TI_EHG_E": "power_heat", "FC_E": "final_energy", "FC_IND_E": "industry",
            "FC_OTH_HH_E": "households"}
JODI_FLOWS = {"TOTDEMO": "demand", "TOTDEMC": "calculated_demand", "MAINTOT": "power_heat",
              "IMPLNG": "lng_import", "EXPLNG": "lng_export", "IMPPIP": "pipe_import", "EXPPIP": "pipe_export",
              "INDPROD": "production", "OSOURCES": "other_supply", "CLOSTLV": "stock"}


def observation(raw):
    try:
        value = float(raw)
    except (ValueError, TypeError):
        return None
    return value if math.isfinite(value) else None


def eia_annual(stream, fuel):
    codes = {region[1]: key for key, region in REGIONS.items() if region[1]}
    product, ratio = ("coal", COAL_NET) if fuel == "coal" else ("dry natural gas", GAS_NET)
    result = {code: {} for code in codes.values()}
    for row in csv.DictReader(stream):
        code, flow = codes.get(row["FIPSCODE"]), EIA_FLOWS.get(row["ACTIVITY"])
        stamp = row["DATE"][-4:]
        if code and flow and row["PRODUCT"] == product and row["UNIT"] == "TJ" and stamp.isdigit():
            value = observation(row["DATAVALUE_UNROUNDED"])
            if value is not None and value >= 0 and int(stamp) >= 1990:
                put(result[code].setdefault(flow, {}), stamp, value * ratio / 1000)
    return result


def eurostat_series(raw, **selectors):
    dimensions = raw["id"]
    indices = {key: raw["dimension"][key]["category"]["index"] for key in dimensions}
    selections = {key: selectors[key] if key in selectors else next(iter(indices[key]), None)
                  for key in dimensions if key != "time"}
    if any(value not in indices[key] for key, value in selections.items()):
        return {}
    if any(len(indices[key]) > 1 and key not in selectors for key in selections):
        raise ValueError("Missing selector for a Eurostat dimension")
    result = {}
    for period, time_index in indices["time"].items():
        flat = 0
        for key, size in zip(dimensions, raw["size"]):
            pos = time_index if key == "time" else indices[key][selections[key]]
            flat = flat * size + pos
        values = raw["value"]
        raw_value = values.get(str(flat)) if isinstance(values, dict) else values[flat] if flat < len(values) else None
        value = observation(raw_value)
        if value is not None:
            result[period] = value
    return result


def combine_series(*series):
    return {period: sum(rows[period] for rows in series)
            for period in sorted(set.intersection(*(set(rows) for rows in series)))}


def eu_annual(raw, products):
    result = {}
    for source, flow in EU_FLOWS.items():
        numerator = combine_series(*(eurostat_series(raw, siec=product, nrg_bal=source) for product in products))
        if numerator:
            result[flow] = {period: value / 1000 for period, value in numerator.items()}
    return result


def jodi_monthly(path, regions=REGIONS):
    codes = {region[2]: key for key, region in regions.items() if region[2]}
    result = {code: {} for code in codes.values()}
    with zipfile.ZipFile(path) as archive:
        filename = next(name for name in archive.namelist() if name.lower().endswith(".csv"))
        with io.TextIOWrapper(archive.open(filename), encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                code, flow = codes.get(row["REF_AREA"]), JODI_FLOWS.get(row["FLOW_BREAKDOWN"])
                if not code or not flow or row["UNIT_MEASURE"] != "TJ" or row["ENERGY_PRODUCT"] != "NATGAS":
                    continue
                if row["ASSESSMENT_CODE"] in {"1", "2", "3"}:
                    value = observation(row["OBS_VALUE"])
                    if value is not None and value >= 0:
                        raw = row["TIME_PERIOD"]
                        period = raw[:7] if "-" in raw else f"{raw[:4]}-{raw[4:6]}"
                        put(result[code].setdefault(flow, {}), period, value * GAS_NET / 1000)
    return result


def ember_power(path, regions=REGIONS, period_field="Date", include_mix=False):
    result = {code: {} for code in regions}
    names = {"Coal": "coal", "Total generation": "total", "Gas": "gas"}
    if include_mix:
        names.update({"Renewables": "renewables", "Nuclear": "nuclear"})
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            code = "EU27" if row["Area"] == "EU" else row["ISO 3 code"]
            group = names.get(row["Electricity source"])
            if code in result and group:
                value = observation(row["Generation (TWh)"])
                if value is not None and value >= 0:
                    put(result[code].setdefault(group, {}), row[period_field][:7], value * TWH_TO_PJ)
    return result


def refresh_file(cache, name, url, params=None):
    path = cache / name
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".download")
        try:
            for attempt in range(1, 4):
                try:
                    with get(url, params=params, stream=True) as response, temporary.open("wb") as stream:
                        for chunk in response.iter_content(chunk_size=128 * 1024):
                            stream.write(chunk)
                    break
                except (requests.ConnectionError, requests.Timeout, requests.exceptions.ChunkedEncodingError):
                    if attempt == 3:
                        raise
                    time.sleep(10 * attempt)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    return path


def load_inputs(cache, as_of, workers):
    euro_geo = {"geo": "EU27_2020"}
    specs = {
        "eia_coal": (EIA_API + "coal-prod_annual.csv", None),
        "eia_gas": (EIA_API + "naturalgas_annual.csv", None),
        "ember": (EMBER_CSV, None),
        "eu_coal": (EU_API + "nrg_bal_c", {**euro_geo, "siec": "C0000X0350-0370", "unit": "TJ"}),
        "eu_gas": (EU_API + "nrg_bal_c", {**euro_geo, "siec": "G3000", "unit": "TJ"}),
        "eu_hh": (EU_API + "nrg_d_hhq", {**euro_geo, "unit": "TJ"}),
        "eu_monthly": (EU_API + "nrg_cb_gasm", {**euro_geo, "unit": "TJ_GCV"}),
        "eu_lng_partners": (EU_API + "nrg_ti_gasm", {**euro_geo, "unit": "TJ_GCV", "siec": "G3200"}),
        "noaa_sst": ("https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices", None),
    }
    for key, (_, _, _, places) in REGIONS.items():
        for index, (latitude, longitude) in enumerate(places):
            specs[f"weather_{key}_{index}"] = (
                NASA_DAILY, {"parameters": "T2M", "community": "RE", "latitude": latitude, "longitude": longitude,
                             "start": "19900101", "end": as_of.strftime("%Y%m%d"), "format": "JSON"})

    def fetch(item):
        key, (url, params) = item
        return key, refresh_file(cache, key, url, params)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        paths = dict(pool.map(fetch, specs.items()))

    jodi = cache / "jodi"
    if not jodi.exists():
        metadata = get(JODI_META).json()
        file = next(item["filename"] for item in metadata["files"] if item["format"] == "CSV" and not item.get("ignore"))
        jodi = refresh_file(cache, "jodi", f"https://www.jodidata.org/jodi-publisher/gas/{metadata['publicationId']}/{file}")

    def payload(name):
        return json.loads(paths[name].read_text(encoding="utf-8"))

    annual = {}
    for fuel in ("coal", "gas"):
        with paths[f"eia_{fuel}"].open(encoding="utf-8-sig", newline="") as stream:
            annual[fuel] = eia_annual(stream, fuel)
        annual[fuel]["EU27"] = eu_annual(payload("eu_coal" if fuel == "coal" else "eu_gas"),
                                        ["C0000X0350-0370"] if fuel == "coal" else ["G3000"])

    gas = jodi_monthly(jodi)
    raw = payload("eu_monthly")
    eu_map = {"IC_OBS": "demand", "IC_CAL_MG": "calculated_demand", "TI_EHG_MAP": "power_heat",
              "IPRD": "production", "FC_IND": "industry", "FC_OTH": "other", "TOS": "other_supply"}
    gas["EU27"] = {flow: {stamp: value * GAS_NET / 1000 for stamp, value in eurostat_series(raw, nrg_bal=code).items()
                        if value >= 0} for code, flow in eu_map.items()}
    imports = payload("eu_lng_partners")
    reported = eurostat_series(imports, partner="TOTAL")
    internal = [eurostat_series(imports, partner=code) for code in sorted(EU_PARTNERS)]
    gas["EU27"]["lng_import"] = {stamp: max(0, value - sum(rows.get(stamp, 0) for rows in internal)) * GAS_NET / 1000
                                 for stamp, value in reported.items()}

    weather = {}
    for key, (_, _, _, places) in REGIONS.items():
        weather[key] = [payload(f"weather_{key}_{index}")["properties"]["parameter"]["T2M"]
                        for index in range(len(places))]
    household_raw = payload("eu_hh")
    household = {fuel: {year: value / 1000 for year, value in eurostat_series(
        household_raw, siec=product, nrg_bal="FC_OTH_HH_E_SH").items()}
        for fuel, product in {"total": "TOTAL", "gas": "G3000", "solid": "SFF_P1000_S2000"}.items()}
    nino = {}
    for line in paths["noaa_sst"].read_text().splitlines()[1:]:
        if line.strip():
            year, month, *values = line.split()
            anomaly = observation(values[-1])
            if anomaly is not None and abs(anomaly) < 10:
                nino[f"{int(year):04}-{int(month):02}"] = anomaly
    extras = {}
    try:
        ppac = ppac_gas(cache, as_of)
    except (requests.RequestException, ValueError) as error:
        print(f"PPAC skipped: {error}")
        ppac = None
    if ppac and gas.get("IND"):
        meta = {}
        for flow in ("demand", "lng_import"):
            if gas["IND"].get(flow) and ppac.get(flow):
                gas["IND"][flow], meta[flow] = extend_with(gas["IND"][flow], ppac[flow])
        extras["IND"] = {"source": "ppac", "flows": meta}
    extras["long_power"] = long_power(cache)
    return annual, gas, ember_power(paths["ember"]), weather, household, nino, extras


# Thermal coal (non-metallurgical) as reported, used only to turn PJ of power-plant coal into tonnes.
EU_POWER_COAL = ("TI_EHG_MAPE_E", "TI_EHG_MAPCHP_E")


def coal_heat_contents(cache):
    """Net GJ per tonne of power-plant coal, from each market's own reported tonnes and energy.

    EIA gives country consumption in both 1000 t and TJ (gross); metallurgical coal is taken out
    because it does not reach power plants. Eurostat gives EU-27 main-activity power and CHP input
    in thousand tonnes and TJ (net). The latest year with both is used."""
    codes = {region[1]: key for key, region in REGIONS.items() if region[1]}
    rows = {}
    with (cache / "eia_coal").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            code = codes.get(row["FIPSCODE"])
            if (code and row["ACTIVITY"] == "consumption" and row["UNIT"] in ("TJ", "MT")
                    and row["PRODUCT"] in ("coal", "metallurgical coal")):
                value = observation(row["DATAVALUE_UNROUNDED"])
                if value is not None:
                    rows[(code, row["DATE"][-4:], row["PRODUCT"], row["UNIT"])] = value
    result = {}
    for code in codes.values():
        years = sorted({year for key, year, *_ in rows if key == code}, reverse=True)
        for year in years:
            parts = [rows.get((code, year, product, unit)) for product in ("coal", "metallurgical coal") for unit in ("TJ", "MT")]
            if None in parts or parts[1] - parts[3] <= 0:
                continue
            gross = (parts[0] - parts[2]) / (parts[1] - parts[3])
            if 8 < gross < 32:
                result[code] = {"gj_per_t": gross * COAL_NET, "year": year, "basis": "eia"}
                break
    params = {"geo": "EU27_2020", "siec": "C0000X0350-0370"}
    tonnes = json.loads(refresh_file(cache, "eu_power_coal_t", EU_API + "nrg_cb_sff", {**params, "unit": "THS_T"}).read_text())
    energy = json.loads(refresh_file(cache, "eu_power_coal_tj", EU_API + "nrg_bal_c", {**params, "unit": "TJ"}).read_text())
    mass = combine_series(*(eurostat_series(tonnes, nrg_bal=flow) for flow in EU_POWER_COAL))
    heat = combine_series(*(eurostat_series(energy, nrg_bal=flow) for flow in EU_POWER_COAL))
    common = sorted(mass.keys() & heat.keys(), reverse=True)
    for year in common:
        if mass[year] > 0 and 5 < heat[year] / mass[year] < 32:
            result["EU27"] = {"gj_per_t": heat[year] / mass[year], "year": year, "basis": "eurostat"}
            break
    return result


STEO_WORKBOOK = "https://www.eia.gov/outlooks/steo/xls/STEO_m.xlsx"
STEO_PAGE = "https://www.eia.gov/outlooks/steo/"
STEO_SERIES = {"gas_bcfd": ("5atab", "NGTCPUS"), "lng_export_bcfd": ("5atab", "NGEXPUS_LNG"),
               "lng_import_bcfd": ("5atab", "NGIMPUS_LNG"), "power_coal_mmst": ("6tab", "CLEPCON_TON")}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def steo_outlook(cache):
    """EIA Short-Term Energy Outlook monthly table: US gas consumption and LNG trade (bcf/d)
    and electric-power coal consumption (million short tons per month), with its release date."""
    from openpyxl import load_workbook

    book = load_workbook(refresh_file(cache, "steo_m.xlsx", STEO_WORKBOOK), read_only=True, data_only=True)
    released = None
    for row in book["Dates"].iter_rows(values_only=True):
        if row and str(row[0] or "").startswith("Modeling and analysis completion") and hasattr(row[3], "date"):
            released = row[3].date().isoformat()
    result = {"released": released, "series": {}}
    sheets = {}
    for key, (sheet, code) in STEO_SERIES.items():
        if sheet not in sheets:
            sheets[sheet] = list(book[sheet].iter_rows(values_only=True))
        rows = sheets[sheet]
        header = next(index for index, row in enumerate(rows) if row and row[2] in MONTHS)
        columns, year = {}, None
        for index, (stamp, month) in enumerate(zip(rows[header - 1], rows[header])):
            if isinstance(stamp, (int, float)) and stamp:
                year = int(stamp)
            if year and month in MONTHS:
                columns[index] = f"{year:04}-{MONTHS.index(month) + 1:02}"
        line = next((row for row in rows if row and str(row[0] or "").strip() == code), None)
        if line is None:
            raise ValueError(f"STEO series {code} missing from {sheet}")
        result["series"][key] = {period: float(line[index]) for index, period in columns.items()
                                 if isinstance(line[index], (int, float))}
    return result


def ppac_gas(cache, as_of):
    """India's monthly gas consumption and LNG imports (MMSCM) from PPAC, fiscal years April-March
    from 2021-22. Each year is cached; the current and previous years are refetched."""
    import re
    months = ("april", "may", "june", "july", "august", "september", "october", "november", "december",
              "january", "february", "march")
    first = 2021
    last = as_of.year if as_of.month >= 4 else as_of.year - 1
    result = {flow: {} for flow in PPAC_ROWS.values()}
    for year in range(first, last + 1):
        fiscal = f"{year}-{year + 1}"
        path = cache / f"ppac_{fiscal}.json"
        if not path.exists() or year >= last - 1:
            cache.mkdir(parents=True, exist_ok=True)
            response = requests.post(PPAC_GAS, data={"financialYear": fiscal, "reportBy": 4, "pageId": 138},
                                     headers={"X-Requested-With": "XMLHttpRequest", "User-Agent": "Mozilla/5.0"},
                                     timeout=60)
            response.raise_for_status()
            path.write_text(response.text, encoding="utf-8")
        rows = json.loads(path.read_text(encoding="utf-8")).get("result") or {}
        for row in (rows.values() if isinstance(rows, dict) else rows):
            title = re.sub(r"<[^>]+>", "", row.get("title", "")).strip()
            flow = next((value for key, value in PPAC_ROWS.items() if title.startswith(key)), None)
            if not flow:
                continue
            for index, month in enumerate(months):
                value = observation(row.get(month))
                if value is not None and value > 0:
                    calendar_year = year if index < 9 else year + 1
                    result[flow][f"{calendar_year}-{(index + 3) % 12 + 1:02}"] = value
    return result


def extend_with(series, extra, minimum=12):
    """Append months of `extra` after the end of `series`, scaled by the median ratio over the
    months both report (unit conversion learnt from the overlap, not assumed)."""
    overlap = sorted(set(series) & set(extra))
    if len(overlap) < minimum:
        return series, None
    ratios = sorted(series[period] / extra[period] for period in overlap if extra[period] > 0)
    ratio = ratios[len(ratios) // 2]
    end = max(series)
    added = {period: value * ratio for period, value in extra.items() if period > end}
    return {**series, **added}, {"ratio": ratio, "overlap": len(overlap), "from": min(added) if added else None,
                                 "through": max(added) if added else None}




INDIA_MONTHLY = "https://robbieandrew.github.io/india/data/India_monthly_data.csv"
EPPO_PAGE = "https://www.eppo.go.th/data-energy-statistic/energy-statistic/electric-energy-stat/%e0%b9%84%e0%b8%9f%e0%b8%9f%e0%b9%89%e0%b8%b2-2/"
EPPO_TABLES = ("T05_02_02-1", "T05_02_02")  # monthly generation by fuel: 1986 onward, and the latest years
EPPO_MONTHS = ("JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC")
FRESH_SECONDS = 20 * 3600


def fresh_download(cache, name, url):
    path = cache / name
    if not path.exists() or time.time() - path.stat().st_mtime > FRESH_SECONDS:
        cache.mkdir(parents=True, exist_ok=True)
        response = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=120)
        response.raise_for_status()
        path.write_bytes(response.content)
    return path


def india_monthly(cache):
    """Grid-India monthly energy met (GWh, from 2012-04) and CEA coal consumed at all utility
    power stations (million tonnes, from 2014-04)."""
    rows = csv.DictReader(fresh_download(cache, "india_monthly.csv", INDIA_MONTHLY).open(encoding="utf-8"))
    total, coal = {}, {}
    for row in rows:
        period = f"{row['yyyymm'][:4]}-{row['yyyymm'][4:6]}"
        demand, burn = observation(row.get("ELY.GEN.POS.DEM")), observation(row.get("COL.HRD.CON.PWR.ALL"))
        if demand and demand > 0:
            total[period] = demand / 1000 * TWH_TO_PJ
        if burn and burn > 0:
            coal[period] = burn
    return {"total": total, "coal_mt": coal}


def eppo_generation(cache):
    """Thailand's monthly total generation (GWh -> PJ), EGAT system, from EPPO table 5.2-2."""
    import re
    import xlrd
    page = fresh_download(cache, "eppo_electricity.html", EPPO_PAGE).read_text(encoding="utf-8", errors="ignore")
    total = {}
    for table in EPPO_TABLES:
        links = re.findall(r'href="(https?://[^"]*/%s\.xls)"' % re.escape(table), page)
        if not links:
            raise ValueError(f"EPPO table {table} not linked")
        sheet = xlrd.open_workbook(fresh_download(cache, f"eppo_{table}.xls", links[-1])).sheet_by_index(0)
        year, percent = None, False
        for index in range(sheet.nrows):
            cells = [cell.value for cell in sheet.row(index)]
            text = [str(value).strip().upper() for value in cells]
            if any("PERCENT" in value or value == "%" for value in text):
                percent = True
            label = next((value for value in text[:2] if value), "")
            if re.fullmatch(r"(19|20)\d\d(\.0)?", text[0]):
                year, percent = int(float(text[0])), False
            month = next((EPPO_MONTHS.index(value[:3]) + 1 for value in text[:2] if value[:3] in EPPO_MONTHS), None)
            if year is None or month is None or percent:
                continue
            value = observation(cells[-1])
            if value and value > 100 and value != 100.0:
                total[f"{year}-{month:02}"] = value / 1000 * TWH_TO_PJ
    return {"total": total}


def long_power(cache):
    """National monthly series longer than Ember's, for markets whose Ember monthly mix starts
    2017-2019: they lengthen the weather replay; India's CEA coal burn calibrates coal tonnes."""
    result = {}
    for code, loader in (("IND", india_monthly), ("THA", eppo_generation)):
        try:
            result[code] = loader(cache)
        except (requests.RequestException, ValueError, OSError) as error:
            print(f"{code} long power series skipped: {error}")
    return result


def splice(primary, secondary, minimum=24):
    """`primary` with the months it lacks filled from `secondary`, scaled by the median ratio
    over the months both report."""
    overlap = sorted(set(primary) & set(secondary))
    if len(overlap) < minimum:
        return primary, None
    ratios = sorted(primary[period] / secondary[period] for period in overlap if secondary[period] > 0)
    ratio = ratios[len(ratios) // 2]
    added = {period: value * ratio for period, value in secondary.items() if period not in primary}
    return {**primary, **added}, {"ratio": round(ratio, 4), "overlap": len(overlap),
                                  "from": min({**primary, **added}), "added": len(added)}

