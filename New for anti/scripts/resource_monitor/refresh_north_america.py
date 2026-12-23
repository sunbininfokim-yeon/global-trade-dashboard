"""Stage domestic series of the United States, Canada and Mexico and United States port cargo. No publication.

These files stay apart from the EIA international series. Volumes, energy content, wet and dry gas and short and metric
tons are published as the source states them. Nothing is converted, summed across definitions or filled in.
"""
import argparse
import csv
from collections import defaultdict
from datetime import date
from hashlib import sha256
from io import BytesIO, TextIOWrapper
import json
import math
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from openpyxl import load_workbook

from africa_monthly import liquids, outlook
from fetch_gem import DATA, SOURCES, public_file, verify

HERE = Path(__file__).resolve().parent
ROOT = DATA.parent
PINS = HERE / "north_america_inputs.json"
PORTS = json.loads((HERE / "north_america_ports.json").read_text())
INTL = Path("energy_production/north_america_monthly_v1.json")
DOMESTIC = {iso: Path(f"energy_production/{iso.lower()}_domestic_v1.json") for iso in ("USA", "CAN", "MEX")}
CARGO = Path("resource_monitor/port_cargo.json")
START = "2000-01"
EIA_TERMS = dict(license="U.S. Government public domain", license_url="https://www.eia.gov/about/copyrights_reuse.php")
STATCAN = dict(license="Statistics Canada Open Licence", license_url="https://www.statcan.gc.ca/en/reference/licence")
INEGI = dict(license="Términos de Libre Uso de la Información del INEGI", license_url="https://www.inegi.org.mx/inegi/terminos.html")


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()


def read(path):
    return json.loads(path.read_bytes())


def number(raw):
    value = float(raw)
    if not math.isfinite(value) or value < 0:
        raise ValueError(raw)
    return int(value) if value.is_integer() else value


def index(period):
    return int(period[:4]) * 12 + int(period[5:7]) - 1 if "-" in period else int(period)


def dense(values):
    """Start period and a list. A period the source leaves out is null, never zero."""
    keys = sorted(values, key=index)
    first, last = index(keys[0]), index(keys[-1])
    by = {index(k): v for k, v in values.items()}
    return dict(start=keys[0], values=[by.get(i) for i in range(first, last + 1)])


def series(key, commodity, basis, unit, source, areas, *, frequency="M", national=None, withheld=None, note=None):
    if not areas or national and national not in areas:
        raise ValueError(("Missing area", key))
    result = dict(key=key, commodity=commodity, basis=basis, unit=unit, frequency=frequency, source=source,
                  national=national, areas={k: dense(v) for k, v in sorted(areas.items()) if v})
    if withheld:
        # Suppressed by the statistics office. The value exists and is not zero.
        result["withheld"] = {k: sorted(v) for k, v in sorted(withheld.items()) if v}
    if note:
        result["note"] = note
    return result


def bulk(folder, name, wanted):
    """EIA bulk records whose series_id is requested. Each must exist."""
    found = {}
    with ZipFile(folder / (name + ".zip")) as z, z.open(name + ".txt") as stream:
        for line in stream:
            if line[:14] != b'{"series_id":"':
                continue
            uid = line[14:line.index(b'"', 14)].decode()
            if uid in wanted:
                row = json.loads(line)
                # The Monthly Energy Review file has neither field.
                if row.get("copyright", "None") != "None" or not re.search("EIA|Energy Information", row.get("source", "EIA")):
                    raise ValueError(("Review EIA record", uid))
                found[uid] = row
    if found.keys() != set(wanted):
        raise ValueError(("Missing EIA series", set(wanted) - found.keys()))
    return found


def eia_values(row, unit, frequency, hidden=None):
    if row["f"] != frequency or row["units"] != unit:
        raise ValueError((row["series_id"], row["units"]))
    result = {}
    for stamp, value in row["data"]:
        period = stamp[:4] + "-" + stamp[4:] if frequency == "M" else stamp
        if value is None or stamp < "2000":
            continue
        if value == "W" and hidden is not None:
            hidden.append(period)
            continue
        if period in result:
            raise ValueError((row["series_id"], stamp))
        result[period] = number(value)
    return result


STATES = dict(AL="Alabama", AK="Alaska", AZ="Arizona", AR="Arkansas", CA="California", CO="Colorado", FL="Florida", ID="Idaho", IL="Illinois",
              IN="Indiana", KS="Kansas", KY="Kentucky", LA="Louisiana", MD="Maryland", MI="Michigan", MS="Mississippi", MO="Missouri",
              MT="Montana", NE="Nebraska", NV="Nevada", NM="New Mexico", NY="New York", ND="North Dakota", OH="Ohio", OK="Oklahoma",
              OR="Oregon", PA="Pennsylvania", SD="South Dakota", TN="Tennessee", TX="Texas", UT="Utah", VA="Virginia", WA="Washington",
              WV="West Virginia", WY="Wyoming")
US = "United States"
GULF, PACIFIC = "Federal Offshore Gulf of America", "Federal Offshore Pacific"


def oil_ids():
    odd = {"ID": "PET.M_EPC0_FPF_SID_MBBLD.M", "MI": "PET.MCRFP_SMI_2.M"}
    skip = {"MD", "OR", "WA"}  # EIA has no crude series for them.
    ids = {odd.get(k, f"PET.MCRFP{k}2.M"): v for k, v in STATES.items() if k not in skip}
    return {**ids, "PET.MCRFPUS2.M": US, "PET.MCRFP3FM2.M": GULF, "PET.MCRFP5F2.M": PACIFIC}


def gas_ids():
    ids = {f"NG.N9050{k}2.M": v for k, v in STATES.items() if k not in ("ID", "WA")}
    return {**ids, "NG.NGM_EPG0_VGM_SID_MMCF.M": "Idaho", "NG.N9050US2.M": US, "NG.N9050FX2.M": GULF}


def usa(folder, sources):
    oil, gas = oil_ids(), gas_ids()
    pet = bulk(folder, "PET", oil)
    ng = bulk(folder, "NG", {**gas, "NG.N9070US2.M": US})
    coal = {f"COAL.PRODUCTION.TOT-{k}-TOT.A": v for k, v in STATES.items() if k not in ("CA", "FL", "ID", "MI", "NE", "NV", "NY", "OR", "SD")}
    coal = {**coal, "COAL.PRODUCTION.TOT-US-TOT.A": US}
    mines = bulk(folder, "COAL", coal)
    total = bulk(folder, "TOTAL", ["TOTAL.CLPRPUS.M", "TOTAL.URPRPUS.A"])
    for ids, rows, label in ((oil, pet, "Field Production of Crude Oil"), (gas, ng, "Production"), (coal, mines, "coal mine production")):
        for uid, area in ids.items():
            name = rows[uid]["name"].replace("--", " ")
            first = "U.S." if area == US and rows is not mines else area
            if area == PACIFIC:
                first = "Federal Offshore PADD 5"
            if first not in name or label not in name:
                raise ValueError(("Review EIA label", uid, name))
    hidden = []
    uranium = eia_values(total["TOTAL.URPRPUS.A"], "Million Pounds Uranium Oxide", "A", hidden)
    out = [
        series("oil_state", "oil", "Field production of crude oil", "thousand barrels per day", "eia_pet",
               {a: eia_values(pet[u], "Thousand Barrels per Day", "M") for u, a in oil.items()}, national=US),
        series("gas_dry", "gas", "Dry natural gas production", "million cubic feet", "eia_ng",
               {US: eia_values(ng["NG.N9070US2.M"], "Million Cubic Feet", "M")}, national=US),
        series("gas_marketed", "gas", "Marketed production (wet, includes natural gas liquids)", "million cubic feet", "eia_ng",
               {a: eia_values(ng[u], "Million Cubic Feet", "M") for u, a in gas.items()}, national=US,
               note="EIA stopped separate monthly values for small producing states. Their gaps are not zero."),
        series("coal_month", "coal", "Coal production", "thousand short tons", "eia_total",
               {US: eia_values(total["TOTAL.CLPRPUS.M"], "Thousand Short Tons", "M")}, national=US,
               note="The latest months are EIA estimates until the mine survey replaces them."),
        series("coal_state", "coal", "Coal mine production, all coal", "short tons", "eia_coal",
               {a: eia_values(mines[u], "short tons", "A") for u, a in coal.items()}, frequency="A", national=US),
        series("uranium", "uranium_ore", "Domestic uranium concentrate production (U3O8)", "million pounds U3O8", "eia_total",
               {US: uranium}, frequency="A", national=US, withheld={US: hidden}),
    ]
    return dict(schema="domestic-production-v1", iso3="USA", sources=sources, series=out, coal_mines=coal_mines(folder))


MINES = ("Year", "MSHA ID", "Mine Name", "Mine State", "Mine County", "Mine Status", "Mine Type", "Company Type", "Operation Type",
         "Operating Company", "Operating Company Address", "Union Code", "Coal Supply Region", "Production (short tons)",
         "Average Employees", "Labor Hours")


def coal_mines(folder):
    """The published mine list. It has no coordinates, so no mine is placed on the map or joined to a GEM point."""
    rows = list(load_workbook(folder / "coalpublic2025.xlsx", read_only=True, data_only=True).worksheets[0].values)
    if rows[3] != MINES:
        raise ValueError("Review EIA mine columns")
    result, seen = [], set()
    for n, r in enumerate(rows[4:], 5):
        if r[1] is None:
            continue
        if r[0] != 2025 or type(r[13]) is not int or r[13] < 0:
            raise ValueError(("EIA mine row", n))
        if r[13]:  # A site can also have a preparation plant row without output.
            if r[1] in seen:
                raise ValueError(("Repeated mine output", n))
            seen.add(r[1])
            result.append([str(r[1]).zfill(7), r[2], r[3], r[4], r[6], r[9], r[13], n])
    result.sort(key=lambda r: (-r[6], r[0]))
    return dict(year=2025, source="eia_mines", unit="short tons", producing=len(result),
                columns=["msha_id", "name", "state", "county", "type", "operator", "production", "row"], rows=result)


def statcan(folder, table):
    with ZipFile(folder / (table + ".zip")) as z, z.open(table + ".csv") as stream:
        yield from csv.DictReader(TextIOWrapper(stream, encoding="utf-8-sig"))


def canada(folder, sources):
    crude = {"Crude oil production": ("oil_total", True), "Light and medium crude oil": ("oil_light", False), "Heavy crude oil": ("oil_heavy", False),
             "Non-upgraded production of crude bitumen": ("oil_bitumen", False), "Synthetic crude oil production": ("oil_synthetic", False),
             "Condensate": ("oil_condensate", False), "Pentanes plus": ("oil_pentanes", False)}
    # Atlantic provinces is a regional subtotal of provinces that the table also lists.
    tables = [("25100063", "Supply and disposition", crude, dict(UOM="Cubic metres", SCALAR_FACTOR="units"), "oil", "cubic metres"),
              ("25100055", "Supply and disposition", {"Marketable production": ("gas_marketable", True)},
               dict(UOM="Cubic metres", SCALAR_FACTOR="thousands"), "gas", "thousand cubic metres"),
              ("25100046", "Coal types and uses", {"Total all coal types and uses": ("coal_total", True)},
               {"UOM": "Tonnes", "SCALAR_FACTOR": "thousands", "Coal volume": "Production"}, "coal", "thousand tonnes")]
    out = []
    for table, column, wanted, match, commodity, unit in tables:
        values, hidden = defaultdict(lambda: defaultdict(dict)), defaultdict(lambda: defaultdict(list))
        for r in statcan(folder, table):
            if r[column] not in wanted or any(r[k] != v for k, v in match.items()) or r["GEO"] == "Atlantic provinces":
                continue
            key, provinces = wanted[r[column]]
            if r["GEO"] != "Canada" and not provinces:
                continue
            if r["STATUS"] == "x":
                if r["VALUE"]:
                    raise ValueError(("Suppressed value", table, r["VECTOR"]))
                hidden[r[column]][r["GEO"]].append(r["REF_DATE"])
            elif r["VALUE"]:
                if r["STATUS"] or r["REF_DATE"] in values[r[column]][r["GEO"]]:
                    raise ValueError(("Review StatCan status", table, r["VECTOR"], r["REF_DATE"]))
                values[r[column]][r["GEO"]][r["REF_DATE"]] = number(r["VALUE"])
            elif r["STATUS"] != "..":
                raise ValueError(("Blank StatCan value", table, r["VECTOR"], r["REF_DATE"]))
        for label, (key, _) in wanted.items():
            out.append(series(key, commodity, label, unit, "statcan_" + table, values[label], national="Canada", withheld=hidden[label]))
    return dict(schema="domestic-production-v1", iso3="CAN", sources=sources, series=out)


# INEGI product -> dashboard commodity. Tin is left out: the source prints 0 for every month, also for
# products it only reports with others, and its notes do not say whether that means no output.
PRODUCTS = {"Oro": ("gold", "Kilogramos"), "Plata": ("silver", "Kilogramos"), "Plomo": ("lead", "Toneladas"), "Cobre": ("copper", "Toneladas"),
            "Zinc": ("zinc", "Toneladas"), "Carbon No Coquizable": ("coal", "Toneladas"), "Pellets de fierro": ("iron_ore", "Toneladas"),
            "Manganeso": ("manganese", "Toneladas"), "Grafito": ("graphite", "Toneladas")}


def mexico(folder, sources):
    values, preliminary = defaultdict(dict), defaultdict(list)
    with ZipFile(folder / "eimm_nacional_csv.zip") as z:
        names = sorted(n for n in z.namelist() if re.fullmatch(r"conjunto_de_datos/eimm_nacional_mensual_tr_cifra_\d{4}[.]csv", n))
        for name in names:
            with z.open(name) as stream:
                for r in csv.DictReader(TextIOWrapper(stream, encoding="utf-8-sig")):
                    if r["PRODUCTO"] not in PRODUCTS:
                        continue
                    period = f"{r['ANIO']}-{r['MES'].strip()}"
                    if (r["COBERTURA"] != "Nacional" or r["UNIDAD_MEDIDA"] != PRODUCTS[r["PRODUCTO"]][1]
                            or not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", period) or period in values[r["PRODUCTO"]]):
                        raise ValueError(("Review INEGI row", name, r["PRODUCTO"], period))
                    values[r["PRODUCTO"]][period] = number(r["VOLUMEN"])
                    if r["ESTATUS"].startswith("Cifras Preliminares"):
                        preliminary[r["PRODUCTO"]].append(period)
    if values.keys() != PRODUCTS.keys():
        raise ValueError(PRODUCTS.keys() - values.keys())
    out = []
    for name, (commodity, unit) in PRODUCTS.items():
        item = series("mx_" + commodity, commodity, name + " / Volumen de la producción minerometalúrgica", unit, "inegi_eimm",
                      {"Nacional": values[name]}, national="Nacional")
        if preliminary[name]:
            item["preliminary_from"] = min(preliminary[name])
        out.append(item)
    return dict(schema="domestic-production-v1", iso3="MEX", sources=sources, series=out)


def monthly(folder):
    """EIA international extras: gas plant liquids for the two countries and the historical part of STEO for Mexico."""
    verify("monthly_eiao", (folder / "eiao").read_bytes())
    verify("africa_steo", (folder / "STEO.zip").read_bytes())
    receipt = lambda key: dict(url=SOURCES[key]["download"], sha256=SOURCES[key]["sha256"], bytes=SOURCES[key]["bytes"],
                               collected=SOURCES[key]["release"])
    crude = outlook(folder / "STEO.zip", SOURCES["africa_steo"]["release"], ("MX",))
    for item in crude.values():
        del item["outlook_only"]
    return dict(schema="north-america-monthly-v1", source="U.S. Energy Information Administration", license_url=EIA_TERMS["license_url"],
                inputs=dict(steo=receipt("africa_steo"), eiao=receipt("monthly_eiao")),
                steo=dict(commodity="oil", columns=["value", "raw"], countries=crude),
                ngpl=dict(basis="Natural gas plant liquids / production", unit="thousand barrels per day",
                          columns=["value", "raw", "CSV record"], countries=liquids(folder / "eiao", ("USA", "CAN", "GRL"))))


# Corps of Engineers commodity code -> dashboard commodity and the tab where a related product is listed.
# Only ores, crude and coal carry a commodity. Products keep the source label and a null commodity.
CARGOES = {1100: ("coal", "coal"), 1200: (None, "coal"), 2100: ("oil", "oil"), 2211: (None, "oil"), 2221: (None, "oil"), 2330: (None, "oil"),
           2340: (None, "oil"), 2429: (None, "oil"), 2540: (None, "oil"), 2640: (None, "gas"), 4410: ("iron_ore", "iron_ore"),
           4630: ("copper", "copper"), 4650: ("bauxite", "bauxite"), 4670: ("manganese", "manganese"), 5312: (None, "steel"),
           5320: (None, "steel"), 5330: (None, "steel"), 5360: (None, "steel"), 5370: (None, "steel"), 5390: (None, "steel"),
           5421: (None, "copper"), 5422: (None, "aluminum")}
FLOWS = {("Overseas Exports", "Outbound Shipping"): "export", ("Canadian Exports", "Outbound Shipping"): "export",
         ("Overseas Imports", "Inbound Receiving"): "import", ("Canadian Imports", "Inbound Receiving"): "import"}
DOMESTIC_TRAFFIC = {"Coastwise", "Lakewise", "Internal"}
COLUMNS = ("RegionName", "WaterwayCode", "WaterwayName", "TrafficCode", "TrafficName", "CommodityCode", "CommodityName", "In/Out/Thru",
           "Up/Down", "ShortTons", "TonMiles", "CompletedYear")


def port_cargo(folder, sources):
    codes = {code: pid for pid, item in PORTS["links"].items() for code in item["codes"]}
    if len(codes) != sum(len(v["codes"]) for v in PORTS["links"].values()):
        raise ValueError("One Corps port in two PortWatch ports")
    tons, names, labels, lines = defaultdict(int), {}, {}, defaultdict(list)
    rows = iter(load_workbook(folder / "Cargo_AllRegions_2023.xlsx", read_only=True, data_only=True).worksheets[0].values)
    if next(rows) != COLUMNS:
        raise ValueError("Review Corps of Engineers columns")
    for n, r in enumerate(rows, 2):
        code, product = str(r[1]), r[5]
        if code not in codes:
            continue
        names[code] = r[2]
        if product not in CARGOES:
            continue
        if r[11] != 2023 or type(r[9]) is not int or r[9] < 0:
            raise ValueError(("Corps row", n))
        flow = FLOWS.get((r[4], r[7]))
        if r[4] in DOMESTIC_TRAFFIC:
            flow = {"Outbound Shipping": "domestic_out", "Inbound Receiving": "domestic_in"}.get(r[7])
        if not flow:  # Passing, local and intraport cargo is not loaded or unloaded trade of the port.
            continue
        if labels.setdefault(product, r[6]) != r[6]:
            raise ValueError(("Corps commodity label", n))
        tons[code, product, flow] += r[9]
        lines[code, product, flow].append(n)
    if names.keys() != codes.keys():
        raise ValueError(("Missing Corps port", codes.keys() - names.keys()))
    ports = {pid: dict(country_iso3="USA", areas=[dict(code=c, name=names[c]) for c in item["codes"]], cargo=[], terminals=[])
             for pid, item in PORTS["links"].items()}
    for (code, product, flow), value in sorted(tons.items()):
        if value:
            commodity, related = CARGOES[product]
            ports[codes[code]]["cargo"].append(dict(commodity=commodity, related=related, cargo_raw=labels[product], flow=flow, year=2023,
                period_raw="Calendar Year 2023", value=value, unit="short tons", scope="port", area=code, source_key="usace_cargo",
                row_count=len(lines[code, product, flow])))
    return dict(version=1, sources=sources, coverage={"USA": "ok", "CAN": "license_pending", "MEX": "source_unavailable", "GRL": "no_ports_in_source"},
                held=PORTS["held"], unlinked=PORTS["unlinked"], ports=ports)


FILES = {
    "PET.zip": ("eia_pet", "https://www.eia.gov/opendata/bulk/PET.zip", "EIA Petroleum & Other Liquids bulk data", EIA_TERMS),
    "NG.zip": ("eia_ng", "https://www.eia.gov/opendata/bulk/NG.zip", "EIA Natural Gas bulk data", EIA_TERMS),
    "COAL.zip": ("eia_coal", "https://www.eia.gov/opendata/bulk/COAL.zip", "EIA Coal bulk data", EIA_TERMS),
    "TOTAL.zip": ("eia_total", "https://www.eia.gov/opendata/bulk/TOTAL.zip", "EIA Monthly Energy Review bulk data", EIA_TERMS),
    "coalpublic2025.xlsx": ("eia_mines", "https://www.eia.gov/coal/data/public/xls/coalpublic2025.xlsx", "EIA and MSHA historical coal production data 2025", EIA_TERMS),
    "25100063.zip": ("statcan_25100063", "https://www150.statcan.gc.ca/n1/tbl/csv/25100063-eng.zip", "Statistics Canada Table 25-10-0063-01, crude oil and equivalent", STATCAN),
    "25100055.zip": ("statcan_25100055", "https://www150.statcan.gc.ca/n1/tbl/csv/25100055-eng.zip", "Statistics Canada Table 25-10-0055-01, natural gas", STATCAN),
    "25100046.zip": ("statcan_25100046", "https://www150.statcan.gc.ca/n1/tbl/csv/25100046-eng.zip", "Statistics Canada Table 25-10-0046-01, coal", STATCAN),
    "eimm_nacional_csv.zip": ("inegi_eimm", "https://www.inegi.org.mx/contenidos/programas/indminero/datosabiertos/eimm_nacional_csv.zip",
                              "INEGI, Estadística de la Industria Minerometalúrgica (EIMM)", INEGI),
    "Cargo_AllRegions_2023.xlsx": ("usace_cargo", "https://publibrary.sec.usace.army.mil/api/download?id=954a6a5f-e9f0-42d4-f96e-d532e997eeb8"
                                   "&filename=Cargo_AllRegions_2023.xlsx&token=", "USACE Waterborne Commerce of the United States 2023, cargo by port and waterway",
                                   dict(license="U.S. Government public domain", license_url="https://usace.contentdm.oclc.org/digital/collection/p16021coll2/id/1796/")),
}
OWNERS = {"USA": ("eia_pet", "eia_ng", "eia_coal", "eia_total", "eia_mines"), "CAN": ("statcan_25100063", "statcan_25100055", "statcan_25100046"),
          "MEX": ("inegi_eimm",), "cargo": ("usace_cargo",)}


def receipts(folder, pins):
    """A changed file is accepted into the draft with its own hash and date. The review compares the values."""
    result = {}
    for name, (key, url, title, terms) in FILES.items():
        raw = (folder / name).read_bytes()
        digest = sha256(raw).hexdigest()
        old = pins.get(key, {})
        collected = old["collected"] if old.get("sha256") == digest else date.today().isoformat()
        result[key] = dict(dataset=title, url=url, file=name, bytes=len(raw), sha256=digest, collected=collected, **terms)
    return result


def no_loss(old, new):
    """Reject a revision that silently drops a published series, area or period."""
    before, after = ({(s["key"], a): v for s in d["series"] for a, v in s["areas"].items()} for d in (old, new))
    for key, item in before.items():
        if key not in after:
            raise ValueError(("Missing area", key))
        reported = lambda e: {index(e["start"]) + i for i, v in enumerate(e["values"]) if v is not None}
        if not reported(item) <= reported(after[key]):
            raise ValueError(("Missing periods", key))


def validate(files):
    for iso, path in DOMESTIC.items():
        doc = files[path]
        if doc["schema"] != "domestic-production-v1" or doc["iso3"] != iso or set(doc["sources"]) != set(OWNERS[iso]):
            raise ValueError(path)
        if len({s["key"] for s in doc["series"]}) != len(doc["series"]):
            raise ValueError(("Repeated series", iso))
        for s in doc["series"]:
            if s["source"] not in doc["sources"] or s["frequency"] not in "MA" or s["national"] not in s["areas"] or not s["unit"]:
                raise ValueError((iso, s["key"]))
            for area, item in s["areas"].items():
                pattern = r"20\d\d-(0[1-9]|1[0-2])" if s["frequency"] == "M" else r"(19|20)\d\d"
                first = index(item["start"])
                if (not re.fullmatch(pattern, item["start"]) or item["values"][0] is None or item["values"][-1] is None
                        or any(v is not None and (type(v) not in (int, float) or v < 0 or not math.isfinite(v)) for v in item["values"])):
                    raise ValueError((iso, s["key"], area))
                for hidden in s.get("withheld", {}).get(area, []):
                    i = index(hidden) - first
                    if 0 <= i < len(item["values"]) and item["values"][i] is not None:
                        raise ValueError(("Withheld month has a value", iso, s["key"], area, hidden))
    doc = files[INTL]
    if set(doc["steo"]["countries"]) != {"MEX"} or set(doc["ngpl"]["countries"]) != {"USA", "CAN", "GRL"}:
        raise ValueError("North America monthly coverage")
    for r in doc["steo"]["countries"].values():
        if "outlook_only" in r or max(r["history"]) != r["last_historical"]:
            raise ValueError("STEO history")
    cargo = files[CARGO]
    known = {p["portid"]: c["iso3"] for c in read(ROOT / "resource_ports_v1.json")["countries"] for p in c["ports"]}
    for pid, port in cargo["ports"].items():
        if known.get(pid) != port["country_iso3"]:
            raise ValueError(("Port moved in PortWatch", pid))
        seen = set()
        for c in port["cargo"]:
            ident = (c["area"], c["cargo_raw"], c["flow"], c["year"])
            if (ident in seen or c["value"] <= 0 or c["unit"] != "short tons" or c["scope"] != "port" or c["row_count"] < 1
                    or c["source_key"] not in cargo["sources"] or c["area"] not in {a["code"] for a in port["areas"]}):
                raise ValueError((pid, ident))
            seen.add(ident)
    if not all("value" not in h for h in cargo["held"]):
        raise ValueError("Held cargo carries a value")


def validate_public():
    validate({p: read(ROOT / p) for p in (INTL, CARGO, *DOMESTIC.values())})


def stage(folder, pins, online=False):
    if online:
        for name, (_, url, *_) in FILES.items():
            (folder / name).write_bytes(public_file(dict(download=url)))
        for name, key in (("eiao", "monthly_eiao"), ("STEO.zip", "africa_steo")):
            (folder / name).write_bytes(public_file(SOURCES[key]))
    found = receipts(folder, pins)
    pick = lambda name: {k: found[k] for k in OWNERS[name]}
    files = {DOMESTIC["USA"]: usa(folder, pick("USA")), DOMESTIC["CAN"]: canada(folder, pick("CAN")),
             DOMESTIC["MEX"]: mexico(folder, pick("MEX")), INTL: monthly(folder), CARGO: port_cargo(folder, pick("cargo"))}
    validate(files)
    for path in DOMESTIC.values():
        if (ROOT / path).exists():
            no_loss(read(ROOT / path), files[path])
    return files, found


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, help="folder with every file named in FILES, eiao and STEO.zip")
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    pins = read(PINS) if PINS.exists() else {}
    with TemporaryDirectory() as tmp:
        files, found = stage(args.offline or Path(tmp), pins, args.offline is None)
    for path, raw in [(ROOT / k, encode(v)) for k, v in files.items()] + [(PINS, (json.dumps(found, ensure_ascii=False, indent=1) + "\n").encode())]:
        if not path.exists() or path.read_bytes() != raw:
            print("changed", path.name, len(raw))
            if args.write_draft:
                path.write_bytes(raw)


if __name__ == "__main__":
    main()
