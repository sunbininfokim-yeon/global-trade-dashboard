"""Local government and research series. Preserve each source's role and reporting unit."""
from collections import Counter, defaultdict
from contextlib import closing
import csv
from datetime import datetime
from hashlib import sha256
from io import BytesIO, StringIO
import json
import math
from pathlib import Path
import re
import sqlite3
import struct
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from openpyxl import load_workbook
from pypdf import PdfReader
from shapely import Point

import latin_materials

HERE = Path(__file__).resolve().parent
OUTPUT = "latin_primary.json"
PINS = json.loads((HERE / "latin_inputs.json").read_bytes())
LINKS = json.loads((HERE / "latin_links.json").read_bytes())
MONTHS = "janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split()
OIL = "Produção de petróleo e gás por estado / Total / Petróleo"
GAS = "Produção de petróleo e gás por estado / Total / Gás Natural"
COPPER = "PRODUCCION CHILENA DE COBRE DE MINA COMERCIABLE  POR EMPRESA"
ARCHIVE = ("https://www.gov.br/anp/pt-br/centrais-de-conteudo/publicacoes/boletins-anp/"
           "boletim-mensal-da-producao-de-petroleo-e-gas-natural")
CATALOG = "https://datos.gob.cl/api/3/action/package_show?id=historico-produccion-de-cobre-y-molibdeno"
WATCH = {
    "anp_months": dict(dataset="ANP Brasil monthly bulletin catalogue", release="2026-10",
                      download=ARCHIVE, public_file="latam-bulletins.html"),
    "cl_copper_license": dict(dataset="COCHILCO data licence", release="CC0",
                              download=CATALOG, public_file="latam-catalog.json"),
}


def check_catalog(key, raw):
    if key == "cl_copper_license":
        d = json.loads(raw)["result"]
        if (d["license_id"] != "cc-zero" or d["organization"]["title"] != "Comisión Chilena del Cobre"
                or d["name"] != "historico-produccion-de-cobre-y-molibdeno"
                or d["resources"][0]["url"] != "https://www.cochilco.cl/web/historico-produccion-de-cobre-y-molibdeno/"):
            raise ValueError("Review COCHILCO terms")
        return
    urls = set(re.findall(r'href="([^"]+/arquivos-bmppgn/(?:202[5-9]|20[3-9][0-9])/[^"]+\.pdf)"', raw.decode()))
    if urls != {src["download"] for k, src in PINS.items() if k.startswith("anp_bulletin_")}:
        raise ValueError("Review new or changed ANP monthly bulletin")


def unzip(raw):
    # The distribution ZIP can be regenerated. Pin both uncompressed files.
    result = {}
    with ZipFile(BytesIO(raw)) as archive:
        for info in archive.infolist():
            name = Path(info.filename).name
            expected = PINS["salinas2026"]["members"].get(name)
            if name in result or not expected or info.file_size != expected[0]:
                raise ValueError("Review Salinas archive")
            buf = archive.read(info)
            if sha256(buf).hexdigest() != expected[1]:
                raise ValueError("Review Salinas file")
            result[name] = buf
    if result.keys() != PINS["salinas2026"]["members"].keys():
        raise ValueError("Incomplete Salinas archive")
    return result


def source_bytes(cache, key):
    from fetch_gem import verify
    raw = (cache / PINS[key]["public_file"]).read_bytes()
    verify(key, raw)
    return raw


def br_number(token):
    if not re.fullmatch(r"(?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+)(?:,[0-9]+)?", token):
        raise ValueError(("Review ANP number", token))
    return float(token.replace(".", "").replace(",", "."))


def bulletin(raw, period, page):
    report = PdfReader(BytesIO(raw))
    table = report.pages[page - 1].extract_text(extraction_mode="layout")
    year, month = period.split("-")
    label = MONTHS[int(month)-1].replace("marco", "março")
    header = " ".join(table.lower().split())
    if not all(s in header for s in ("produção de petróleo e gás por estado", "filtros: " + year,
                                     month + " - " + label, "(bbl/d)", "(mm³/d)", "(boe/d)", "produtores")):
        raise ValueError(("Review ANP period or unit", period))
    row, = [s.split() for s in table.splitlines() if s.strip().startswith("Total ")]
    _, oil, gas, _, _ = row
    return dict(source_key="anp_bulletin_" + period, page=page,
                oil=[br_number(oil), oil], gas=[br_number(gas), gas])


def wells(cache, world, display):
    parts = unzip((cache / PINS["salinas2026"]["public_file"]).read_bytes())
    records = csv.reader(StringIO(parts["Geospatial Dataset Oil Well.csv"].decode("utf-8-sig")), delimiter=";")
    if next(records)[:7] != ["N°", "Latitude ", "Longitude", "Well ID", "Geological formation",
                            "Extraction system", "Well status"]:
        raise ValueError("Review Ecuador headers")
    with TemporaryDirectory() as folder:
        file = Path(folder) / "salinas.gpkg"
        file.write_bytes(parts["DatasetOilWell.gpkg"])
        with closing(sqlite3.connect(file.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            if db.execute("SELECT geometry_type_name,srs_id FROM gpkg_geometry_columns "
                          "WHERE table_name='Dataset_Oil_Well'").fetchall() != [("POINT", 4326)]:
                raise ValueError("Ecuador CRS")
            points = db.execute('SELECT "Well ID",Longitude,Latitude,geom FROM Dataset_Oil_Well').fetchall()
    geom = {}
    for uid, x, y, buf in points:
        if (uid in geom or buf[:13] != b"GP\x00\x01\xe6\x10\x00\x00\x01\x01\x00\x00\x00"
                or struct.unpack("<dd", buf[13:]) != (x, y)):
            raise ValueError(("Review Ecuador geometry", uid))
        geom[uid] = (x, y)
    held, kept, seen = {}, [], set()
    counts = Counter((round(x, 5), round(y, 5)) for x, y in geom.values())
    for n, r in enumerate(records, 2):
        if not any(r):
            continue
        uid = r[3]
        if not uid or uid in seen:
            raise ValueError(("Salinas well ID", n))
        seen.add(uid)
        if r[2] == "#¡VALOR!" and uid not in geom:
            held[uid] = "missing_longitude"
            continue
        xy = float(r[2]), float(r[1])
        if xy != geom.pop(uid):
            raise ValueError(("Salinas files disagree", uid))
        lon, lat = rounded = tuple(round(v, 5) for v in xy)
        if counts[rounded] != 1:
            held[uid] = "shared_coordinates"
            continue
        if any([layer.ids[i] for i in layer.tree.query(Point(p), predicate="intersects")] != ["ECU"]
               for layer in (world, display) for p in (xy, rounded)):
            held[uid] = "coastline_review"
            continue
        kept.append(dict(id="salinas:" + uid, name=uid, row=n, source_key="salinas2026",
                         facility_type="well", country_iso3="ECU", operator=None, status_raw=r[6] or None,
                         location=dict(lon=lon, lat=lat, setting="onshore", accuracy="unknown"), geo_check="ok"))
    if geom or len(seen) != 228:
        raise ValueError("Salinas coverage")
    return dict(scope="Salinas, Santa Elena", wells=kept, held=held)


def fields(cache):
    data = {}
    for key, dest in (("anp_fields", "fields"), ("anp_participants", "participants")):
        data[dest] = list(csv.DictReader(StringIO(source_bytes(cache, key).decode("utf-8-sig"))))
    by_code = defaultdict(list)
    for n, r in enumerate(data["participants"], 2):
        by_code[r["CODIGO_CAMPO"]].append((n, r))
    out = {}
    for uid, (code, *expected) in LINKS["fields"].items():
        (n, field), = [(i, r) for i, r in enumerate(data["fields"], 2) if r["CODIGO_CAMPO"] == code]
        partners = []
        for line, r in by_code[code]:
            for row in (r, field):
                if [row[k] for k in ("CAMPO", "ESTADO", "BACIA", "AMBIENTE")] != expected:
                    raise ValueError(("ANP identity", uid))
            raw = r["PARTICIPACAO (%)"]
            if not 0 <= br_number(raw) <= 100 or r["OPERADOR"] not in ("S", "N"):
                raise ValueError(("ANP participation", uid))
            partners.append(dict(row=line, name=r["RAZAO_SOCIAL/CONCESSIONARIO"], cnpj=r["CNPJ"],
                                 share_pct=br_number(raw), share_raw=raw, operator=r["OPERADOR"] == "S"))
        out[uid] = dict(code=code, name=field["CAMPO"], row=n, status_raw=field["SITUACAO_CAMPO"],
                        operator_raw=field["OPERADOR"], participants=partners)
    return dict(source_key="anp_fields", participant_source_key="anp_participants",
                basis="Concessionário / PARTICIPACAO (%)", fields=out)


def copper(cache):
    workbook = load_workbook(BytesIO(source_bytes(cache, "cochilco_cu")), read_only=True, data_only=True)
    try:
        sheet, = workbook.worksheets
        rows = list(sheet.values)
    finally:
        workbook.close()
    if (rows[2][0] != COPPER or rows[4][0] != "(Miles de T.M. de cobre fino) / (Thousand metric tons of fine copper)"
            or not any(str(row[0]).startswith("Fuente / Source: COCHILCO") for row in rows)):
        raise ValueError("Review COCHILCO monthly basis")
    series = {}
    for col, (label, uid, _) in LINKS["copper"].items():
        c = int(col)
        if rows[6][c] != label:
            raise ValueError(("COCHILCO column", label))
        data = {}
        for n, row in enumerate(rows[7:], 8):
            stamp, value = row[0], row[c]
            if not isinstance(stamp, datetime) or value is None:
                continue  # exclude annual rows and missing observations, preserve reported zero
            month = stamp.strftime("%Y-%m")
            if (stamp.day != 1 or month in data or month > PINS["cochilco_cu"]["release"]
                    or type(value) not in (float, int) or not math.isfinite(value) or value < 0):
                raise ValueError(("COCHILCO value", col, n))
            data[month] = [value, n]
        series[col] = dict(id=uid, label=label, excel_column=c+1, months=data)
    return dict(source_key="cochilco_cu", basis=COPPER, unit="Thousand metric tons of fine copper",
                sheet=sheet.title, columns=["value", "Excel row"], series=series)


OPERATION_CHANGES = {
    "ct:1753431": ("Mataripe", 2021, "Acelen"),
    "ct:712279": ("Manaus", 2022, "Grupo Atem"),
    "ct:712280": ("Clara Camarão", 2023, "3R Petroleum"),
}


def operator_history(cache):
    report = PdfReader(BytesIO(source_bytes(cache, "epe_operations")))
    page = " ".join(report.pages[11].extract_text().split())
    out = {}
    for uid, (label, year, name) in OPERATION_CHANGES.items():
        statement = next(t for t in page.split(". ") if label in t and name in t and "operada" in t)
        if str(year) not in statement or "passou a ser operada" not in statement:
            raise ValueError(("Review EPE operator change", uid))
        out[uid] = dict(source_key="epe_operations", page=12, name=label, year=year, operator=name)
    return out


def refineries(cache):
    # Group attribution in the statistical yearbook, never a current operator or equity percentage.
    raw = source_bytes(cache, "anp_refinery_groups")
    book = PdfReader(BytesIO(raw))
    groups = {}
    for page in (6, 7):
        for line in book.pages[page-1].extract_text().splitlines():
            label = line.strip()
            if label == "USINAS DE BENEFICIAMENTO DE XISTO":
                break
            if label.startswith("PERTENCENTE À "):
                group = label[len("PERTENCENTE À "):]
            elif label in {ref[1] for ref in LINKS["refineries"].values()}:
                if label in groups:
                    raise ValueError(("Repeated ANP refinery", label))
                groups[label] = (page, group)
    buf = source_bytes(cache, "anp_235").decode("utf-8-sig")
    rows = list(csv.DictReader(StringIO(buf), delimiter=";"))
    sites = {}
    for uid, (_, code, name, city) in LINKS["refineries"].items():
        n, = [n for n, row in enumerate(rows, 2) if row["REFINARIA"] == name and row["MUNICÍPIO (UF)"] == city]
        page, parent = groups[code]
        sites[uid] = dict(code=code, name=name, city=city, row=n, page=page, group_raw=parent,
                          share_pct=None, operator=None)
    return dict(source_key="anp_refinery_groups", identity_key="anp_235", basis="PERTENCENTE À",
                sites=sites, operator_changes=operator_history(cache))


def build(cache, world, display, shards):
    months = {}
    for key, pin in PINS.items():
        if key.startswith("anp_bulletin_"):
            stamp = pin["release"]
            months[stamp] = bulletin(source_bytes(cache, key), stamp, 21 if stamp == "2025-12" else 11)
    monthly = dict(basis={"oil": OIL, "gas": GAS}, unit={"oil": "bbl/d", "gas": "Mm³/d"},
                   columns=["value", "raw"], months=months)
    result = dict(schema="latin-primary-v1",
                  BRA=dict(monthly=monthly, concessions=fields(cache), refinery_groups=refineries(cache)),
                  CHL=dict(copper=copper(cache)), ECU=wells(cache, world, display))
    result.update(latin_materials.build(cache, source_bytes, shards))
    validate(result, shards)
    return result


def validate(doc, shards):
    if doc["schema"] != "latin-primary-v1":
        raise ValueError("Review Latin primary format")
    latin_materials.validate(doc, shards)
    br = doc["BRA"]
    series = br["monthly"]
    if (series["basis"] != dict(oil=OIL, gas=GAS) or series["unit"] != dict(oil="bbl/d", gas="Mm³/d")
            or set(series["months"]) != {v["release"] for k, v in PINS.items() if k.startswith("anp_bulletin_")}):
        raise ValueError("ANP monthly coverage")
    for period, r in series["months"].items():
        if (r["source_key"] != "anp_bulletin_" + period or r["page"] != (21 if period == "2025-12" else 11)
                or any(br_number(r[k][1]) != r[k][0] for k in ("oil", "gas"))):
            raise ValueError(("ANP monthly reference", period))
    if (br["concessions"]["source_key"] != "anp_fields"
            or br["concessions"]["participant_source_key"] != "anp_participants"
            or br["refinery_groups"]["source_key"] != "anp_refinery_groups"
            or br["refinery_groups"]["identity_key"] != "anp_235"):
        raise ValueError("ANP source keys")
    sites = {r["id"]: r for iso in ("BRA", "CHL") for r in shards[iso]}
    for key, name, group in [("fields", "concessions", "fields"), ("refineries", "refinery_groups", "sites")]:
        layers = br[name][group]
        if set(layers) != set(LINKS[key]):
            raise ValueError("ANP missing links")
        for uid, row in layers.items():
            site = sites[uid]
            if site["country_iso3"] != "BRA":
                raise ValueError(uid)
            if key == "refineries":
                if ([site["name"], row["code"], row["name"], row["city"]] != LINKS[key][uid]
                        or not row["group_raw"] or row["operator"] is not None or row["share_pct"] is not None
                        or site["facility_type"] != "oil_refinery"):
                    raise ValueError(uid)
                continue
            detail = site["detail"]
            label = re.sub(r" (Oil and Gas|Oil|Gas) Field \(.*$", "", site["name"]).upper()
            setting = {"offshore": "Mar", "onshore": "Terra"}[site["location"]["setting"]]
            partners = row["participants"]
            if ([row["code"], label, detail["subnational"], detail["basin"], setting] != LINKS[key][uid]
                    or row["name"] != label or site["facility_type"] != "oil_gas_field"
                    or sum(p["operator"] for p in partners) != 1
                    or len({p["cnpj"] for p in partners}) != len(partners)
                    or any(not p["name"] or not re.fullmatch(r"\d{14}", p["cnpj"])
                           or br_number(p["share_raw"]) != p["share_pct"] or not 0 <= p["share_pct"] <= 100
                           for p in partners)):
                raise ValueError(uid)
    changes = br["refinery_groups"]["operator_changes"]
    if changes != {uid: dict(source_key="epe_operations", page=12, name=label, year=year, operator=op)
                   for uid, (label, year, op) in OPERATION_CHANGES.items()}:
        raise ValueError("EPE history")
    cu = doc["CHL"]["copper"]
    if (cu["source_key"] != "cochilco_cu" or cu["basis"] != COPPER or cu["unit"] != "Thousand metric tons of fine copper"
            or set(cu["series"]) != set(LINKS["copper"])):
        raise ValueError("COCHILCO basis")
    for col, r in cu["series"].items():
        site = sites[r["id"]]
        if ([r["label"], r["id"], site["name"]] != LINKS["copper"][col] or site["country_iso3"] != "CHL"
                or site["facility_type"] != "metal_mine" or "copper" not in site["commodities"]
                or r["excel_column"] != int(col)+1 or not r["months"]
                or any(not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", m) or m > PINS["cochilco_cu"]["release"]
                       or not math.isfinite(v) or v < 0 or n < 8 for m, (v, n) in r["months"].items())):
            raise ValueError(("COCHILCO series", col))
    ecu = doc["ECU"]
    ids, coords = set(ecu["held"]), set()
    for r in ecu["wells"]:
        loc = r["location"]
        pt = loc["lon"], loc["lat"]
        if (r["name"] in ids or r["id"] != "salinas:" + r["name"] or r["source_key"] != "salinas2026"
                or r["country_iso3"] != "ECU" or r["geo_check"] != "ok" or r["operator"] is not None
                or pt in coords or not (-81 < pt[0] < -80 and -3 < pt[1] < -2)
                or any(round(v, 5) != v for v in pt)):
            raise ValueError(("Ecuador identity", r["id"]))
        ids.add(r["name"])
        coords.add(pt)
    if len(ids) != 228:
        raise ValueError("Salinas reconciliation")
