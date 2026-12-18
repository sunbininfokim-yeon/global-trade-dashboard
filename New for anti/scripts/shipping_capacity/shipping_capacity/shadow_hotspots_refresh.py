"""Monthly refresh of the shadow-fleet hotspot cards from new reports (해운 › 그림자 선대).

The curated file public/data/shadow_hotspots_v1.json is never touched. For each
hotspot an LLM with web search (Grok via XAI_API_KEY, else Gemini via
AI_STUDIO_API_KEY) is asked for figures published after the card's latest
source. Its answer is only kept when this script can open at least one cited
page itself, find the quoted sentence on it, and find the headline's number in
that sentence. Kept answers go to public/data/shadow_hotspots_auto_v1.json;
everything else is logged under "rejected" with the reason. No key: skipped.

    XAI_API_KEY=... python -m shipping_capacity.shadow_hotspots_refresh
"""

from __future__ import annotations

import argparse
import html
import io
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT.parents[1] / "public" / "data"
CURATED_PATH = DATA / "shadow_hotspots_v1.json"
OUTPUT_PATH = DATA / "shadow_hotspots_auto_v1.json"
SCHEMA_VERSION = "shadow_hotspots_auto_v1"
UA = {"User-Agent": "Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)"}
XAI_URL = "https://api.x.ai/v1/responses"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def http_json(url: str, body: dict, headers: dict, timeout: int = 240) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST", headers={"Content-Type": "application/json", **UA, **headers})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def ask_grok(prompt: str, key: str) -> str:
    model = os.environ.get("GROK_MODEL", "grok-4-fast")
    resp = http_json(XAI_URL, {"model": model, "input": [{"role": "user", "content": prompt}], "tools": [{"type": "web_search"}]},
                     {"Authorization": f"Bearer {key}"})
    if isinstance(resp.get("output_text"), str):
        return resp["output_text"]
    texts = [c.get("text", "") for o in resp.get("output") or [] if isinstance(o, dict) for c in o.get("content") or [] if isinstance(c, dict)]
    return "\n".join(t for t in texts if t)


def ask_gemini(prompt: str, key: str) -> str:
    model = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
    resp = http_json(GEMINI_URL.format(model=model) + f"?key={key}",
                     {"contents": [{"parts": [{"text": prompt}]}], "tools": [{"google_search": {}}]}, {})
    parts = ((resp.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
    return "\n".join(p.get("text", "") for p in parts)


def provider() -> tuple[str, Callable[[str], str]] | None:
    if os.environ.get("XAI_API_KEY", "").strip():
        key = os.environ["XAI_API_KEY"].strip()
        return "grok", lambda p: ask_grok(p, key)
    if os.environ.get("AI_STUDIO_API_KEY", "").strip():
        key = os.environ["AI_STUDIO_API_KEY"].strip()
        return "gemini", lambda p: ask_gemini(p, key)
    return None


def since_of(h: dict) -> str:
    dates = [str(s.get("date") or "") for s in h.get("sources") or []]
    return max([d for d in dates if d] or ["2026-01"])


def prompt_for(h: dict, origins: dict) -> str:
    return f"""You track sanctions-evasion shipping (shadow fleets, ship-to-ship transfers, arms and contraband by sea).
Area: {h['name_ko']} (lon/lat {h['coordinates']}). Sanctioned parties: {', '.join(origins.get(o, o) for o in h['origins'])}.
Cargo: {h['cargo_ko']}. Flow: {h['flow_ko']}.
Our latest figure: "{h['headline_ko']}" ({h['period']}), from sources dated up to {since_of(h)}.

Search the web for reports, data releases or news published AFTER {since_of(h)} with a NEW quantitative figure for this area
(volumes, number of transfers, vessels involved, seizures, share of exports) or a new origin/destination of the cargo.
Prefer research institutes, ship-tracking firms, governments, and major wire services. Open each page you cite.

Reply with JSON only, no prose:
{{"found": true|false,
  "headline_ko": "one-line Korean summary with the number",
  "period": "period the number covers",
  "detail_ko": "2-3 Korean sentences of context",
  "flows": [{{"from_ko": "...", "to_ko": "...", "cargo_ko": "..."}}],
  "sources": [{{"org": "...", "title": "...", "date": "YYYY-MM-DD", "url": "https://...", "quote": "one sentence copied verbatim from the page, containing the number"}}]}}
If nothing newer exists, reply {{"found": false}}."""


def extract_json(text: str) -> dict | None:
    text = re.sub(r"```(?:json)?", "", text or "")
    start = text.find("{")
    while start >= 0:
        depth = 0
        for i in range(start, len(text)):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    break
        start = text.find("{", start + 1)
    return None


def norm(s: str) -> str:
    s = html.unescape(s or "").lower()
    s = re.sub(r"[‘’‚′]", "'", s)
    s = re.sub(r"[“”„″]", '"', s)
    s = re.sub(r"[‐-―−]", "-", s)
    return re.sub(r"\s+", " ", s).strip()


def page_text(url: str, timeout: int = 40) -> tuple[str, str]:
    """(final URL after redirects, page text). Search-grounding links are redirects that expire."""
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        raw = r.read(8_000_000)
        ctype = r.headers.get("content-type", "")
        final = r.geturl() or url
    if raw[:4] == b"%PDF" or "pdf" in ctype:
        from pypdf import PdfReader
        return final, "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(raw)).pages[:60])
    s = raw.decode("utf-8", "replace")
    s = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", s)
    return final, re.sub(r"<[^>]+>", " ", s)


def numbers(s: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", s or "") if len(n.replace(",", "")) >= 2 or n.isdigit()}


def verify(ans: dict, fetch: Callable[[str], Any] = page_text) -> tuple[list[dict], str]:
    """Sources whose quote is on the page; reason if none or the headline number is unsupported."""
    ok: list[dict] = []
    reasons = []
    for s in ans.get("sources") or []:
        url, quote = str(s.get("url") or ""), norm(str(s.get("quote") or ""))
        if not url.startswith("https://") or len(quote) < 20:
            reasons.append(f"bad source {url[:60]}")
            continue
        try:
            got = fetch(url)
            final, text = got if isinstance(got, tuple) else (url, got)
            text = norm(text)
        except Exception as e:  # noqa: BLE001
            reasons.append(f"fetch failed {url[:60]}: {type(e).__name__}")
            continue
        probe = quote[:160]
        if probe in text or all(chunk in text for chunk in re.split(r"[.;:]\s", probe) if len(chunk) > 15):
            ok.append({**{k: s.get(k) for k in ("org", "title", "date", "quote")}, "url": final if str(final).startswith("https://") else url})
        else:
            reasons.append(f"quote not on page {url[:60]}")
    if not ok:
        return [], "; ".join(reasons) or "no sources"
    head_nums = {n for n in numbers(ans.get("headline_ko", "")) if not re.fullmatch(r"20\d\d", n)}
    quoted = set().union(*(numbers(s["quote"]) for s in ok))
    if head_nums and not head_nums & quoted:
        return [], f"headline numbers {sorted(head_nums)} not in verified quotes"
    return ok, ""


def run(curated: dict, ask: Callable[[str], str], previous: dict, fetch: Callable[[str], Any] = page_text, only: set[str] | None = None) -> dict:
    updates = dict(previous.get("updates") or {})
    rejected, errors = [], []
    for h in curated.get("hotspots") or []:
        if only and h["id"] not in only:
            continue
        try:
            ans = extract_json(ask(prompt_for(h, curated.get("origins") or {})))
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as e:
            errors.append(f"{h['id']}: {e!r}"[:300])
            continue
        if not ans or not ans.get("found"):
            continue
        sources, reason = verify(ans, fetch)
        if not sources:
            rejected.append({"id": h["id"], "headline_ko": str(ans.get("headline_ko", ""))[:200], "reason": reason[:400]})
            continue
        updates[h["id"]] = {
            "headline_ko": str(ans.get("headline_ko", ""))[:300],
            "period": str(ans.get("period", ""))[:80],
            "detail_ko": str(ans.get("detail_ko", ""))[:900],
            "flows": [{k: str(f.get(k, ""))[:80] for k in ("from_ko", "to_ko", "cargo_ko")} for f in (ans.get("flows") or [])[:6] if isinstance(f, dict)],
            "sources": sources,
            "checked_at": datetime.now(timezone.utc).date().isoformat(),
        }
    return {"updates": updates, "rejected": rejected, "errors": errors}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--output", type=Path, default=OUTPUT_PATH)
    parser.add_argument("--only", nargs="*", help="hotspot ids")
    args = parser.parse_args(argv)
    prov = provider()
    if not prov:
        print("no XAI_API_KEY / AI_STUDIO_API_KEY: skipping, previous file kept", file=sys.stderr)
        return 0
    name, ask = prov
    curated = json.loads(CURATED_PATH.read_text(encoding="utf-8"))
    previous = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else {}
    result = run(curated, ask, previous, only=set(args.only) if args.only else None)
    payload = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "provider": name,
        "method_ko": "매달 한 번 LLM(웹 검색)이 해역별로 더 새로운 보고 수치를 찾고, 수집기가 인용 원문 페이지를 직접 열어 인용문과 숫자를 확인한 것만 싣습니다. 손으로 정리한 카드는 바꾸지 않습니다.",
        **result,
    }
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {args.output.name}: {len(result['updates'])} updates, {len(result['rejected'])} rejected, {len(result['errors'])} errors ({name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
