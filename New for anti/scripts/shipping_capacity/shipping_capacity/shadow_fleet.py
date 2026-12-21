"""Shadow fleet figures from the institutions that track it (해운 › 그림자 선대).

Three public sources, no keys, each turned into numbers the dashboard can plot:

* KSE Institute "Russian Shadow Fleet Tracker" -- monthly PDF. The executive
  summary states the month's figures in fixed sentences: shadow tankers' share
  of Russian crude and product volumes, tankers used and the shadow share of
  them, key destinations, unknown destinations, Russian-flag share. Each number
  keeps the sentence it came from.
* CREA Russia Fossil Tracker API (/v0/counter) -- Russian fossil exports by
  commodity and destination country, tonnes per month.
* OpenSanctions consolidated sanctions (targets.simple.csv, schema Vessel) --
  sanctioned vessels counted by programme (Russia, Iran, Venezuela, North Korea,
  terrorism) and by authority (US, EU, UK, Canada, Australia, Switzerland, UN),
  with cumulative designations by month. Only aggregate counts are published;
  OpenSanctions is free for non-commercial use (commercial use needs a licence).

Run in GitHub Actions (the hosts are not reachable from every environment):

    python -m shipping_capacity.shadow_fleet            # fetch all, write JSON
    python -m shipping_capacity.shadow_fleet --months 12
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT.parents[1] / "public" / "data" / "shadow_fleet_v1.json"
SCHEMA_VERSION = "shadow_fleet_v1"
UA = {"User-Agent": "Chokemonitor/1.0 public-reference-collector"}

KSE_MEDIA = [
    "https://sanctions.kse.ua/wp-json/wp/v2/media?search=Shadow%20Fleet%20Tracker&per_page=40&orderby=date&order=desc&_fields=date,source_url,mime_type",
    "https://institute.kse.ua/wp-json/wp/v2/media?search=Shadow%20Fleet%20Tracker&per_page=40&orderby=date&order=desc&_fields=date,source_url,mime_type",
]
CREA_COUNTER = "https://api.russiafossiltracker.com/v0/counter"
OS_TARGETS = "https://data.opensanctions.org/datasets/latest/sanctions/targets.simple.csv"

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MON3 = {k[:3]: v for k, v in MONTHS.items()}


# ---------------------------------------------------------------- KSE

def kse_month_from_url(url: str) -> str | None:
    """The label month in a KSE file name: 'KSE_Shadow_Fleet_Tracker_NOV26.pdf' -> 2026-11,
    'russian_shadow_fleet_tracker_november_2026_eng_december_2026.pdf' -> 2026-11. Only used to
    pick one file per edition; the month the figures describe comes from the text (data_month)."""
    name = url.rsplit("/", 1)[-1].lower()
    m = re.search(r"tracker_(january|february|march|april|may|june|july|august|september|october|november|december)_(20\d\d)", name)
    if m:
        return f"{m.group(2)}-{MONTHS[m.group(1)]:02d}"
    m = re.search(r"tracker_([a-z]{3})(?:[a-z]*)?_?(20\d\d|\d\d)\.pdf$", name)
    if m and m.group(1) in MON3:
        y = m.group(2)
        return f"{'20' + y if len(y) == 2 else y}-{MON3[m.group(1)]:02d}"
    return None


def kse_pdfs(media: list[list[dict]]) -> list[dict]:
    """English tracker PDFs, one per report month (newest upload wins)."""
    out: dict[str, dict] = {}
    for listing in media:
        for item in listing:
            url = item.get("source_url") or ""
            if not url.lower().endswith(".pdf") or "ukr" in url.lower().rsplit("/", 1)[-1]:
                continue
            month = kse_month_from_url(url)
            if not month:
                continue
            if month not in out or (item.get("date") or "") > (out[month].get("date") or ""):
                out[month] = {"month": month, "url": url, "date": item.get("date")}
    return sorted(out.values(), key=lambda x: x["month"])


def _num(s: str) -> float:
    return float(s.replace(",", ""))


KSE_PATTERNS = {
    # 'Shadow tankers accounted for 70% of crude oil and 27% of oil products volumes'
    "crude_share": (r"[Ss]hadow (?:tankers|fleet) accounted for (\d+(?:\.\d+)?)% of crude oil and (\d+(?:\.\d+)?)% of oil products", (1, 2), ("crude_share", "products_share")),
    "share_alt": (r"volume share stood at (\d+(?:\.\d+)?)% for crude oil and (\d+(?:\.\d+)?)% for oil products", (1, 2), ("crude_share", "products_share")),
    "exports_total": (r"Russian seaborne (?:exports of crude oil and oil products|oil exports) (?:increased|decreased|rose|fell|remained|stood).{0,60}?(?:to|at) (?:almost |about |around )?(\d+(?:\.\d+)?) mb/d", (1,), ("exports_total_mbd",)),
    # 2026-07 이후 형식: 원유·제품 합친 그림자 선대 수출량, EU 지정 선박, 유조선 수
    "shadow_exports": (r"Shadow fleet exports (?:increased|decreased|rose|fell|remained)(?: broadly stable)?.{0,20}?(?:to|at) (\d+(?:\.\d+)?) mb/d", (1,), ("shadow_exports_mbd",)),
    "eu_designated": (r"EU-designated fleet (?:increased|decreased|rose|fell|remained).{0,40}?accounting for (\d+)% of total exports and (\d+)% of shadow fleet volumes", (1, 2), ("eu_designated_share_total", "eu_designated_share_of_shadow")),
    "tankers_new": (r"Russia used (\d[\d,]*) unique tankers to export oil, including (\d[\d,]*) \((\d+)%\) shadow (?:fleet tankers|ones), of which (\d[\d,]*) were EU-designated",
                    (1, 2, 3, 4), ("tankers_total", "shadow_tankers", "shadow_tankers_pct", "eu_designated_tankers")),
    "dest_new": (r"China and India remained the main destinations for both the shadow and EU-designated fleets in \w+ \d{4}, jointly accounting for (\d+)% and (\d+)%",
                 (1, 2), ("dest_china_india_shadow_pct", "dest_china_india_eu_pct")),
    "baltic_unknown": (r"while (\d+)% and (\d+)% had unknown destinations", (1,), ("baltic_unknown_shadow_pct",)),
    "exports_crude": (r"Crude oil\s+exports (?:increased|decreased|rose|fell|remained).{0,60}?to (?:almost |about |around )?(\d+(?:\.\d+)?) mb/d", (1,), ("exports_crude_mbd",)),
    "tankers": (r"(\d[\d,]*) unique tankers were used for exports of crude oil, of which (\d+)% belonged to the shadow fleet; (\d[\d,]*) unique tankers were used for exports\s+of oil products \((\d+)% shadow fleet\)",
                (1, 2, 3, 4), ("crude_tankers", "crude_tankers_shadow_pct", "products_tankers", "products_tankers_shadow_pct")),
    "dest": (r"China and India were the key destinations of shadow fleet[–-]transported crude in \w+, with (\d+)% and (\d+)%", (1, 2), ("dest_china_pct", "dest_india_pct")),
    "unknown": (r"unknown destination accounted for (\d+)% of crude oil\s+volumes and (\d+)% of oil product", (1, 2), ("dest_unknown_crude_pct", "dest_unknown_products_pct")),
    "flag": (r"Russian flag share rising from (\d+)% in \w+ \d{4} to (\d+)%", (2,), ("russian_flag_pct",)),
    "pacific": (r"Pacific Ocean ports were the main origin of shadow fleet[–-]transported crude oil, accounting for (\d+)% of all shadow volumes", (1,), ("origin_pacific_pct",)),
    "baltic": (r"Baltic Sea ports ranked second with [\d.]+ mb/d and representing a (\d+)% share", (1,), ("origin_baltic_pct",)),
}


def parse_kse(text: str) -> dict[str, Any]:
    """Figures from a tracker's text, each with the sentence it came from."""
    flat = " ".join(text.split())
    out: dict[str, Any] = {"evidence": {}}
    m = re.search(r"In (January|February|March|April|May|June|July|August|September|October|November|December) (20\d\d), Russian seaborne", flat)
    if m:
        out["data_month"] = f"{m.group(2)}-{MONTHS[m.group(1).lower()]:02d}"
    for key, (pattern, groups, names) in KSE_PATTERNS.items():
        m = re.search(pattern, flat)
        if not m:
            continue
        for g, name in zip(groups, names):
            if name not in out:
                out[name] = _num(m.group(g))
        start = max(0, flat.rfind("•", 0, m.start()))
        out["evidence"][key] = flat[start:m.end() + 40].strip(" •")[:400]
    # 두 형식에 공통인 지표: 원유+제품 전체에서 그림자 선대가 실은 비중
    total, crude = out.get("exports_total_mbd"), out.get("exports_crude_mbd")
    if out.get("shadow_exports_mbd") and total:
        out["shadow_share_total"] = round(out["shadow_exports_mbd"] / total * 100, 1)
    elif total and crude and "crude_share" in out and "products_share" in out and total > crude:
        out["shadow_share_total"] = round((crude * out["crude_share"] + (total - crude) * out["products_share"]) / total, 1)
    return out


# ---------------------------------------------------------------- CREA

def month_ranges(months: int, today: date) -> list[tuple[str, str, str]]:
    """Last `months` complete calendar months: (YYYY-MM, first day, last day)."""
    import calendar
    out = []
    y, m = today.year, today.month
    for _ in range(months):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        last = calendar.monthrange(y, m)[1]
        out.append((f"{y}-{m:02d}", f"{y}-{m:02d}-01", f"{y}-{m:02d}-{last:02d}"))
    return sorted(out)


def parse_crea(rows: list[dict]) -> dict[str, dict[str, float]]:
    """commodity -> destination ISO2 -> tonnes."""
    out: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    for r in rows:
        com = r.get("commodity") or r.get("commodity_group")
        dest = r.get("destination_iso2") or r.get("destination_country") or "?"
        t = r.get("value_tonne")
        if com and isinstance(t, (int, float)) and t > 0:
            out[com][dest] += t
    return {c: dict(d) for c, d in out.items()}


# ---------------------------------------------------------------- OpenSanctions

PROGRAMS = [  # first match wins
    ("russia", re.compile(r"RUS|UKRAINE|RUSSIA|14024|14039|14071|CA-SEMA|AU-VESSELS|EU-MARE", re.I)),
    ("iran", re.compile(r"IRAN|IRGC|13846|13902|13599", re.I)),
    ("venezuela", re.compile(r"VENEZUELA|VEN-|13850|13884", re.I)),
    ("north_korea", re.compile(r"DPRK|NK|1718|NORTH KOREA", re.I)),
    ("terrorism", re.compile(r"TERR|SDGT|13224", re.I)),
]
AUTHORITIES = [
    ("US", re.compile(r"\bUS OFAC\b|OFAC")),
    ("EU", re.compile(r"\bEU Council\b|EU Sanctions Map|EU Financial Sanctions")),
    ("UK", re.compile(r"\bUK\b|HM Treasury|FCDO")),
    ("Canada", re.compile(r"Canadian")),
    ("Australia", re.compile(r"Australian")),
    ("Switzerland", re.compile(r"Switzerland|SECO")),
    ("UN", re.compile(r"UN Security Council")),
]


def vessel_programs(row: dict) -> list[str]:
    hay = f"{row.get('program_ids', '')} {row.get('sanctions', '')}"
    hits = [name for name, rx in PROGRAMS if rx.search(hay)]
    return hits or ["other"]


def vessel_listed(row: dict) -> str | None:
    dates = re.findall(r"(19|20)(\d\d)-(\d\d)-(\d\d)", row.get("sanctions") or "")
    if dates:
        return min(f"{a}{b}-{c}-{d}" for a, b, c, d in dates)
    fs = (row.get("first_seen") or "")[:10]
    return fs or None


def summarize_vessels(rows: list[dict]) -> dict[str, Any]:
    vessels = [r for r in rows if r.get("schema") == "Vessel"]
    by_program: dict[str, int] = defaultdict(int)
    by_authority: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    monthly: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for v in vessels:
        progs = vessel_programs(v)
        main = progs[0]
        by_program[main] += 1
        datasets = v.get("dataset") or ""
        for auth, rx in AUTHORITIES:
            if rx.search(datasets):
                by_authority[auth][main] += 1
        listed = vessel_listed(v)
        if listed:
            monthly[listed[:7]][main] += 1
    # cumulative by programme, from 2022-01 (Russia's invasion) on
    months = sorted(m for m in monthly if m >= "2014-01")
    cumulative, running = [], defaultdict(int)
    for m in sorted(monthly):
        for p, n in monthly[m].items():
            running[p] += n
        if m >= "2022-01":
            cumulative.append({"month": m, **{p: running[p] for p in sorted(running)}})
    return {
        "vessels": len(vessels),
        "by_program": dict(sorted(by_program.items(), key=lambda kv: -kv[1])),
        "by_authority": {a: dict(sorted(d.items(), key=lambda kv: -kv[1])) for a, d in by_authority.items()},
        "designations_by_month": [{"month": m, **dict(monthly[m])} for m in months if m >= "2022-01"],
        "cumulative": cumulative,
    }


# ---------------------------------------------------------------- fetch / build

def fetch(url: str, timeout: int = 120) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def pdf_text(blob: bytes, pages: int = 4) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(blob))
    return "\n".join((p.extract_text() or "") for p in reader.pages[:pages])


def collect_kse(months: int, errors: list[str]) -> list[dict]:
    listings = []
    for url in KSE_MEDIA:
        try:
            listings.append(json.loads(fetch(url)))
        except Exception as e:  # noqa: BLE001
            errors.append(f"kse media {url.split('/')[2]}: {e!r}")
    out = []
    for item in kse_pdfs(listings)[-months:]:
        try:
            text = pdf_text(fetch(item["url"], timeout=180))
            figures = parse_kse(text)
        except Exception as e:  # noqa: BLE001
            errors.append(f"kse pdf {item['month']}: {e!r}")
            continue
        row = {**item, **figures, "month": figures.get("data_month") or item["month"], "label": item["month"]}
        if "crude_share" not in figures and "shadow_exports_mbd" not in figures:   # layout changed: keep the summary
            row["summary_excerpt"] = " ".join(text.split())[:3000]
        out.append(row)
    # one row per data month (a re-upload of the same edition keeps the newest)
    by = {r["month"]: r for r in sorted(out, key=lambda r: r.get("date") or "")}
    return [by[m] for m in sorted(by)]


def collect_crea(months: int, today: date, errors: list[str]) -> list[dict]:
    out = []
    for month, d0, d1 in month_ranges(months, today):
        q = urllib.parse.urlencode({"format": "json", "aggregate_by": "commodity,destination_country", "date_from": d0, "date_to": d1})
        try:
            rows = json.loads(fetch(f"{CREA_COUNTER}?{q}")).get("data", [])
        except Exception as e:  # noqa: BLE001
            errors.append(f"crea {month}: {e!r}")
            continue
        by = parse_crea(rows)
        if by:
            out.append({"month": month, "tonnes": by})
    return out


def collect_sanctions(errors: list[str]) -> dict | None:
    try:
        text = fetch(OS_TARGETS, timeout=600).decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        errors.append(f"opensanctions: {e!r}")
        return None
    return summarize_vessels(list(csv.DictReader(io.StringIO(text))))


def build(kse: list[dict], crea: list[dict], sanctions: dict | None, now: datetime, errors: list[str]) -> dict:
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now.isoformat(timespec="seconds"),
        "kse": {"name": "KSE Institute — Russian Shadow Fleet Tracker (월간 PDF)", "url": "https://sanctions.kse.ua/",
                "definition_ko": "그림자 선대 = 소유·관리·선적이 G7+ 관할권과 연결되지 않고, 국제 P&I 클럽(IG) 보험이 없는 유조선(KSE 정의).",
                "months": kse},
        "crea": {"name": "CREA — Russia Fossil Tracker (러시아 화석연료 수출, 도착국별 톤)", "url": "https://www.russiafossiltracker.com/",
                 "months": crea},
        "sanctions": {"name": "OpenSanctions — 통합 제재 목록의 선박(Vessel)", "url": "https://www.opensanctions.org/datasets/sanctions/",
                      "license_ko": "비상업 무료, 상업적 이용은 라이선스 필요. 여기서는 집계 수치만 씁니다.", **(sanctions or {"status": "not_collected"})},
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--months", type=int, default=12)
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = parser.parse_args(argv)
    now = datetime.now(timezone.utc)
    errors: list[str] = []
    kse = collect_kse(args.months, errors)
    crea = collect_crea(args.months, now.date(), errors)
    sanctions = collect_sanctions(errors)
    payload = build(kse, crea, sanctions, now, errors)
    old = json.loads(args.output.read_text()) if args.output.exists() else {}
    # keep the last good part of anything that failed this time
    if not kse and old.get("kse", {}).get("months"):
        payload["kse"]["months"] = old["kse"]["months"]
    if not crea and old.get("crea", {}).get("months"):
        payload["crea"]["months"] = old["crea"]["months"]
    if sanctions is None and old.get("sanctions", {}).get("vessels"):
        payload["sanctions"] = old["sanctions"]
    if not (payload["kse"]["months"] or payload["crea"]["months"] or payload["sanctions"].get("vessels")):
        print("nothing collected, keeping previous file", file=sys.stderr)
        return 0
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"kse {len(payload['kse']['months'])} months, crea {len(payload['crea']['months'])} months, "
          f"sanctioned vessels {payload['sanctions'].get('vessels')}, errors {len(errors)}")
    for e in errors:
        print("  !", e, file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
