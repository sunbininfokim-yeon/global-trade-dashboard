"""Reviewed Latin American project output and refinery ownership evidence."""
import csv
from io import BytesIO, StringIO
import json
import re
import subprocess
import time
from zipfile import ZipFile

from pypdf import PdfReader

SECTOR = "fossil-fuel-operations"
SUBSECTOR = "oil-and-gas-refining"
CT = "https://climatetrace.org/api/custom-download/"


def ownership_csv(raw, pin):
    with ZipFile(BytesIO(raw)) as z:
        member = pin["member"]
        if ([p for p in z.namelist() if p.startswith("DATA/")] != [member]
                or z.getinfo(member).file_size != pin["bytes"]
                or z.getinfo("README.txt").file_size > 65536):
            raise ValueError("Review Climate TRACE ownership archive")
        lines = {line.strip() for line in z.read("README.txt").decode().splitlines()}
        if not {"Dataset version: " + pin["release"], "kind: ownership", "regions: (none)",
                f"sector_subsectors: {SECTOR}/{SUBSECTOR}", "Data file: " + member} <= lines:
            raise ValueError("Review Climate TRACE release or scope")
        return z.read(member)


def download_ownership(pin):
    # Export URLs are transient. Pin the unpacked CSV and check the declared scope.
    def request(*args):
        return subprocess.check_output(["curl", "-fsSL", "--compressed", "--max-time", "90",
                                        "--proto", "=https", *args])

    body = dict(type="source_ownership", sectors=[[SECTOR, SUBSECTOR]], regions=[])
    result = json.loads(request("-H", "Content-Type: application/json", "--data", json.dumps(body),
                                CT + "start"))
    token = result["workflowId"]
    if not re.fullmatch(r"export-[a-zA-Z0-9_-]+", token):
        raise ValueError("Invalid Climate TRACE export ID")
    for _ in range(6):
        if result.get("status") == "ready":
            url = CT + "download?workflowId=" + token
            if "https://climatetrace.org" + result["downloadPageUrl"] != url:
                raise ValueError("Unexpected Climate TRACE export URL")
            return ownership_csv(request(url), pin)
        time.sleep(5)
        result = json.loads(request(CT + "status?workflowId=" + token))
    raise ValueError("Climate TRACE ownership export not ready")


def page(book, n, layout=False):
    text = book.pages[n-1].extract_text(extraction_mode="layout" if layout else "plain")
    return " ".join(text.split())


def require_text(text, *parts):
    if not all(part in text for part in parts):
        raise ValueError("Review Latin project, reporting basis or ownership evidence")


# Exact transcriptions of pinned cells. Require matching labels, units, years and
# raw values together on the cited pages before emitting the reviewed records.
PROJECTS = {
    "FÉNIX": (None, "21.087", "24.006"),
    "SALAR DE OLAROZ": ("icmm:ICMM13791", "13.959", "17.758"),
    "CAUCHARÍ OLAROZ": ("icmm:ICMM15709", "-", "6.000"),
}
QUARTERS = {
    "2024-Q2": ("ar_li_2024q2", "segundo trimestre de 2024", "Caucharí-Olaroz", "5.600"),
    "2025-Q3": ("ar_li_2025q3", "tercer trimestre de 2025", "Cauchari–Olaroz", "8.300"),
}


def production(book=None):
    basis = "PRODUCCIÓN DE LITIO POR PROYECTO"
    if book:
        text = page(book("ar_lce"), 78, layout=True).split("TABLA 48.")[0]
        require_text(text, "TABLA 47. " + basis + " 2022 Y 2023", "2022 (Tn LCE) 2023 (Tn LCE)")
    annual = {}
    for name, (site, y22, y23) in PROJECTS.items():
        if book:
            require_text(text, f"{name} {y22} {y23}")
        annual[name] = dict(facility_id=site, years={
            year: dict(raw=token, value=None if token == "-" else int(token.replace(".", "")))
            for year, token in [("2022", y22), ("2023", y23)]})
    quarters = {}
    for period, (key, when, project, token) in QUARTERS.items():
        if book:
            part = page(book(key), 2).partition(when)[2].partition(project)[2]
            require_text(part[:300], token + " toneladas de carbonato de litio")
        quarters[period] = dict(source_key=key, page=2, raw=token, value=int(token.replace(".", "")))
    lithium = dict(scope="project", country_iso3="ARG",
                   annual=dict(source_key="ar_lce", page=78, table=47, basis=basis,
                               unit="Tn LCE", projects=annual),
                   quarterly=dict(project="CAUCHARÍ OLAROZ", basis="toneladas de carbonato de litio",
                                  unit="t", periods=quarters))
    # The issuer's comparative columns and the ministry bulletin disagree in
    # 2025-Q3. Keep both series and their original precision.
    lithium["issuer_quarterly"] = dict(
        project="CAUCHARÍ OLAROZ", unit="t", basis="Lithium carbonate production, 100% project basis",
        locator="Exar, Production (tonnes)", periods={
            "2025-Q1": dict(value=7184, source_key="lar_26q1"),
            "2025-Q2": dict(value=8510, source_key="lar_26q2"),
            "2025-Q3": dict(value=8332, source_key="lar_26q3"),
            "2025-Q4": dict(value=9685, source_key="lar_26q1"),
            "2026-Q1": dict(value=9660, source_key="lar_26q1"),
            "2026-Q2": dict(value=9280, source_key="lar_26q2"),
            "2026-Q3": dict(value=9550, source_key="lar_26q3"),
        })
    if book:
        anm = book("anm_treo")
        require_text(page(anm, 5), "Serra Verde Pesquisa e Mineração Ltda.",
                     "Carbonato Misto de Terras Raras (MREC", "40 t (TREO contido)",
                     "Ano 2024 2025 Terras raras (TREO, t) 150 40")
        require_text(page(anm, 11), "Pela Ema (Serra Verde, Minaçu-GO)")
    ree = dict(scope="mine_operation", country_iso3="BRA", project="Pela Ema (Serra Verde, Minaçu-GO)",
               facility_id=None, source_key="anm_treo", page=5, identity_page=11,
               basis="TREO contido em Carbonato Misto de Terras Raras (MREC)",
               unit="t TREO", years={"2024": 150, "2025": 40})
    return lithium, ree


def corporate_history(book=None):
    if book:
        cndc = book("ar_refinor")
        require_text(page(cndc, 25), "YPF también posee el 50%", "capital accionario de la empresa "
                     "Refinor S.A., que cuenta con una planta de refinación en Campo Durán")
        require_text(page(cndc, 29), "Hidrocarburos del Norte S.A. adquirió el 50% de Refinor")
        require_text(page(book("br_reman"), 53), "2022, foi julgado o AC nº 08700.006512/2021-37",
                     "pela Ream, da totalidade das ações representativas do capital social da "
                     "Refinaria de Manaus S.A.", "Refinaria Isaac Sabbá (Reman)")
    return {
        "ct:3143728": dict(source_key="ar_refinor", company="Refinor S.A.", scope="company_stock",
                           reported="2023-12-07",
                           subsequent_event=dict(source_key="ypf_fy25", effective="2025-10-28",
                                                 shareholder="YPF", share_pct=100, scope="company_stock"),
                           shareholders=[
                               dict(name="YPF", share_pct=50, page=25),
                               dict(name="Hidrocarburos del Norte S.A.", share_pct=50, page=29)]),
        "ct:712279": dict(source_key="br_reman", company="Refinaria de Manaus S.A.",
                          scope="transaction_review", review_year=2022, page=53,
                          case="08700.006512/2021-37", buyer="Ream",
                          share_raw="totalidade das ações", share_pct=None),
    }


def refineries(shards):
    from regional import LATAM
    return {r["id"]: r for iso in LATAM for r in shards.get(iso, []) if r["facility_type"] == "oil_refinery"}


YPF_REFINERIES = {
    "ct:3143723": ("YPF la Plata Refinery", "La Plata"),
    "ct:3143724": ("YPF Lujan de Cuyo Refinery", "Luján de Cuyo"),
    "ct:3143730": ("YPF Plaza Huincul Refinery", "Plaza Huincul"),
}


def ypf_ownership():
    # The issuer says "wholly-owned" for the named refineries. It does not
    # print a percentage in this disclosure. Retain that distinction.
    return {key: dict(source_key="ypf_fy25", year=2025, scope="refinery", owner="YPF",
                      facility_name=name, ownership="wholly_owned", basis="wholly-owned refineries",
                      share_pct=None) for key, (_, name) in YPF_REFINERIES.items()}


def equity(raw, shards):
    from regional import LATAM
    sites = refineries(shards)
    audit = {}
    for n, row in enumerate(csv.DictReader(StringIO(raw.decode("utf-8-sig"))), 2):
        site = "ct:" + row["source_id"]
        if site not in sites and row["iso3_country"] not in LATAM:
            continue
        path = row["ownership_path"]
        if (site not in sites or row["iso3_country"] != sites[site]["country_iso3"]
                or row["source_name"] != sites[site]["name"]
                or (row["source_sector"], row["source_subsector"]) != (SECTOR, SUBSECTOR)
                or row["overall_share_percent"] != "" or path is None
                or (path and not path.endswith(" [unknown %]"))):
            raise ValueError(f"Review refinery identity or ownership at CSV record {n}")
        entry = audit.setdefault(site, dict(country_iso3=row["iso3_country"], direct_share_pct=None,
                                            status="not_disclosed", unknown_path_rows=[], blank_path_rows=[]))
        entry["unknown_path_rows" if path else "blank_path_rows"].append(n)
    return dict(source_key="ct_refinery_equity", sites=audit, issuer_disclosures=ypf_ownership())


def build(cache, read, shards):
    def book(key):
        return PdfReader(BytesIO(read(cache, key)))

    lithium, ree = production(book)
    return dict(lithium=lithium, rare_earths=ree, corporate_history=corporate_history(book),
                refinery_equity=equity(read(cache, "ct_refinery_equity"), shards))


def validate(data, shards):
    lithium, ree = production()
    if data.get("lithium") != lithium or data.get("rare_earths") != ree:
        raise ValueError("Review lithium or TREO production")
    sites = refineries(shards)
    arg = {r["id"]: r for r in shards["ARG"]}
    for key, name in [("icmm:ICMM13791", "Salar de Olaroz"), ("icmm:ICMM15709", "Cauchari Olaroz")]:
        r = arg.get(key, {})
        if (r.get("name") != name or r["facility_type"] != "metal_mine"
                or "lithium" not in r["commodities"] or r["country_iso3"] != "ARG"):
            raise ValueError("Review lithium project identity")
    if (data.get("corporate_history") != corporate_history()
            or sites.get("ct:3143728", {}).get("name") != "Refinor Campo Duran Refinery"
            or sites.get("ct:712279", {}).get("name") != "Ream REMAN (Isaac Sabba) Manaus Refinery"):
        raise ValueError("Review historical corporate links")
    ct = data["refinery_equity"]
    if (ct.get("issuer_disclosures") != ypf_ownership()
            or any(sites.get(k, {}).get("name") != name or sites[k]["country_iso3"] != "ARG"
                   for k, (name, _) in YPF_REFINERIES.items())):
        raise ValueError("Review YPF direct refinery disclosure")
    if (ct["source_key"] != "ct_refinery_equity" or ct["sites"].keys() != sites.keys()
            or len(sites) != 61):
        raise ValueError("Review refinery coverage")
    records = set()
    paths = 0
    for key, row in ct["sites"].items():
        if (set(row) != {"country_iso3", "direct_share_pct", "status", "unknown_path_rows", "blank_path_rows"}
                or row["country_iso3"] != sites[key]["country_iso3"] or row["status"] != "not_disclosed"
                or row["direct_share_pct"] is not None or not row["unknown_path_rows"]):
            raise ValueError("Review direct refinery equity")
        paths += len(row["unknown_path_rows"])
        for n in row["unknown_path_rows"] + row["blank_path_rows"]:
            if type(n) is not int or not 2 <= n <= 3145 or n in records:
                raise ValueError("Review refinery record number")
            records.add(n)
    if (len(records), paths) != (201, 182):
        raise ValueError("Review ownership paths")
