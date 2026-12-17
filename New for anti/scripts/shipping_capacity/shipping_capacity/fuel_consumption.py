"""National fuel consumption for the exposure views (해협 노출도 · 봉쇄 시뮬레이터 ⑤).

The simulator shows how much of a country's own use a closure cuts off. The
energy outlook already has coal and gas demand for 15 economies; this fills the
rest of the bulk model's countries from the Energy Institute Statistical Review
as republished by Our World in Data (one CSV on GitHub, no key).

Only coal for now. Values are primary-energy terawatt-hours in the source and
are stored as PJ (x3.6), the unit the outlook uses, so the UI can take either.

    python -m shipping_capacity.fuel_consumption            # fetch and write
    python -m shipping_capacity.fuel_consumption --csv f    # from a local copy
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "bulk_trade_mix.json"
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "fuel_consumption_v1.json"
SOURCE_URL = "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv"
SCHEMA_VERSION = "fuel_consumption_v1"
FUELS = {"coal": "coal_consumption"}   # fuel -> OWID column (TWh)
PJ_PER_TWH = 3.6
MAX_AGE_YEARS = 4                      # older than this is left out rather than shown as current


def countries(config: dict) -> list[str]:
    return [c["iso3"] for c in config["countries"]]


def parse(text: str, isos: list[str], fuels: dict[str, str] = FUELS) -> dict[str, dict]:
    """Latest non-empty year per country and fuel."""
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


def build(latest: dict[str, dict], isos: list[str], now: datetime) -> dict:
    newest = max((v["year"] for fuels in latest.values() for v in fuels.values()), default=None)
    out: dict[str, dict] = {}
    for iso in isos:
        for fuel, v in latest.get(iso, {}).items():
            if newest is not None and v["year"] < newest - MAX_AGE_YEARS:
                continue
            out.setdefault(iso, {})[fuel] = {"year": str(v["year"]), "pj": round(v["twh"] * PJ_PER_TWH, 1)}
    missing = [iso for iso in isos if iso not in out]
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now.isoformat(timespec="seconds"),
        "source": {"name": "Energy Institute Statistical Review of World Energy, via Our World in Data", "url": SOURCE_URL},
        "unit": "PJ (primary energy, from TWh x 3.6)",
        "fuels": sorted(FUELS),
        "latest_year": str(newest) if newest is not None else None,
        "countries": out,
        "missing": missing,
        "note_ko": "Energy Institute 연간 1차 에너지 소비(OWID 재배포)를 PJ로 환산. 에너지 수급 전망에 있는 15개 경제권은 화면에서 그쪽 최신값을 먼저 씁니다.",
    }


def fetch(url: str = SOURCE_URL, timeout: int = 120) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Chokemonitor/1.0 public-reference-collector"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, help="local copy of the OWID energy CSV")
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    isos = countries(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    try:
        text = args.csv.read_text(encoding="utf-8") if args.csv else fetch()
    except Exception as error:  # keep the previous file on a failed fetch
        print(f"fuel consumption fetch failed, keeping previous file: {error}", file=sys.stderr)
        return 0
    payload = build(parse(text, isos), isos, datetime.now(timezone.utc))
    if not payload["countries"]:
        print("no consumption rows parsed, keeping previous file", file=sys.stderr)
        return 0
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {args.output.name}: {len(payload['countries'])} countries, latest {payload['latest_year']}, missing {payload['missing']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
