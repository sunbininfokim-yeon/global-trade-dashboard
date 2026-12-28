"""Verified point inventory, source-coordinate register and national monthly series."""
import argparse
import csv
from collections import Counter, defaultdict
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent/k) for k in ("resource_monitor", "energy_production")]
from fetch_gem import CACHE, DATA
from geo import boundaries
import monthly
import volumes
from build_anp import number

SGC = "https://services1.arcgis.com/Og2nrTKe5bptW02d/arcgis/rest/services/Banco_de_Informaci%C3%B3n_Petrolera_Pozos/FeatureServer/0"
TH = "https://catalog.dmf.go.th/dataset/b028255d-acfb-4866-9561-20be1d191323/resource/c20b673b-73de-427c-a83c-f3189324268d/download/2026-exploration-well.csv"
MAP = {"COLOMBIA":"COL", "VENEZUELA":"VEN", "ECUADOR":"ECU"}
FIELDS = "FID,UWI,WELL_NAME,WELL_COUNT,FIELD_ABRE,WELL_LONGI,WELL_LATIT,WELL_STA_1,WELLTYPE,OPERATOR_W"
COUNT = SGC+"/query?where=1%3D1&returnCountOnly=true&f=json"


def page(i):
    return (SGC+"/query?where=1%3D1&outFields="+FIELDS+"&outSR=4326&orderByFields=FID&resultOffset="
            +str(2000*i)+"&resultRecordCount=2000&f=json")


def write(path, obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    data = json.dumps(obj,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n"
    path.write_text(data,encoding="utf-8")


def sgc(files, world, out):
    n = json.loads(files("cn",COUNT).read_bytes())["count"]
    if not 0 < n < 100000:
        raise ValueError("review SGC count")
    rejected = defaultdict(list)
    audit = Counter()
    shards = defaultdict(list)
    seen = set()
    last = -1
    for i in range((n+1999)//2000):
        doc = json.loads(files(f"co{i}",page(i)).read_bytes())
        if (doc["spatialReference"]["wkid"]!=4326 or doc["objectIdFieldName"]!="FID"
                or len(doc["features"])!=min(2000,n-i*2000)):
            raise ValueError(("SGC pagination or CRS",i))
        for feature in doc["features"]:
            a,g = feature["attributes"],feature["geometry"]
            fid = a["FID"]
            if fid<=last or not a["WELL_NAME"].strip() or not a["UWI"].strip():
                raise ValueError(("SGC identity",fid))
            last = fid
            iso = MAP[a["WELL_COUNT"]]
            # UWI is not unique. Use the original layer feature ID and keep UWI separately.
            if (abs(g["x"]-a["WELL_LONGI"])>0.00001 or abs(g["y"]-a["WELL_LATIT"])>0.00001):
                rejected["geometry_attribute_conflict"].append(fid)
                continue
            loc = dict(lon=round(g["x"],5),lat=round(g["y"],5),accuracy="unknown",setting="unknown")
            status,detail = world.check(iso,loc,15)
            if status not in ("ok","near_border"):
                rejected[status].append(dict(fid=fid,iso=iso,**detail))
                continue
            audit[status] += 1
            ident = f"sgc:{fid}"
            seen.add(ident)
            k = f"{iso}/{fid%16:x}.json"
            shards[k].append(dict(id=ident,uwi=a["UWI"],country_iso3=iso,name=a["WELL_NAME"],
                facility_type="well", field=a["FIELD_ABRE"].strip() or None,location=loc,geo_check=status,
                status_raw=a["WELL_STA_1"].strip() or None,operator=a["OPERATOR_W"].strip() or None,owners=None,
                type_raw=a["WELLTYPE"].strip() or None,source_page=i))
    if len(seen)+sum(map(len,rejected.values()))!=n:
        raise ValueError("SGC incomplete")
    for k,v in shards.items():
        write(out/k,v)
    write(out/"index.json",dict(schema="sgc-wells-v1",source="Servicio Geológico Colombiano",
        dataset="Banco de Información Petrolera: Pozos",license="CC BY 4.0",
        url="https://www.arcgis.com/home/item.html?id=55f871d861624b9996e865349ef67253",
        release="2022-10",changes="Selected fields, checked and rounded WGS84 geometry. Historical inventory.",
        records=n,geo=audit,excluded=rejected,shards={k:len(v) for k,v in sorted(shards.items())}))
    print("SGC",n,audit,{k:len(v) for k,v in rejected.items()})


def dms(s,limit):
    parts = s.split()
    if len(parts)!=3 or not all(re.fullmatch("[0-9]+(?:[.][0-9]+)?",p) for p in parts):
        return False
    d,m,sec = map(float,parts)
    return d.is_integer() and m.is_integer() and 0<d<limit and 0<=m<60 and 0<=sec<60


def thailand(path,out):
    # The drilling CSV does not identify the datum. No decimal WGS84 points from it.
    keys = defaultdict(list)
    with path.open(encoding="cp874",newline="") as stream:
        for n,r in enumerate(csv.DictReader(stream),2):
            if (not r["WELL_NAME"].strip() or not r["BLOCK"].strip()
                    or r["AREA"] not in ("Onshore","Offshore") or None in r or None in r.values()):
                raise ValueError(("THA row",n))
            keys[r["BLOCK"],r["WELL_NAME"]].append((r["LAT"],r["LONG_"],r["AREA"],n))
    audit = Counter()
    shards = defaultdict(list)
    for (block,name), rows in keys.items():
        lat,lon,area,n = rows[0]
        if len({r[:3] for r in rows})>1:
            audit["conflicting_coordinates"] += 1
            continue
        if not (dms(lat,90) and dms(lon,180)):
            audit["invalid_dms"] += 1
            continue
        shards[f"{n%8:x}.json"].append([block,name,lat,lon,area,[x[3] for x in rows]])
    if len(shards)!=8:
        raise ValueError("THA empty register")
    for k,v in shards.items():
        write(out/k,v)
    write(out/"index.json",dict(schema="dmf-drilling-register-v1",country_iso3="THA",
        dataset="Department of Mineral Fuels, Thailand / exploration-well",
        url="https://catalog.dmf.go.th/en/dataset/exploration-well",license="Open Data Common",
        terms="https://data.go.th/en/pages/about-open-data",map_ready=False,reason="unverified geodetic datum",
        columns=["BLOCK","WELL_NAME","LAT DMS","LONG_ DMS","AREA","CSV records"],
        excluded=audit,shards={k:len(v) for k,v in sorted(shards.items())}))
    print("THA register",sum(map(len,shards.values())),audit)


def build(folder, out, cache, online):
    inputs = {}
    def get(name,url):
        path = folder/name
        if online:
            subprocess.run(["curl","-fsSL","--compressed","--proto","=https","--max-time","300","--retry","2",
                            url,"-o",str(path)],check=True)
        raw = path.read_bytes()
        inputs[name]=dict(url=url,bytes=len(raw),sha256=sha256(raw).hexdigest(),collected=date.today().isoformat())
        return path
    eia = monthly.production(get("eiao",monthly.URL))
    print("Monthly EIA",len(eia["countries"]),sum(map(len,eia["countries"].values())))
    write(out/"energy_production/monthly_v1.json",eia)
    sgc(get, boundaries(cache),out/"wells/SGC")
    thailand(get("thcsv",TH),out/"wells/THA")
    bra_index = out/"wells/BRA/index.json"
    if not bra_index.exists():
        bra_index = DATA.parent/"wells/BRA/index.json"
    bra = json.loads(bra_index.read_bytes())
    states = volumes.state_series(get, bra["volume_sources"]["M"], number)
    write(out/"energy_production/BRA_states_v1.json",states)
    links = volumes.catalog_links(get("brindex",volumes.CATALOG).read_text())
    if set(links)!=set(volumes.INPUTS.values()):
        raise ValueError(("Review new ANP volume files",set(links)^set(volumes.INPUTS.values())))
    inputs["brindex"]["links"] = links
    write(out/"wells/coverage_v1.json",dict(inputs=inputs,
          sources={"eiao":"EIA monthly crude oil","co":"Servicio Geológico Colombiano",
                   "bro":"ANP Brazil state petroleum","brg":"ANP Brazil state gas",
                   "thcsv":"Thailand DMF exploration-well","brindex":"ANP catalogue"}))


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--offline",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cache",type=Path,default=CACHE)
    a=p.parse_args()
    with TemporaryDirectory() as tmp:
        build(a.offline or Path(tmp),a.out,a.cache,not a.offline)
