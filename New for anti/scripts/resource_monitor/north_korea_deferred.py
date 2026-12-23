"""Keep the reviewed North Korean source rows for a later stage. Nothing here is read by the app or the builds.

USGS leaves the 2020-2023 iron ore and raw steel rows unmarked, but their only source is the Bank of Korea, whose
North Korean figures are estimates. Those rows are kept as estimates with the reason. EIA gives no estimate flag.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from fetch_gem import CACHE, HERE, SOURCES, verify
from usgs import (COUNTRY, EXCLUDED, NATIONAL_PRODUCTS, country_tables, equity, read, site_product, table)

OUT = HERE / "deferred/PRK.json"
CROSS = {"North Korea": "PRK", "Korea, North": "PRK", "United States": "USA"}
BANK_OF_KOREA = "https://www.bok.or.kr/"
ESTIMATES_TITLE = "Gross domestic product estimates for North Korea in 2024"
REGIONAL = "Cross-check the country label, both maps and every facility before publication."


class Cross(dict):
    def __missing__(self, key):
        return None


def usgs(cache):
    # The shared reader also fills the United States summary table. That part is dropped here.
    data = {iso: {c: dict(production=[], reserves=[], source_estimates=[], facility_refs=[]) for c in NATIONAL_PRODUCTS}
            for iso in ("PRK", "USA")}
    country_tables(cache, Cross(CROSS), data, Counter())
    products = data["PRK"]
    if sum(ESTIMATES_TITLE in line for line in read(cache, "myb_reports").splitlines()) != 1:
        raise ValueError("Review the Bank of Korea reference")
    origin = {r["ObjectID"]: r["Source 1"] for r in table(cache, "myb_production") if r[COUNTRY] == "North Korea"}
    for item in products.values():
        for row in item["production"]:
            if not origin[row["row"]].startswith(BANK_OF_KOREA):
                raise ValueError(("Unmarked North Korean value", row))
            item["source_estimates"].append(dict(row, estimated=True, estimate_origin="Bank of Korea estimates for North Korea",
                                                 origin_url=origin[row["row"]]))
        item["production"] = []
        item["source_estimates"].sort(key=lambda r: (r["year"], r["source"], r["basis"]))
    for r in table(cache, "myb_sites"):
        product = site_product(r) or ("uranium_ore" if r["Level 2 (Commodity)"] == "Uranium" else None)
        if r[COUNTRY] != "North Korea" or not product or EXCLUDED.search(" ".join(r.values())):
            continue
        item = products.setdefault(product, dict(production=[], reserves=[], source_estimates=[], facility_refs=[]))
        item["facility_refs"].append(dict(
            id=r["USGS Facility ID"], row=r["Global Entry"], name=r["Facility Name"], source="myb_sites",
            operator=r["Major Operating Company"] or None, location_text=r["Location Description"] or None,
            type=r["Feature Type"], status_raw=r["Facility Status"], product=r["Level 5 (Form)"] or None, equity=equity(r)))
    return {k: v for k, v in products.items() if any(v.values())}


def eia(folder):
    sys.path.insert(0, str(HERE.parent / "energy_production"))
    try:
        import build_csv
        import monthly
    finally:
        sys.path.pop(0)
    codes = {"KN": ["PRK", "North Korea"]}
    build_csv.CODES = monthly.CODES = codes
    from africa_monthly import CODES, liquids
    annual, national = {"PRK": {}}, {}
    for key, (stem, *_) in build_csv.INPUTS.items():
        info = build_csv.collect(folder / (stem + ".full"), key, annual)
        verify("eia_" + key, (folder / (stem + ".full")).read_bytes())
        national[key] = {k: info[k] for k in ("url", "bytes", "sha256")}
    for entry in annual["PRK"].values():
        for rows in entry.values():
            rows.sort(key=lambda r: r["year"])
    verify("monthly_eiao", (folder / "eiao").read_bytes())
    CODES.setdefault("KN", codes["KN"])
    return dict(inputs=dict(national, monthly={k: SOURCES["monthly_eiao"][k] for k in ("download", "bytes", "sha256")}),
                annual=annual["PRK"], monthly_crude=monthly.production(folder / "eiao")["countries"]["PRK"],
                monthly_ngpl=liquids(folder / "eiao", ("PRK",))["PRK"], monthly_unit="thousand barrels per day")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", type=Path, required=True, help="folder with eiao and the three EIA annual .full files")
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--write-draft", action="store_true")
    args = parser.parse_args()
    doc = dict(schema="north-korea-deferred-v1", country_iso3="PRK", published=False, before_publication=REGIONAL,
               sources={k: {f: SOURCES[k][f] for f in ("dataset", "release", "url", "license", "sha256")}
                        for k in ("myb_production", "myb_sites", "myb_reports", "mcs")},
               usgs=usgs(args.cache), eia=eia(args.offline),
               missing=dict(refineries="Climate TRACE lists no refinery", steo="no series",
                            tungsten="USGS has values, but tungsten is not a product key of the monitor",
                            gem="projects, history and steel units need the GEM workbooks"))
    raw = (json.dumps(doc, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode()
    print("same" if OUT.exists() and OUT.read_bytes() == raw else "changed",
          {k: (len(v["source_estimates"]), len(v["reserves"]), len(v["facility_refs"])) for k, v in doc["usgs"].items()},
          {k: len(v["production"]) for k, v in doc["eia"]["annual"].items()})
    if args.write_draft:
        OUT.parent.mkdir(exist_ok=True)
        OUT.write_bytes(raw)


if __name__ == "__main__":
    main()
