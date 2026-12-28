"""Brazil ANP. Exact ANP well identifier and environment, never field centroids."""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import date
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from pyogrio.raw import read
from pyproj import Transformer
from shapely import from_wkb

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "resource_monitor"))
from fetch_gem import CACHE
from geo import boundaries
from extra_sources import anp_digest
import volumes

OUT = HERE.parents[1] / "public/data/wells/BRA"
WFS = ("https://gishub.anp.gov.br/geoserver/BD_ANP/ows?service=WFS&version=1.0.0&request=GetFeature"
       "&typeName=BD_ANP%3APOCOS_SIRGAS&maxFeatures=40000&outputFormat=SHAPE-ZIP")
BASE = ("https://www.gov.br/anp/pt-br/centrais-de-conteudo/dados-abertos/arquivos/"
        "arquivos-producao-de-petroleo-e-gas-natural-por-poco/2023/producao-")
FILES = {**{k: volumes.PREFIX + rel for k,rel in volumes.INPUTS.items()},
         "wells.zip": WFS, **{f"prod23-{m:02}.zip": BASE+f"{m:02}.zip" for m in range(1,13)}}
FIELDS = "POCO CADASTRO OPERADOR CAMPO SITUACAO TERRA_MAR TIPO_COORD DATUM_HORI".split()


def number(raw):
    if not raw:
        return None
    if raw.startswith(","):
        raw = "0" + raw
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:[.][0-9]{3})+)(?:,[0-9]+)?", raw):
        raise ValueError(raw)
    return float(raw.replace(".", "").replace(",", "."))


def monthly(path, period, audit):
    rows = defaultdict(list)
    with ZipFile(path) as z:
        # Pre-salt repeats offshore records. Read only the two non-overlapping files.
        for kind, area in (("Mar","M"), ("Terra","T")):
            name = period.replace("/", "_") + "_producao_" + kind + ".csv"
            raw = z.read(name)
            try:
                text = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = raw.decode("cp1252")
            reader = csv.reader(io.StringIO(text), delimiter=";")
            h = next(reader)
            if h[2] == "Nome Poço":
                sub = next(reader)
                if (sub[2], h[11], sub[13]) != ("ANP", "Gás Natural (Mm³/dia)", "Gás Total"):
                    raise ValueError(name)
                next(reader)
                start = 4
            elif h[2] == "Nome Poço ANP" and h[13] == "Gás Natural (Mm³/dia) Total":
                start = 2
            else:
                raise ValueError(name)
            if h[7:9] != ["Período", "Óleo (bbl/dia)"]:
                raise ValueError(name)
            for n, r in enumerate(reader, start):
                if not any(r):
                    continue
                if not r[2] or r[7] != period:
                    raise ValueError((name,n,r[:9]))
                rows[r[2]].append((area, n, number(r[8]), number(r[13])))
    audit["ambiguous_well_months"] += sum(len(rr)>1 for rr in rows.values())
    return {k:v[0] for k,v in rows.items() if len(v)==1}


def build(folder, output, cache):
    audit = Counter()
    months = {f"2023-{m:02}":monthly(folder/f"prod23-{m:02}.zip",f"2023/{m:02}",audit)
              for m in range(1,13)}
    reported, periods = volumes.load(folder, audit, number)
    world = boundaries(cache)
    meta, _, points, columns = read(str(folder/"wells.zip"), columns=FIELDS)
    if meta["crs"] != "EPSG:4674" or set(meta["fields"]) != set(FIELDS) or not 0 < len(points) < 40000:
        raise ValueError("ANP schema, CRS or truncation")
    convert = Transformer.from_crs(4674,4326,always_xy=True,allow_ballpark=False)
    shards = defaultdict(list)
    seen = set()
    for pt, values in zip(from_wkb(points), zip(*columns)):
        row = dict(zip(meta["fields"], values))
        key, area = row["POCO"], row["TERRA_MAR"]
        if not key or key in seen or row["DATUM_HORI"] != "SIRGAS2000":
            raise ValueError(key)
        seen.add(key)
        if area not in ("T","M") or row["TIPO_COORD"] != "Definitiva" or pt is None or pt.is_empty:
            audit["excluded_coordinate_or_environment"] += 1
            continue
        history = {}
        for month, reports in months.items():
            if key not in reports:
                continue
            setting, n, oil, gas = reports[key]
            if setting != area:
                audit["environment_conflict_months"] += 1
                continue
            history[month] = [n,oil,gas]
        monthly_volumes = reported.pop((key,area), {})
        if not history and not monthly_volumes and row["SITUACAO"] != "PRODUZINDO":
            audit["outside_scope"] += 1
            continue
        lon, lat = convert.transform(pt.x,pt.y,errcheck=True)
        loc = dict(lon=round(lon,5), lat=round(lat,5), setting="onshore" if area=="T" else "offshore",
                   accuracy="unknown")
        status, detail = world.check("BRA",loc,15)
        audit[status] += 1
        if status == "mismatch":
            audit["excluded_mismatch"] += 1
            continue
        audit["volume_months"] += len(monthly_volumes)
        audit["volume_wells"] += bool(monthly_volumes)
        audit["with_multiple_volume_months"] += len(monthly_volumes)>1
        audit["matched_months"] += len(history)
        audit["with_history"] += bool(history)
        audit["producing"] += row["SITUACAO"] == "PRODUZINDO"
        shard = hashlib.sha256(key.encode()).hexdigest()[0]
        shards[shard].append(dict(id="anp:"+key, name=key, country_iso3="BRA", facility_type="well",
            registration=row["CADASTRO"], location=loc, geo_check=status, field=row["CAMPO"],
            operator=row["OPERADOR"], owners=None, status_raw=row["SITUACAO"], monthly=history, volumes=monthly_volumes))
    audit["excluded_volume_months"] = sum(len(r) for r in reported.values())
    audit["unmatched_well_months"] = sum(len(rr.keys()-seen) for rr in months.values())
    if not audit["matched_months"] or not audit["producing"] or len(shards)!=16:
        raise ValueError(audit)
    inputs = {}
    for file,url in FILES.items():
        raw = (folder/file).read_bytes()
        inputs[file] = dict(url=url,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),
                            collected=date.today().isoformat())
    inputs["wells.zip"]["content_sha256"] = anp_digest((folder/"wells.zip").read_bytes())
    files = {k+".json":sorted(v,key=lambda x:x["id"]) for k,v in shards.items()}
    files["index.json"] = dict(schema="anp-wells-v1",country_iso3="BRA",source="ANP Brasil",
        license_url="https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2016/decreto/d8777.htm",
        inputs=inputs,counts=audit,shards={k:len(files[k]) for k in sorted(files)},
        crs="EPSG:4674 to EPSG:4326, definitive coordinates only",
        scope="PRODUZINDO at snapshot or matched 2023 daily rate or 2024+ monthly volume",
        volume_sources=periods, volume_columns=["CSV record"]+volumes.COLUMNS,
        volume_definition="Monthly volumes. ANP Mm³ means thousand cubic metres. T onshore, M offshore.",
        volume_metadata=[volumes.PREFIX+"metadados-"+k+".docx" for k in ("terra","mar")],
        monthly_columns=["CSV record (Mar for offshore, Terra for onshore)", "Óleo (bbl/dia)",
                         "Gás Natural (Mm³/dia) Total"],
        monthly_key="YYYY-MM, corresponding prod23-MM.zip, no summation or gap filling")
    encoded={k:json.dumps(v,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n" for k,v in files.items()}
    output.mkdir(parents=True,exist_ok=True)
    for k,content in encoded.items():
        (output/k).write_text(content)
    print(len(seen),sum(map(len,shards.values())),dict(audit))


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--offline",type=Path)
    p.add_argument("--out",type=Path,default=OUT)
    p.add_argument("--cache",type=Path,default=CACHE)
    a=p.parse_args()
    with TemporaryDirectory() as tmp:
        folder=a.offline or Path(tmp)
        if not a.offline:
            for file,url in FILES.items():
                subprocess.run(["curl","-fsSL","--proto","=https","--max-time","420","--retry","2",
                                url,"-o",str(folder/file)],check=True)
        build(folder,a.out,a.cache)
