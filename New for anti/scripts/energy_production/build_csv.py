"""Keyless EIA annual production. Only explicitly matched national source rows."""
import argparse
import csv
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "public/data/energy_production/national_v1.json"
BASE = "https://www.eia.gov/international/data/csv/"
CODES = json.loads((HERE / "eia_codes.json").read_text())
INPUTS = {
    "oil": ("petroleum_annual", "crude oil including lease condensate", "MBPD", "thousand barrels per day"),
    "gas": ("naturalgas_annual", "dry natural gas", "BCF", "billion cubic feet"),
    "coal": ("coal-prod_annual", "coal", "MST", "thousand short tons"),
}
# EIA prints no crude oil rows for Kosovo. That is a missing series, not zero output.
ABSENT = {"oil": {"XKX"}}
SKIP = re.compile(r"cedigaz|bn americas|joint oil data|wood mac|rystad|enverus|s&p|platts|enerdata|bnef", re.I)


def collect(path, key, countries):
    stem, product, unit, label = INPUTS[key]
    seen = set()
    skipped = []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for row, r in enumerate(csv.DictReader(fh), 2):
            if None in r or None in r.values():
                raise ValueError(("incomplete row", key, row))
            code = r["FIPSCODE"]
            if code not in CODES or (r["PRODUCT"], r["ACTIVITY"], r["UNIT"]) != (product, "production", unit):
                continue
            iso, name = CODES[code]
            if (r["GEOGRAPHY"].strip(), r["UNIT_DESCRIPTION"], r["FREQUENCY"]) != (name, label, "A"):
                raise ValueError((key, row, name, r))
            year = int(r["DATE"][-4:])
            if year < 2000:
                continue
            if (iso, year) in seen or year > date.today().year:
                raise ValueError((iso, key, year))
            seen.add((iso, year))
            origin, note = r["SOURCE_NAME"].strip(), r["NOTE"].strip()
            raw = r["DATAVALUE_UNROUNDED"].strip()
            if not origin or SKIP.search(origin) or raw in ("", "NA", "--", "w"):
                skipped.append(row)
                continue
            if note not in ("", "Estimated", "Estimate"):
                raise ValueError((row, note))
            value = float(raw)
            if not math.isfinite(value) or value < 0:
                raise ValueError((row, raw))
            entry = countries[iso].setdefault(key, dict(production=[], source_estimates=[]))
            dest = "source_estimates" if note else "production"
            entry[dest].append(dict(year=year, value=value, raw=raw, unit=label, basis=product+" / production",
                                    source="eia_intl", origin=origin, row=row, kind="production", estimated=bool(note)))
    if {i for i, _ in seen} != set(countries) - ABSENT.get(key, set()):
        raise ValueError(("incomplete CSV", key))
    return dict(url=BASE+stem+".csv", bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest(),
                collected=date.today().isoformat(), unit_code=unit, skipped_rows=skipped)


def build(folder, output, online=False):
    countries = {iso: {} for iso, _ in CODES.values()}
    if len(countries) != len(CODES):
        raise ValueError("duplicate ISO")
    inputs = {}
    for key, (stem, *_) in INPUTS.items():
        path = folder/(stem+".full")
        if online:
            subprocess.run(["curl","-fsSL","--compressed","--proto","=https","--retry","2","--max-time","300", BASE+stem+".csv","-o",str(path)],check=True)
        inputs[key] = collect(path, key, countries)
    for iso, obj in countries.items():
        for key, entry in obj.items():
            for seq in entry.values():
                seq.sort(key=lambda x: x["year"])
            entry["status"] = "ok" if entry["production"] or entry["source_estimates"] else "none_in_source"
    meta = dict(dataset="EIA International Energy Statistics", url=BASE, inputs=inputs,
                citation="Source: U.S. Energy Information Administration, International Energy Statistics",
                license_url="https://www.eia.gov/about/copyrights_reuse.php")
    doc = dict(schema="energy-production-national-v1", generated_at=date.today().isoformat(),
               sources={"eia_intl":meta}, countries=countries)
    if output.exists():
        old = json.loads(output.read_bytes())
        for iso, obj in old["countries"].items():
            for key, entry in obj.items():
                def years(e):
                    return {v["year"] for k in ("production","source_estimates") for v in e.get(k,[])}
                if not years(entry) <= years(countries[iso][key]):
                    raise ValueError(("missing previous observations", iso, key))
        if old.get("sources",{}).get("eia_intl",{}).get("inputs"):
            for key, info in inputs.items():
                previous = old["sources"]["eia_intl"]["inputs"][key]
                if info["sha256"] == previous["sha256"]:
                    info["collected"] = previous["collected"]
            if {**doc, "generated_at":old["generated_at"]} == old:
                print("EIA unchanged")
                return
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = output.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n")
    tmp.replace(output)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--offline",type=Path)
    p.add_argument("--out",type=Path,default=OUT)
    args = p.parse_args()
    if args.offline:
        build(args.offline,args.out)
    else:
        with TemporaryDirectory() as d:
            build(Path(d),args.out,True)
