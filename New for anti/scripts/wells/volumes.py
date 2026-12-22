"""ANP reported monthly volumes. Different measurement basis from 2023 daily rates."""
from collections import defaultdict
import csv
from datetime import date
import re

CATALOG = "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/fase-de-desenvolvimento-e-producao"
PREFIX = ("https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/"
          "arquivos-fase-de-desenvolvimento-e-producao/arquivos-producao-de-petroleo-e-gas-natural-nacional/")
INPUTS = {
    "producao-mar-2026.csv": "pm/producao-mar-2026.csv",
    "producao-mar-2025.csv": "pm/producao-mar-2025.csv",
    "producao_por_poco_2024.csv": "pm/producao_por_poco_2024.csv",
    "producao_por_poco_terra_2026_3_trim.csv": "pt/2026/producao_por_poco_terra_2026_3_trim.csv",
    "producao_por_poco_terra_2026_2_trim.csv": "pt/2026/producao_por_poco_terra_2026_2_trim.csv",
    "producao_por_poco_terra_2026_1_trim.csv": "pt/2026/producao_por_poco_terra_2026_1_trim.csv",
    "producao_por_poco_terra_2025_4_trim.csv": "pt/2025/producao_por_poco_terra_2025_4_trim.csv",
    "producao_por_poco_terra_2025_3_trim.csv": "pt/2025/producao_por_poco_terra_2025_3_trim.csv",
    "producao_por_poco_terra_2025_2_trim.csv": "pt/2025/producao_por_poco_terra_2025_2_trim.csv",
    "producao_por_poco_terra_2025_1_trim.csv": "pt/2025/producao_por_poco_terra_2025_1_trim.csv",
    "producao_por_poco_terra_trim_4.csv": "pt/2024/producao_por_poco_terra_trim_4.csv",
    "producao-por-poco-terra-trim-3.csv": "pt/2024/producao-por-poco-terra-trim-3.csv",
    "producao-por-poco-terra-trim-2.csv": "pt/2024/producao-por-poco-terra-trim-2.csv",
    "producao-por-poco-terra-trim-1.csv": "pt/2024/producao-por-poco-terra-trim-1.csv"
}
COLUMNS = ["Produção de Óleo (m³)", "Produção de Condensado (m³)",
           "Produção de Gás Associado (Mm³)", "Produção de Gás Não Associado (Mm³)"]


def catalog_links(html):
    links = set()
    for link in re.findall(r'href="([^"]+\.csv)"', html):
        if not link.startswith(PREFIX):
            continue
        rel = link[len(PREFIX):]
        if any(2024 <= int(y) for y in re.findall(r'20[0-9]{2}', rel)):
            links.add(rel)
    if not links:
        raise ValueError("ANP catalogue format")
    return sorted(links)


def load(folder, audit, number):
    series = defaultdict(dict)
    sources = {"T":{}, "M":{}}
    for name, rel in INPUTS.items():
        area = "M" if rel.startswith("pm/") else "T"
        year, = set(re.findall(r"20[0-9]{2}", rel))
        with (folder/name).open(encoding="utf-8-sig",newline="") as f:
            reader = csv.reader(f)
            header = [s.strip("[]") for s in next(reader)]
            if len(set(header)) != len(header) or header[8:12] != COLUMNS:
                raise ValueError(name)
            for n, row in enumerate(reader,2):
                if len(header)!=len(row):
                    raise ValueError((name,n))
                r = dict(zip(header,row))
                month, y = r["Mês/Ano"].split("/")
                month = {"out":"10","nov":"11","dez":"12"}.get(month,month)
                key = r["Poço"]
                period = f"{year}-{month}"
                if (not key or y!=year or r["Ano"]!=year or not re.fullmatch("0[1-9]|1[0-2]",month)
                        or period>date.today().isoformat()[:7] or r["Ambiente"]!={"M":"MAR","T":"TERRA"}[area]
                        or sources[area].setdefault(period,name)!=name):
                    raise ValueError((name,n))
                if not any(row[8:12]):
                    audit["no_production_columns"] += 1
                    continue
                months = series[(key,area)]
                if period in months:
                    if months[period] is not None:
                        audit["multiple_volume_rows"] += 1
                    months[period] = None
                else:
                    months[period] = [n]+[number(x) for x in row[8:12]]
    return {k:{m:v for m,v in seq.items() if v is not None} for k,seq in series.items()}, sources


STATE_URL = "https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/ppgn-el/"
STATE_FILES = {"bro": ("producao-petroleo-m3.csv", "PETRÓLEO", "m³"),
               "brg": ("producao-gas-natural-1000m3.csv", "GÁS NATURAL", "1000 m³")}
MONTHS = "JAN FEV MAR ABR MAI JUN JUL AGO SET OUT NOV DEZ".split()


def state_series(get, confirmed, number):
    # Oil export contains placeholders even for future calendar months.
    # Restrict BOTH series to months in the published offshore well reports.
    data = {}
    for code, (file, product, unit) in STATE_FILES.items():
        path = get(code, STATE_URL + file)
        states = {}
        with path.open(encoding="utf-8-sig",newline="") as stream:
            for n, r in enumerate(csv.DictReader(stream,delimiter=";"),2):
                if None in r or None in r.values():
                    raise ValueError((file,n))
                period = f'{int(r["ANO"]):04}-{MONTHS.index(r["MÊS"])+1:02}'
                if period not in confirmed:
                    continue
                state, area = r["UNIDADE DA FEDERAÇÃO"], r["LOCALIZAÇÃO"]
                if not state or area not in ("TERRA","MAR") or r["PRODUTO"] != product:
                    raise ValueError((file,n))
                series = states.setdefault(state,{}).setdefault(area,{})
                if period in series:
                    raise ValueError(("duplicate state record",file,n))
                series[period] = [number(r["PRODUÇÃO"]),n]
        if not states or any(set(seq)!=set(confirmed) for obj in states.values() for seq in obj.values()):
            raise ValueError(("review state coverage",file))
        data[code] = dict(unit=unit,product=product,states=states)
    return dict(schema="anp-state-v1",source="ANP Brasil",country_iso3="BRA",
                columns=["reported monthly volume","CSV record"],series=data)
