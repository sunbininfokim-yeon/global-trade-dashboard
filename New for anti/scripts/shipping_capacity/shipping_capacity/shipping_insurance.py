"""해운보험 데이터: JWC Listed Areas + 회랑별 노출액(기존 산출물에서 파생).

Data only, no pricing. Writes ``shipping_insurance_v1.json``:

* ``jwc``: the latest public Joint War Committee circular (JWLA number, date,
  PDF link) and which configured sea areas its text names, each with the
  matched excerpt so a person can check the keyword match.
* ``corridors``: per chokepoint corridor, the container cargo value that
  crosses it (global_trade_mix_v1), the Cape/alternative detour (closures)
  and the PortWatch observed-vs-model ratio, plus whether a JWC listed area
  touches it. Exposure is a measured figure; any premium rate applied to it
  later is an assumption and does not live here.

Fail-closed: a failed JWC fetch keeps the previous ``jwc`` block (marked
stale); with no previous file and no fetch, nothing is written.
"""

from __future__ import annotations

import argparse
import html
import io
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "shipping_insurance.json"
DATA_DIR = ROOT.parents[1] / "public" / "data"
TRADE_MIX_PATH = DATA_DIR / "global_trade_mix_v1.json"
OUTPUT_PATH = DATA_DIR / "shipping_insurance_v1.json"
SCHEMA_VERSION = "shipping_insurance_v1"
UA = "Mozilla/5.0 (compatible; global-trade-dashboard data collector)"

JWLA_RE = re.compile(r"JWLA[\s\-–]*0*(\d{1,3})", re.I)
DATE_RE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(January|February|March|April|May|June|July|August|"
    r"September|October|November|December)\s+(20\d\d)\b", re.I)
HREF_RE = re.compile(r"""href\s*=\s*["']([^"']+)["']""", re.I)


def fetch(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def html_to_text(raw: str) -> str:
    raw = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", raw)
    raw = re.sub(r"(?s)<[^>]+>", " ", raw)
    return re.sub(r"\s+", " ", html.unescape(raw)).strip()


def pdf_pages(data: bytes) -> list[str] | None:
    try:
        from pypdf import PdfReader  # optional: installed in the workflow
    except ImportError:
        return None
    try:
        reader = PdfReader(io.BytesIO(data))
        return [re.sub(r"\s+", " ", p.extract_text() or "") for p in reader.pages]
    except Exception:  # noqa: BLE001 - a broken PDF falls back to page text
        return None


def listing_text(pages: list[str]) -> str:
    """Pages that list areas, not the ones defining their boundaries.

    The boundary pages are coordinate-dense ("Gabon 0°40'S", "Pakistan
    coastline at 25°19'N") and name countries only as reference points.
    A listing page may carry one or two coordinates (Belarus south of 52°30'N).
    """
    keep = [p for p in pages if p.count("°") < 5]
    return " ".join(keep or pages)


def date_near(text: str, circular: str | None) -> str | None:
    for m in re.finditer(rf"{re.escape(circular or 'JWLA')}", text):
        d = DATE_RE.search(text, m.end(), m.end() + 60)
        if d:
            return datetime.strptime(f"{d.group(1)} {d.group(2).title()} {d.group(3)}", "%d %B %Y").date().isoformat()
    return None


def parse_jwc_page(raw_html: str, base_url: str) -> dict[str, Any]:
    """Latest JWLA circular number, its date (if near it) and PDF links."""
    text = html_to_text(raw_html)
    numbers = sorted({int(m.group(1)) for m in JWLA_RE.finditer(text)})
    latest = numbers[-1] if numbers else None
    circular_date = None
    if latest is not None:
        for m in JWLA_RE.finditer(text):
            if int(m.group(1)) == latest:
                d = DATE_RE.search(text, m.end(), m.end() + 200) or DATE_RE.search(text, max(0, m.start() - 200), m.start())
                if d:
                    circular_date = datetime.strptime(f"{d.group(1)} {d.group(2).title()} {d.group(3)}", "%d %B %Y").date().isoformat()
                    break
    pdfs = []
    for href in HREF_RE.findall(raw_html):
        if href.lower().split("?")[0].endswith(".pdf"):
            url = urllib.parse.urljoin(base_url, html.unescape(href))
            if url not in pdfs:
                pdfs.append(url)
    jwla_pdfs = [u for u in pdfs if re.search(r"jwla", u, re.I)]
    latest_pdf = next((u for u in jwla_pdfs if latest is not None and re.search(rf"jwla[\W_]*0*{latest}\b", u, re.I)), None)
    pdf = latest_pdf or (jwla_pdfs[0] if jwla_pdfs else None)
    month = re.search(r"/uploads/(20\d\d)/(\d\d)/", pdf or "")
    return {
        "circular": f"JWLA-{latest:03d}" if latest is not None else None,
        "circular_month": f"{month.group(1)}-{month.group(2)}" if month else None,
        "circular_number": latest,
        "circular_date": circular_date,
        "circulars_seen": [f"JWLA-{n:03d}" for n in numbers],
        "latest_pdf_url": pdf,
        "page_text": text,
    }


def match_areas(text: str, areas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Each configured area: listed if any keyword appears, with an excerpt."""
    out = []
    for area in areas:
        hit = None
        for kw in area["keywords"]:
            m = re.search(rf"\b{re.escape(kw)}\b", text, re.I)
            if m:
                s, e = max(0, m.start() - 120), min(len(text), m.end() + 120)
                hit = {"keyword": kw, "excerpt": text[s:e].strip()}
                break
        out.append({
            "id": area["id"], "name_ko": area["name_ko"], "corridors": area["corridors"],
            "listed": hit is not None, "matched_keyword": hit and hit["keyword"],
            "excerpt": hit and hit["excerpt"], "method": "keyword_match",
        })
    return out


# A listing that limits the country to part of it starts right after the name:
# "Russia within the following areas", "Belarus south of ...", "Guyana, but only ...".
# "Iraq, including all Iraqi offshore oil terminals" adds to a whole listing.
PARTIAL_RE = re.compile(r"^[\s,;:]*(?:and [A-Z][a-z]+ )?(but only|only|within|enclosed|excluding|but excluding|except|(?:south|north|east|west) of)\b", re.I)


def match_countries(text: str, names: dict[str, str], cfg: dict[str, Any], areas: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Countries the circular names. names: ISO3 -> English name (world GeoJSON).

    Sea-area phrases are masked first so "Gulf of Guinea" is not Guinea and
    "Gulf of Oman" is not Oman. Longer names first ("South Sudan" before
    "Sudan"). scope_en is the text up to the next matched name: JWC often
    limits a listing to waters, ports or offshore installations.
    """
    masked = text
    aliases = set(cfg.get("aliases", {}))
    sea_phrases = {k for a in areas for k in a["keywords"] if " " in k and k not in aliases} | {"Gulf of Guinea", "Gulf of Oman", "Gulf of Aden"}
    for kw in sorted(sea_phrases, key=len, reverse=True):
        masked = re.sub(rf"\b{re.escape(kw)}\b", lambda m: "#" * len(m.group(0)), masked, flags=re.I)
    candidates = {n: iso for iso, n in names.items() if n}
    candidates.update(cfg.get("aliases", {}))
    exclude = set(cfg.get("exclude_iso3", []))
    hits = []
    for label in sorted(candidates, key=len, reverse=True):
        iso = candidates[label]
        if iso in exclude:
            continue
        for m in re.finditer(rf"\b{re.escape(label)}\b", masked):
            hits.append((m.start(), m.end(), iso, label))
            masked = masked[:m.start()] + "#" * (m.end() - m.start()) + masked[m.end():]
    hits.sort()
    out: dict[str, dict[str, Any]] = {}
    for i, (start, end, iso, label) in enumerate(hits):
        nxt = hits[i + 1][0] if i + 1 < len(hits) else len(text)
        scope = text[start:min(nxt, end + 220)].strip()
        row = out.setdefault(iso, {"iso3": iso, "name_en": label, "scope_en": scope, "partial": False})
        if len(scope) > len(row["scope_en"]):
            row["scope_en"] = scope
        row["partial"] = row["partial"] or bool(PARTIAL_RE.search(text[end:end + 80]))
    return sorted(out.values(), key=lambda r: r["name_en"])


def refine_scope(rows: list[dict[str, Any]], full_text: str, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """The listing page names a country; the boundary pages may limit it
    ("Russia within the following areas: ..."). A listing reached through a
    sub-national alias (Cabo Delgado) is partial by definition."""
    partial_aliases = set(cfg.get("partial_aliases", []))
    for row in rows:
        if row["name_en"] in partial_aliases:
            row["partial"] = True
        for m in re.finditer(rf"\b{re.escape(row['name_en'])}\b", full_text):
            if PARTIAL_RE.search(full_text[m.end():m.end() + 80]):
                row["partial"] = True
                row["scope_en"] = full_text[m.start():m.end() + 220].strip()
                break
    return rows


def country_names(url: str, fetcher: Callable[[str], bytes]) -> dict[str, str]:
    geo = json.loads(fetcher(url))
    return {str(f.get("id")): (f.get("properties") or {}).get("name", "") for f in geo.get("features", []) if f.get("id") not in (None, "-99", "ATA")}


def collect_jwc(cfg: dict[str, Any], fetcher: Callable[[str], bytes] = fetch) -> dict[str, Any]:
    page_url = cfg["jwc"]["page_url"]
    page = parse_jwc_page(fetcher(page_url).decode("utf-8", "replace"), page_url)
    text, text_source = page.pop("page_text"), "page"
    country_text = text
    definitions = ""
    if page["latest_pdf_url"]:
        try:
            pages = pdf_pages(fetcher(page["latest_pdf_url"]))
        except Exception as exc:  # noqa: BLE001
            print(f"JWC PDF fetch failed, using page text: {exc}", file=sys.stderr)
            pages = None
        if pages and len(" ".join(pages)) > 200:
            text, text_source = " ".join(pages), "pdf"
            country_text = listing_text(pages)
            definitions = " ".join(p for p in pages if p.count("°") >= 5)
            page["circular_date"] = page["circular_date"] or date_near(text, page["circular"])
    return {
        "status": "ok",
        "source_name": cfg["jwc"]["source_name"],
        "page_url": page_url,
        **page,
        "text_source": text_source,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "areas": [{**a, **area_extras(src, definitions)} for a, src in zip(match_areas(text, cfg["areas"]), cfg["areas"])],
        "listed_countries": _countries(country_text, cfg, fetcher, text),
        "note_ko": "JWC 지정 해역은 보험 계약상 추가 전쟁위험 보험료 협의 대상 해역이라는 뜻이며 요율 자체가 아니다. 키워드 매칭이므로 발췌문으로 확인할 것.",
    }


AREA_FIELDS = ("risk_types", "cover_tier", "cover_note_ko", "background_ko", "listed_since", "notes_as_of", "countries_iso3", "sources")


def area_extras(src: dict[str, Any], definitions: str) -> dict[str, Any]:
    """Config text that travels with an area (editorial, dated), its map
    outline, and the circular's own boundary wording for it when present."""
    out = {k: src[k] for k in AREA_FIELDS if k in src}
    if src.get("sea_polygon"):
        out["sea_polygon"] = src["sea_polygon"]
        out["polygon_basis"] = src.get("polygon_basis", "approx")
    for kw in src.get("definition_keywords", []):
        m = re.search(rf"\b{re.escape(kw)}\b", definitions, re.I)
        if m:
            out["definition_en"] = definitions[m.start():m.start() + 900].strip()
            break
    return out


def _countries(text: str, cfg: dict[str, Any], fetcher: Callable[[str], bytes], full_text: str | None = None) -> list[dict[str, Any]] | None:
    full_text = full_text or text
    ccfg = cfg.get("countries")
    if not ccfg:
        return None
    try:
        names = country_names(ccfg["geojson_url"], fetcher)
    except Exception as exc:  # noqa: BLE001 - areas still ship without countries
        print(f"country names fetch failed: {exc}", file=sys.stderr)
        return None
    return refine_scope(match_countries(text, names, ccfg, cfg["areas"]), full_text, ccfg)


def corridor_exposure(trade_mix: dict[str, Any], areas: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    closures = {c["id"]: c for c in trade_mix.get("closures", [])}
    observed = {c["id"]: c for c in (trade_mix.get("observed_check") or {}).get("corridors", [])}
    rows = []
    for c in trade_mix.get("corridors", []):
        cl, ob = closures.get(c["id"], {}), observed.get(c["id"], {})
        listed = [a["id"] for a in (areas or []) if a["listed"] and c["id"] in a["corridors"]]
        rows.append({
            "id": c["id"], "name_ko": c["name_ko"],
            "cargo_value_usd": c.get("container_core_usd"),
            "cargo_teu_est": c.get("container_core_teu_est"),
            "top_chapters": [{k: t[k] for k in ("hs2", "name_ko", "usd")} for t in c.get("top_chapters", [])[:3]],
            "detour_via_ko": cl.get("via_ko"),
            "detour_extra_nm": cl.get("avg_extra_nm"),
            "detour_extra_days": cl.get("avg_extra_days"),
            "observed_vs_baseline": ob.get("vs_baseline"),
            "observed_latest_date": ob.get("latest_date"),
            "jwc_listed_areas": listed,
        })
    return rows


def build(cfg: dict[str, Any], trade_mix: dict[str, Any], previous: dict[str, Any] | None,
          fetcher: Callable[[str], bytes] = fetch) -> dict[str, Any] | None:
    errors = []
    try:
        jwc = collect_jwc(cfg, fetcher)
        if jwc["circular"] is None:
            raise ValueError("no JWLA circular number found on the page")
    except Exception as exc:  # noqa: BLE001
        errors.append(f"jwc: {exc}")
        jwc = (previous or {}).get("jwc")
        if jwc:
            jwc = {**jwc, "status": "stale"}
    if jwc is None:
        return None
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "status": "ok" if not errors else "partial",
        "trade_mix_generated_at": trade_mix.get("generated_at"),
        "jwc": jwc,
        "corridors": corridor_exposure(trade_mix, jwc.get("areas")),
        "not_collected": {
            "war_risk_premium_pct": "공식 공개 데이터 없음(선박별 견적). 쓰려면 출처 있는 보도치를 가정값으로 따로 둔다.",
            "pi_rates": "선주별 계약, 비공개.",
            "suez_tolls": "수에즈운하청 계산기는 API 없음 — 필요 시 수동 입력.",
        },
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", type=Path, default=CONFIG_PATH)
    ap.add_argument("--trade-mix", type=Path, default=TRADE_MIX_PATH)
    ap.add_argument("--output", type=Path, default=OUTPUT_PATH)
    args = ap.parse_args(argv)
    cfg = json.loads(args.config.read_text())
    trade_mix = json.loads(args.trade_mix.read_text())
    previous = json.loads(args.output.read_text()) if args.output.exists() else None
    out = build(cfg, trade_mix, previous)
    if out is None:
        print("JWC fetch failed and no previous file - nothing written", file=sys.stderr)
        return 1
    args.output.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    j = out["jwc"]
    print(f"{out['status']}: {j.get('circular')} {j.get('circular_date')} ({j.get('text_source')}) errors={out['errors']}")
    print("  countries:", ", ".join(f"{c['iso3']}{'*' if c['partial'] else ''}" for c in (j.get("listed_countries") or [])))
    for a in j["areas"]:
        print(f"  {'LISTED' if a['listed'] else '  -   '} {a['id']:<22} {a['matched_keyword'] or ''}")
    for c in out["corridors"]:
        print(f"  {c['id']:<15} ${(c['cargo_value_usd'] or 0)/1e9:>6.0f}B obs={c['observed_vs_baseline']} jwc={c['jwc_listed_areas']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
