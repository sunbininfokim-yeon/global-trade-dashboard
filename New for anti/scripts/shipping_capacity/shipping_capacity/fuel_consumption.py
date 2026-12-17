"""National consumption for the exposure views (해협 노출도 · 봉쇄 시뮬레이터 ⑤).

The simulator shows how much of a country's own use a closure cuts off or
delays. Two public sources, no keys:

* energy -- coal, gas, oil: Energy Institute Statistical Review as republished
  by Our World in Data (one CSV on GitHub). Primary-energy TWh, stored as PJ.
* grain -- wheat, corn, soybeans domestic consumption (food, feed, crush):
  USDA FAS PSD (Production, Supply and Distribution) CSV downloads, 1000 t,
  stored as tonnes. PSD reports the EU as one block, so EU members get none.

The energy outlook already has coal and gas for 15 economies; the UI uses that
first and this file for everyone else.

    python -m shipping_capacity.fuel_consumption                  # fetch both
    python -m shipping_capacity.fuel_consumption --csv f --psd z  # local copies
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "bulk_trade_mix.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "fuel_consumption_v1.json"
SOURCE_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
PSD_URLS = [
    "https://apps.fas.usda.gov/psdonline/downloads/psd_grains_pulses_csv.zip",
    "https://apps.fas.usda.gov/psdonline/downloads/psd_oilseeds_csv.zip",
]
SCHEMA_VERSION = "fuel_consumption_v1"
FUELS = {"coal": "coal_consumption", "gas": "gas_consumption", "oil": "oil_consumption"}   # OWID columns (TWh)
PJ_PER_TWH = 3.6
MAX_AGE_YEARS = 4                      # older than this is left out rather than shown as current

# PSD commodities that make up the bulk model's "grain" segment (HS 1001, 1005, 1201).
GRAIN_COMMODITIES = {"wheat", "corn", "soybeans", "oilseed, soybean"}
CONSUMPTION_ATTRIBUTES = {"domestic consumption", "total domestic consumption"}
# PSD country names -> ISO3, for the bulk model's countries. EU members are not in PSD.
PSD_NAMES = {
    "china": "CHN", "japan": "JPN", "korea, south": "KOR", "taiwan": "TWN", "indonesia": "IDN",
    "malaysia": "MYS", "vietnam": "VNM", "thailand": "THA", "philippines": "PHL", "singapore": "SGP",
    "india": "IND", "bangladesh": "BGD", "pakistan": "PAK", "saudi arabia": "SAU", "iraq": "IRQ",
    "united arab emirates": "ARE", "kuwait": "KWT", "qatar": "QAT", "oman": "OMN", "turkey": "TUR",
    "turkiye": "TUR", "egypt": "EGY", "united kingdom": "GBR", "norway": "NOR", "russia": "RUS",
    "ukraine": "UKR", "kazakhstan": "KAZ", "kazakstan": "KAZ", "mongolia": "MNG", "guinea": "GIN",
    "south africa": "ZAF", "nigeria": "NGA", "angola": "AGO", "united states": "USA", "canada": "CAN",
    "mexico": "MEX", "brazil": "BRA", "argentina": "ARG", "colombia": "COL", "peru": "PER",
    "chile": "CHL", "australia": "AUS",
}


def countries(config: dict) -> list[str]:
    return [c["iso3"] for c in config["countries"]]


def parse(text: str, isos: list[str], fuels: dict[str, str] = FUELS) -> dict[str, dict]:
    """Latest non-empty year per country and fuel (OWID energy CSV)."""
    wanted = set(isos)
    latest: dict[str, dict] = {}
    for row in csv.DictReader(io.StringIO(text)):
        iso = row.get("iso_code") or ""
        if iso not in wanted:
            continue
        year = int(row["year"])
        for fuel, column in fuels.items():
            raw = (row.get(column) or "").strip()
            if not raw:
                continue
            twh = float(raw)
            have = latest.setdefault(iso, {}).get(fuel)
            if have is None or year > have["year"]:
                latest[iso][fuel] = {"year": year, "twh": twh}
    return latest


def _col(header: list[str], *names: str) -> str | None:
    norm = {re.sub(r"[^a-z]", "", h.lower()): h for h in header}
    for name in names:
        hit = norm.get(re.sub(r"[^a-z]", "", name.lower()))
        if hit:
            return hit
    return None


def parse_psd(texts: list[str], isos: list[str]) -> dict[str, dict]:
    """Wheat + corn + soybeans domestic consumption per country, latest market year
    in which all three it reports are present (PSD CSV: one row per attribute)."""
    wanted = set(isos)
    # (iso, year) -> {commodity: tonnes}
    cells: dict[tuple[str, int], dict[str, float]] = {}
    for text in texts:
        reader = csv.DictReader(io.StringIO(text))
        header = reader.fieldnames or []
        c_com = _col(header, "Commodity_Description")
        c_country = _col(header, "Country_Name")
        c_year = _col(header, "Market_Year")
        c_attr = _col(header, "Attribute_Description")
        c_unit = _col(header, "Unit_Description")
        c_value = _col(header, "Value")
        if not all((c_com, c_country, c_year, c_attr, c_value)):
            raise ValueError(f"unexpected PSD header: {header[:12]}")
        for row in reader:
            com = (row[c_com] or "").strip().lower()
            if com not in GRAIN_COMMODITIES or (row[c_attr] or "").strip().lower() not in CONSUMPTION_ATTRIBUTES:
                continue
            iso = PSD_NAMES.get((row[c_country] or "").strip().lower())
            if iso not in wanted:
                continue
            try:
                value = float(row[c_value])
                year = int(str(row[c_year])[:4])
            except (TypeError, ValueError):
                continue
            unit = (row.get(c_unit) or "(1000 MT)").lower() if c_unit else "(1000 mt)"
            tonnes = value * 1000 if "1000" in unit else value
            key = "soybeans" if "soybean" in com else com
            cells.setdefault((iso, year), {})[key] = tonnes
    latest: dict[str, dict] = {}
    for (iso, year), parts in cells.items():
        have = latest.get(iso)
        # prefer the newest year; PSD's newest is the current projection year
        if have is None or year > have["year"]:
            latest[iso] = {"year": year, "t": sum(parts.values()), "parts": sorted(parts)}
    return latest


def build(latest: dict[str, dict], isos: list[str], now: datetime, grain: dict[str, dict] | None = None) -> dict:
    newest = max((v["year"] for fuels in latest.values() for v in fuels.values()), default=None)
    out: dict[str, dict] = {}
    for iso in isos:
        for fuel, v in latest.get(iso, {}).items():
            if newest is not None and v["year"] < newest - MAX_AGE_YEARS:
                continue
            if v["twh"] <= 0:
                continue
            out.setdefault(iso, {})[fuel] = {"year": str(v["year"]), "pj": round(v["twh"] * PJ_PER_TWH, 1)}
        g = (grain or {}).get(iso)
        if g and g["t"] > 0:
            out.setdefault(iso, {})["grain"] = {"year": f"{g['year']}/{str(g['year'] + 1)[2:]}", "t": round(g["t"]), "parts": g["parts"]}
    missing = {f: [iso for iso in isos if f not in out.get(iso, {})] for f in [*sorted(FUELS), "grain"]}
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now.isoformat(timespec="seconds"),
        "sources": {
            "energy": {"name": "Energy Institute Statistical Review of World Energy, via Our World in Data", "url": SOURCE_URL,
                       "unit": "PJ (primary energy, from TWh x 3.6)", "latest_year": str(newest) if newest is not None else None},
            "grain": {"name": "USDA FAS PSD Online (wheat + corn + soybeans, domestic consumption)", "url": PSD_URLS[0],
                      "unit": "t (marketing year)", "status": "ok" if grain else "not_collected"},
        },
        "source": {"name": "Energy Institute Statistical Review of World Energy, via Our World in Data", "url": SOURCE_URL},
        "unit": "PJ (primary energy, from TWh x 3.6); grain in t",
        "fuels": [*sorted(FUELS), *(["grain"] if grain else [])],
        "latest_year": str(newest) if newest is not None else None,
        "countries": out,
        "missing": missing,
        "note_ko": "석탄·가스·석유는 Energy Institute 연간 1차 에너지 소비(OWID 재배포)를 PJ로, 곡물은 USDA PSD 밀·옥수수·대두 국내 소비(t). USDA는 EU를 한 덩어리로 집계해 EU 회원국 곡물은 없음. 에너지 수급 전망의 15개 경제권은 화면에서 그쪽 석탄·가스를 먼저 씁니다.",
    }


def fetch(url: str = SOURCE_URL, timeout: int = 120) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Chokemonitor/1.0 public-reference-collector"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def unzip_csvs(blob: bytes) -> list[str]:
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        return [z.read(n).decode("utf-8-sig") for n in z.namelist() if n.lower().endswith(".csv")]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, help="local copy of the OWID energy CSV")
    parser.add_argument("--psd", type=Path, nargs="*", help="local PSD zip(s) or csv(s)")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    isos = countries(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    try:
        text = args.csv.read_text(encoding="utf-8") if args.csv else fetch().decode("utf-8")
    except Exception as error:  # keep the previous file on a failed fetch
        print(f"energy consumption fetch failed, keeping previous file: {error}", file=sys.stderr)
        return 0
    grain = None
    try:
        texts: list[str] = []
        if args.psd is not None:
            for path in args.psd:
                texts += unzip_csvs(path.read_bytes()) if path.suffix == ".zip" else [path.read_text(encoding="utf-8-sig")]
        else:
            for url in PSD_URLS:
                texts += unzip_csvs(fetch(url, timeout=300))
        grain = parse_psd(texts, isos) if texts else None
    except Exception as error:  # grain is optional: energy still gets written
        print(f"PSD grain fetch failed, grain left out: {error}", file=sys.stderr)
    payload = build(parse(text, isos), isos, datetime.now(timezone.utc), grain)
    if not payload["countries"]:
        print("no consumption rows parsed, keeping previous file", file=sys.stderr)
        return 0
    if not grain and args.output.exists():   # keep last good grain rather than dropping it
        try:
            old = json.loads(args.output.read_text(encoding="utf-8"))
            for iso, v in old.get("countries", {}).items():
                if "grain" in v:
                    payload["countries"].setdefault(iso, {})["grain"] = v["grain"]
            if any("grain" in v for v in payload["countries"].values()):
                payload["fuels"].append("grain")
                payload["sources"]["grain"]["status"] = "previous"
        except (ValueError, OSError):
            pass
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    counts = {f: sum(1 for v in payload["countries"].values() if f in v) for f in payload["fuels"]}
    print(f"wrote {args.output.name}: {counts}, energy {payload['latest_year']}, grain {payload['sources']['grain']['status']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
