"""Official monthly output from Eurostat and the Norwegian Offshore Directorate, and Norwegian and Dutch wellbore counts.

Every series keeps its own definition and unit. Nothing is converted, summed or joined to the EIA series.
"""
from collections import Counter
import csv
from datetime import date
from hashlib import sha256
import json
import math
import re

from regional import EUROPE

FOLDER = "energy_production/europe_domestic"
SCHEMA = "domestic-production-v1"
API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
TABLES = {
    "oil": ("nrg_cb_oilm", "siec=O4100_TOT&unit=THS_T"),
    "gas": ("nrg_cb_gasm", "siec=G3000&unit=MIO_M3"),
    "sff": ("nrg_cb_sffm", "siec=C0100&siec=C0200&unit=THS_T"),
}
# Eurostat code -> series key, commodity, basis, unit
SERIES = {
    "O4100_TOT": ("eu_crude", "oil", "Crude oil / Indigenous production", "Thousand tonnes"),
    "G3000": ("eu_gas", "gas", "Natural gas / Indigenous production", "Million cubic metres"),
    "C0100": ("eu_hard_coal", "coal", "Hard coal / Indigenous production", "Thousand tonnes"),
    "C0200": ("eu_brown_coal", "coal", "Brown coal / Indigenous production", "Thousand tonnes"),
}
# Reuse is free for EU, EFTA, acceding and candidate countries. Data for other countries may only be reused
# non-commercially, so the United Kingdom and Kosovo stay out.
GEO = {"BE": "BEL", "BG": "BGR", "CZ": "CZE", "DK": "DNK", "DE": "DEU", "EE": "EST", "IE": "IRL", "EL": "GRC", "ES": "ESP",
       "FR": "FRA", "HR": "HRV", "IT": "ITA", "CY": "CYP", "LV": "LVA", "LT": "LTU", "LU": "LUX", "HU": "HUN", "MT": "MLT",
       "NL": "NLD", "AT": "AUT", "PL": "POL", "PT": "PRT", "RO": "ROU", "SI": "SVN", "SK": "SVK", "FI": "FIN", "SE": "SWE",
       "IS": "ISL", "NO": "NOR", "BA": "BIH", "ME": "MNE", "MK": "MKD", "AL": "ALB", "RS": "SRB", "TR": "TUR"}
SKIPPED = {"EU27_2020", "EA21", "UK", "XK", "MD", "GE", "UA"}
FLAG_KO = {"p": "잠정치", "e": "추정치", "b": "시계열 단절", "n": "유의하지 않은 값"}

REPORT = "https://factpages.sodir.no/public?/Factpages/external/tableview/"
QUERY = ("&rs:Command=Render&rc:Toolbar=false&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false")
SODIR = {"monthly": "field_production_totalt_NCS_month__DisplayAllRows", "exploration": "wellbore_exploration_all",
         "development": "wellbore_development_all", "other": "wellbore_other_all"}
# Column -> series key, commodity, basis, unit
NCS = {
    "prfPrdOilNetMillSm3": ("no_oil", "oil", "Norwegian continental shelf / net saleable oil", "million Sm3"),
    "prfPrdGasNetBillSm3": ("no_gas", "gas", "Norwegian continental shelf / net saleable gas", "billion Sm3"),
    "prfPrdNGLNetMillSm3": ("no_ngl", "oil", "Norwegian continental shelf / net saleable NGL", "million Sm3"),
    "prfPrdCondensateNetMillSm3": ("no_condensate", "oil", "Norwegian continental shelf / net saleable condensate", "million Sm3"),
}
NOT_DRILLED = "WILL NEVER BE DRILLED"
BOREHOLES = ("https://www.gdngeoservices.nl/geoserver/nlog/ows?service=WFS&version=2.0.0&request=GetFeature"
             "&typeName=nlog:gdw_ng_wll_all_utm&outputFormat=csv")

DOWNLOADS = {**{f"eurostat_{k}.json": f"{API}{code}?format=JSON&lang=EN&nrg_bal=IPRD&{query}&sinceTimePeriod=2000-01"
                for k, (code, query) in TABLES.items()},
             **{f"sodir_{k}.csv": REPORT + name + QUERY for k, name in SODIR.items()},
             "nlog_boreholes.csv": BOREHOLES}


def receipt(folder, name, **extra):
    raw = (folder / name).read_bytes()
    return dict(extra, url=DOWNLOADS[name], bytes=len(raw), sha256=sha256(raw).hexdigest(), collected=date.today().isoformat())


def eurostat_source(folder, key, doc):
    code = TABLES[key][0]
    return receipt(folder, f"eurostat_{key}.json", dataset=f"Eurostat {code}", updated=doc["updated"],
                   dataset_url=f"https://ec.europa.eu/eurostat/databrowser/view/{code}/default/table",
                   license="Eurostat reuse policy, source acknowledged",
                   license_url="https://ec.europa.eu/eurostat/help/copyright-notice")


def following(month):
    year, m = map(int, month.split("-"))
    return f"{year + m // 12}-{m % 12 + 1:02}"


def area(values):
    """Published months as one run. A month that the source leaves out is null, never zero."""
    months, run = sorted(values), []
    month = months[0]
    while month <= months[-1]:
        run.append(values.get(month))
        month = following(month)
    return dict(start=months[0], values=run)


def flag_note(flags):
    by = {}
    for month, letters in sorted(flags.items()):
        for c in letters:
            by.setdefault(c, []).append(month)
    parts = []
    for c, months in by.items():
        span = months[0] if len(months) == 1 else f"{months[0]}~{months[-1]} 중 {len(months)}개월"
        parts.append(f"{FLAG_KO[c]} {span}")
    return "출처 표시: " + ", ".join(parts) + "." if parts else None


def eurostat(folder):
    countries = {}
    for key, (code, _) in TABLES.items():
        doc = json.loads((folder / f"eurostat_{key}.json").read_bytes())
        dims, sizes = doc["id"], dict(zip(doc["id"], doc["size"]))
        index = {d: sorted(doc["dimension"][d]["category"]["index"], key=doc["dimension"][d]["category"]["index"].get) for d in dims}
        if (dims != ["freq", "nrg_bal", "siec", "unit", "geo", "time"] or index["freq"] != ["M"] or index["nrg_bal"] != ["IPRD"]
                or sizes["unit"] != 1 or set(index["geo"]) - GEO.keys() - SKIPPED):
            raise ValueError(("Review Eurostat table", code))
        unit = doc["dimension"]["unit"]["category"]["label"][index["unit"][0]]
        source, status = eurostat_source(folder, key, doc), doc.get("status", {})
        cells = {int(k): v for k, v in doc["value"].items()}
        for i, siec in enumerate(index["siec"]):
            name, commodity, basis, expected = SERIES[siec]
            if unit != expected:
                raise ValueError(("Eurostat unit", code, unit))
            for j, geo in enumerate(index["geo"]):
                if geo in SKIPPED:
                    continue
                values, flags, withheld = {}, {}, []
                for k, month in enumerate(index["time"]):
                    n = (i * sizes["geo"] + j) * sizes["time"] + k
                    flag, value = status.get(str(n), ""), cells.get(n)
                    if value is None:
                        # Confidential months are listed. "m" is a value that cannot exist.
                        if "|C" in flag:
                            withheld.append(month)
                        continue
                    if not re.fullmatch(r"20\d\d-\d\d", month) or not math.isfinite(value) or value < 0 or set(flag) - FLAG_KO.keys():
                        raise ValueError(("Eurostat observation", code, geo, month, value, flag))
                    values[month] = value
                    if flag:
                        flags[month] = flag
                if not values:
                    continue
                item = dict(key=name, commodity=commodity, basis=basis, unit=unit, frequency="M", source=code, national="Total",
                            areas=dict(Total=area(values)))
                if withheld:
                    item["withheld"] = dict(Total=withheld)
                if flags:
                    item.update(flags=flags, note_ko=flag_note(flags))
                entry = countries.setdefault(GEO[geo], dict(schema=SCHEMA, iso3=GEO[geo], sources={}, series=[]))
                entry["sources"][code] = source
                entry["series"].append(item)
    return countries


def norway(folder):
    series = {column: {} for column in NCS}
    for row in csv.DictReader((folder / "sodir_monthly.csv").read_text(encoding="utf-8-sig").splitlines()):
        if not row["prfYear"]:
            continue
        month = f"{int(row['prfYear'])}-{int(row['prfMonth']):02}"
        if month < "2000-01":
            continue
        for column in NCS:
            value = float(row[column])
            if month in series[column] or not math.isfinite(value) or value < 0:
                raise ValueError(("Sodir month", column, month))
            series[column][month] = value
    source = receipt(folder, "sodir_monthly.csv", dataset="Norwegian Offshore Directorate FactPages, total NCS monthly",
                     dataset_url="https://factpages.sodir.no/en/field/TableView/Production/Saleable/TotalNcsMonth",
                     license="NLOD", license_url="https://data.norge.no/nlod/en",
                     attribution="Contains data under the Norwegian licence for Open Government data (NLOD) distributed by "
                                 "the Norwegian Offshore Directorate")
    return source, [dict(key=key, commodity=commodity, basis=basis, unit=unit, frequency="M", source="sodir",
                         national="Total", areas=dict(Total=area(series[column])))
                    for column, (key, commodity, basis, unit) in NCS.items()]


def production(folder):
    countries = eurostat(folder)
    source, series = norway(folder)
    countries["NOR"]["sources"]["sodir"] = source
    countries["NOR"]["series"] += series
    return {f"{FOLDER}/{iso}.json": doc for iso, doc in sorted(countries.items())}


def keep_receipts(new, old):
    """An unchanged original keeps its first collection date. Published months may not disappear."""
    for key, info in old["sources"].items():
        if new["sources"].get(key, {}).get("sha256") == info["sha256"]:
            new["sources"][key] = info
    now = {s["key"]: s["areas"]["Total"] for s in new["series"]}
    for s in old["series"]:
        was, item = s["areas"]["Total"], now.get(s["key"])
        end = lambda a: int(a["start"][:4]) * 12 + int(a["start"][5:]) + len(a["values"])
        if item is None or item["start"] > was["start"] or end(item) < end(was):
            raise ValueError(("Published months disappeared", new["iso3"], s["key"]))


def boreholes(folder):
    """Dutch register. Salt, geothermal, coal and other holes share the list, so only hydrocarbon holes are counted."""
    rows = list(csv.DictReader((folder / "nlog_boreholes.csv").read_text(encoding="utf-8-sig").splitlines()))
    # Old coal shafts in the list have no UWI. Every row has its own borehole code.
    codes = {r["BOREHOLE_CODE"] for r in rows}
    if len(codes) != len(rows) or "" in codes or not all(r["BOREHOLE_TYPE_DESCRIPTION"] for r in rows):
        raise ValueError("NLOG borehole identity")
    oil_gas = [r for r in rows if "hydrocarbon" in r["BOREHOLE_TYPE_DESCRIPTION"]]
    tally = lambda items, column: dict(sorted(Counter(r[column] or "not stated" for r in items).items()))
    status, place = tally(oil_gas, "STATUS"), tally(oil_gas, "ON_OFFSHORE_DESCRIPTION")
    return dict(
        source="NLOG, TNO Geological Survey of the Netherlands", license="NLOG disclaimer, source acknowledged",
        license_url="https://www.nlog.nl/en/disclaimer", inputs=dict(boreholes=receipt(folder, "nlog_boreholes.csv")),
        counts=dict(rows=len(rows), type_raw=tally(rows, "BOREHOLE_TYPE_DESCRIPTION"), status_raw=status, setting_raw=place,
                    form_raw=tally(oil_gas, "BOREHOLE_OR_SIDETRACK_DESCRIPTION")),
        count=len(oil_gas), label_ko="네덜란드 석유·가스 시추공 등록부(NLOG) 요약",
        note_ko=f"육상 {place['On-shore']:,}개, 해상 {place['Off-shore']:,}개입니다. 출처 표기 상태가 생산·주입인 것은 "
                f"{status['Producing/Injecting']:,}개입니다. 곁가지 시추공도 따로 세며 암염·지열·석탄 등 다른 목적의 시추공은 뺐습니다. "
                "개수만 싣고 지도에는 표시하지 않습니다")


def wellbores(folder):
    """Counts only. A wellbore is not a well: each sidetrack has its own row."""
    counts, inputs = {}, {}
    for kind in ("exploration", "development", "other"):
        name = f"sodir_{kind}.csv"
        rows = list(csv.DictReader((folder / name).read_text(encoding="utf-8-sig").splitlines()))
        ids = [r["wlbNpdidWellbore"] for r in rows]
        if len(set(ids)) != len(ids) or not all(ids):
            raise ValueError(("Wellbore identity", kind))
        # Shallow soil and scientific holes have no status column.
        status = Counter(r["wlbStatus"] or "not stated" for r in rows) if kind != "other" else None
        planned = status.pop(NOT_DRILLED, 0) if status else 0
        counts[kind] = dict(rows=len(rows), never_drilled=planned, listed=len(rows) - planned)
        if status:
            counts[kind]["status_raw"] = dict(sorted(status.items()))
        inputs[kind] = receipt(folder, name)
    dev = counts["development"]["status_raw"]
    listed = {k: v["listed"] for k, v in counts.items()}
    return dict(NLD=boreholes(folder), NOR=dict(
        source="Norwegian Offshore Directorate FactPages", license="NLOD", license_url="https://data.norge.no/nlod/en",
        inputs=inputs, counts=counts, count=listed["exploration"] + listed["development"],
        label_ko="노르웨이 대륙붕 시추공 등록부(Sodir) 요약",
        note_ko=f"탐사 {listed['exploration']:,}개, 개발 {listed['development']:,}개입니다. 개발 시추공 가운데 출처 표기 상태가 생산인 것은 "
                f"{dev['PRODUCING']:,}개, 주입은 {dev['INJECTING']:,}개입니다. 곁가지 시추공도 따로 세며, 개수만 싣고 지도에는 표시하지 않습니다"))


def validate(files):
    countries = {p.rsplit("/", 1)[1][:-5]: doc for p, doc in files.items()}
    if not set(countries) <= set(EUROPE) or {"GBR", "XKX"} & countries.keys() or "NOR" not in countries:
        raise ValueError("Official monthly countries")
    known = {v[0]: v[1:] for v in (*SERIES.values(), *NCS.values())}
    for iso, doc in countries.items():
        keys = [s["key"] for s in doc["series"]]
        if doc["schema"] != SCHEMA or doc["iso3"] != iso or len(set(keys)) != len(keys) or not keys:
            raise ValueError(("Official monthly file", iso))
        for s in doc["series"]:
            item = s["areas"]["Total"]
            if (known[s["key"]] != (s["commodity"], s["basis"], s["unit"]) or s["source"] not in doc["sources"]
                    or s["key"].startswith("no_") and iso != "NOR" or item["values"][0] is None or item["values"][-1] is None
                    or any(v is not None and (not math.isfinite(v) or v < 0) for v in item["values"])):
                raise ValueError(("Official monthly series", iso, s["key"]))
        for info in doc["sources"].values():
            if not re.fullmatch("[0-9a-f]{64}", info["sha256"]) or not info["license_url"].startswith("https://"):
                raise ValueError(("Official monthly source", iso))
