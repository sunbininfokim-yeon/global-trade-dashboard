"""Reserves, output and owners of mines that still lack them, one small batch a day.

For each mine, in this order, stopping when nothing is missing:
  1. company documents that already confirmed another mine of the same owner (documents.json)
  2. Gemini with Google search (AI_STUDIO_API_KEY)
  3. Grok with web search (XAI_API_KEY)

A model only points at a page. This script opens that page itself, needs the figure and the mine's name on it,
then has a model read the page text alone, without seeing the first answer. Both must agree. Whatever fails is
recorded as unverified without its figure; when nothing is published the mine is marked not_found. A site that
refuses us is left alone.

    python search.py --mines 20 --grok 12
"""
import argparse
import html
import io
import json
import os
from pathlib import Path
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from datetime import date
from urllib.parse import urlsplit

import store

HERE = Path(__file__).resolve().parent
DOCS = HERE / "documents.json"
XAI = "https://api.x.ai/v1/responses"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
UA = "Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)"
# Paid price and data services, encyclopedias, and copies of other databases are not originals.
NOT_ORIGINAL = re.compile(r"(?:^|\.)(?:argusmedia|spglobal|fastmarkets|metal|woodmac|crugroup|miningdataonline|wikipedia|gem|mindat|globaldata|statista|scribd|studocu|alamy)\.(?:com|org|wiki|net)$")
NOT_OUTPUT = re.compile(r"guidance|forecast|expected|target|plan(?:ned)?\b|nameplate|capacity|budget", re.I)
UNITS = {"reserves": {"Mt", "kt", "t", "Moz", "koz", "oz", "million short tons", "million lb", "billion lb"},
         "production": {"Mt", "kt", "t", "koz", "oz", "Moz", "short tons", "thousand short tons", "million short tons", "million lb", "thousand lb"}}
TONNES = {"Mt": 1e6, "kt": 1e3, "t": 1, "short tons": .907185, "thousand short tons": 907.185, "million short tons": 907185, "million lb": 453.592, "thousand lb": .453592,
          "billion lb": 453592, "oz": 3.11035e-5, "koz": .0311035, "Moz": 31.1035, "Mtpa": 1e6, "ttpa": 1e3, "ktpa": 1e3}
CATEGORIES = {"proven", "probable", "proven_probable", "measured", "indicated", "inferred", "measured_indicated", "measured_indicated_inferred", "unspecified"}
STOP = set("mine mines complex project the north south east west new old open pit underground coal gold iron copper ore hub operation operations and of de do da el la".split())

ASK = """Find published figures for one mine. Search the web and open the pages.
Mine: {name} ({kind}, {goods}), {country}, near {lat}, {lon}. Owner on file: {owner}.
Needed: {needs}.
Use only originals: the owner's annual report, reserve statement, technical report, stock-exchange filing, or a government register. No news aggregators, encyclopedias or paid databases.
Rules: figures for this mine itself (if the source gives only a group of mines, say so in "scope"). Whole-mine tonnage, not one partner's share. Actual output, never guidance or capacity. Copy numbers and units as printed. Never estimate.
Reply with JSON only:
{{"found": true|false, "sources": [{{"url": "https://...", "title": "...", "publisher": "...", "date": "YYYY-MM", "kinds": ["reserves","production","owners"]}}]}}
At most 4 sources, best first. If nothing is published reply {{"found": false}}."""

READ = """Below is text taken from one document. Report only what this text states about the mine "{name}" ({goods}, {country}). Do not use outside knowledge. Never estimate, add up or convert.
Return JSON:
{{"same_mine": true|false,
 "reserves": [{{"kind": "reserves"|"resources", "commodity": one of {codes}, "value": number, "unit": "Mt|kt|t|Moz|koz|oz|million short tons|million lb|billion lb", "quantity": "ore"|"contained_metal", "category": "proven|probable|proven_probable|measured|indicated|inferred|measured_indicated|measured_indicated_inferred|unspecified", "standard": "JORC|NI 43-101|SK-1300|SAMREC|... or empty if not stated", "as_of": "YYYY-MM", "grade": "as printed or null", "scope": "mine"|"group", "attributable_only": true|false, "quote": "the row or sentence, copied"}}],
 "production": [{{"commodity": one of {codes}, "value": number, "unit": "Mt|kt|t|koz|oz|Moz|short tons|thousand short tons|million short tons|million lb|thousand lb", "year": number, "what": "what was measured, e.g. saleable ore, copper in concentrate", "period": "fiscal period if not a calendar year, else null", "scope": "mine"|"group", "attributable_only": true|false, "actual": true|false, "quote": "copied"}}],
 "owners": [{{"name": "...", "share_pct": number|null, "quote": "copied"}}], "owners_as_of": "YYYY-MM or null"}}
Use an empty list for anything the text does not state for this mine. "actual" is false for guidance, targets, plans or capacity.
TEXT:
{text}"""


class Down(Exception):
    """The model service itself failed; says nothing about the mine."""


def post(url, body, headers, timeout=240):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "User-Agent": UA, **headers})
    for wait in (15, 40, None):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or wait is None:
                raise Down(f"HTTP {e.code} {e.read()[:200].decode('utf-8', 'replace')}") from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
            if wait is None:
                raise Down(type(e).__name__) from None
        time.sleep(wait)


class Models:
    def __init__(self, env=os.environ):
        self.gemini, self.xai = env.get("AI_STUDIO_API_KEY", "").strip(), env.get("XAI_API_KEY", "").strip()
        self.gemini_model, self.grok_model = env.get("GEMINI_MODEL") or "gemini-flash-latest", env.get("GROK_MODEL") or "grok-4-fast"
        self.calls = dict(gemini_search=0, grok_search=0, read=0)

    def _gemini(self, prompt, search):
        body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": {"temperature": 0}}
        if search:
            body["tools"] = [{"google_search": {}}]
        else:
            body["generationConfig"]["responseMimeType"] = "application/json"
        r = post(GEMINI.format(self.gemini_model), body, {"x-goog-api-key": self.gemini})
        parts = ((r.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []
        return "\n".join(p.get("text", "") for p in parts)

    def _grok(self, prompt, search):
        body = {"model": self.grok_model, "input": [{"role": "user", "content": prompt}]}
        if search:
            body["tools"] = [{"type": "web_search"}]
        r = post(XAI, body, {"Authorization": f"Bearer {self.xai}"})
        return "\n".join(c.get("text", "") for o in r.get("output") or [] for c in o.get("content") or [] if isinstance(c, dict))

    def search(self, who, prompt):
        self.calls[f"{who}_search"] += 1
        return parse((self._gemini if who == "gemini" else self._grok)(prompt, True))

    def read(self, prompt):
        self.calls["read"] += 1
        if self.gemini:
            try:
                return parse(self._gemini(prompt, False))
            except Down:
                if not self.xai:
                    raise
        return parse(self._grok(prompt, False))


def parse(text):
    text = re.sub(r"```(?:json)?", "", text or "")
    at = text.find("{")
    while at >= 0:
        try:
            return json.JSONDecoder().raw_decode(text[at:])[0]
        except ValueError:
            at = text.find("{", at + 1)
    return {}


def fold(s):
    s = unicodedata.normalize("NFKD", html.unescape(str(s or ""))).lower()
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).replace("’", "'").split())


def pages(url):
    """(final url, [page text]). A web page is one page."""
    host = urlsplit(url).hostname or ""
    agent = os.environ.get("SEC_USER_AGENT", "").strip() if host.endswith("sec.gov") else ""
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": agent or UA}), timeout=60) as r:
        raw, kind, final = r.read(60_000_000), r.headers.get("content-type", ""), r.geturl()
    if raw[:5] == b"%PDF-" or "pdf" in kind:
        from pypdf import PdfReader

        def words(page):
            try:
                return page.extract_text() or ""
            except Exception:  # noqa: BLE001 -- one oversized or broken page must not lose the rest
                return ""
        return final, [words(p) for p in PdfReader(io.BytesIO(raw)).pages[:600]]
    text = re.sub(r"(?is)<(script|style|noscript|svg)\b.*?</\1>", " ", raw.decode("utf-8", "replace"))
    text = re.sub(r"[ \t]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", text)))
    return final, [text[i:i + 9000] for i in range(0, min(len(text), 3_000_000), 8000)]


def tokens(name, owners=()):
    """Words that single the mine out: its name without the owner's name and general words."""
    own = {w for o in owners for w in re.findall(r"[a-z0-9]+", fold(o))}
    words = [w for w in re.findall(r"[a-z0-9']+", fold(re.sub(r"\([^)]*\)", " ", name))) if w not in STOP]
    return [w for w in words if w not in own] or words


def names_mine(text, words):
    low = fold(text)
    return bool(words) and all(re.search(rf"(?<![a-z0-9]){re.escape(w)}(?![a-z0-9])", low) for w in words)


def prints(text, value):
    """Is the number printed there, in any usual style (1,234.5 / 1 234,5 / 1234.5)?"""
    want = f"{value:.6f}".rstrip("0").rstrip(".")
    whole, _, frac = want.partition(".")
    group = r"[,.\s\u00a0\u202f']?".join([whole[max(0, i - 3):i] for i in range(len(whole), 0, -3)][::-1])
    tail = rf"[.,]{frac}0*" if frac else r"(?:[.,]0+)?"
    return bool(re.search(rf"(?<![\d.,]){group}{tail}(?![\d]|[.,]\d)", text))


def passages(sheets, words, kinds, limit=24000):
    """The pages that name the mine and speak of what is missing, best first."""
    cue = dict(reserves=r"reserve|resource|proven|proved|probable|jorc", production=r"production|produced|output|tonnes|shipments", owners=r"own|interest|joint venture|%")
    scored = [(sum(len(re.findall(cue[k], p, re.I)) for k in kinds) + 3 * bool(re.search(r"\d", p)), n) for n, p in enumerate(sheets) if names_mine(p, words)]
    out, used = [], 0
    for _, n in sorted(scored, reverse=True):
        if used + len(sheets[n]) > limit and out:
            break
        out.append(n)
        used += len(sheets[n])
    return sorted(out)


def month(s):
    s = str(s or "")
    return s if re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", s) else None


def known_tonnes(f):
    """Largest recent output on file, to catch a wrong unit or the wrong mine."""
    got = [m["value"] * TONNES[m["unit"]] for m in f.get("metrics") or [] if m["kind"] == "production" and m.get("value") and m["unit"] in TONNES]
    return max(got, default=None)


def accept(answer, f, kinds, text, source, today, groups=False):
    """Rows of the reader's answer that hold up against the page itself, and why the others did not."""
    good, why = {}, {}
    if not isinstance(answer, dict) or not answer.get("same_mine"):
        return good, {k: "원문이 이 광산을 말하는지 확인되지 않음" for k in kinds}
    codes = set(f["commodities"])
    def usable(m, kind):
        v = m.get("value")
        if not isinstance(v, (int, float)) or isinstance(v, bool) or v <= 0 or m.get("unit") not in UNITS[kind]:
            return "값이나 단위를 읽지 못함"
        if m.get("commodity") not in codes:
            return "다른 품목"
        if m.get("attributable_only"):
            return "한 회사의 몫만 적은 값"
        if m.get("scope") != "mine" and not (groups and m.get("scope") == "project" and m.get("basis")):
            return "여러 광산을 합친 값"
        return None if prints(text, v) else "원문에서 숫자를 찾지 못함"
    if "reserves" in kinds:
        for m in answer.get("reserves") or []:
            bad = usable(m, "reserves")
            if not bad and (m.get("kind") not in ("reserves", "resources") or m.get("quantity") not in ("ore", "contained_metal") or m.get("category") not in CATEGORIES):
                bad = "구분이 분명하지 않음"
            if not bad and (not month(m.get("as_of")) or m["as_of"] > today.isoformat()[:7] or not str(m.get("standard") or "").strip()):
                bad = "기준일이나 산정 기준이 없음"
            if bad:
                why.setdefault("reserves", bad)
                continue
            good.setdefault("reserves", []).append(dict(kind=m["kind"], commodity=m["commodity"], value=m["value"], unit=m["unit"], quantity=m["quantity"], grade=str(m["grade"])[:60] if m.get("grade") else None,
                                                        category=m["category"], standard=str(m["standard"])[:60], as_of=m["as_of"], basis=m.get("basis") if groups and m.get("basis") else "회사 보고 매장량·자원량", scope=m["scope"], source=source))
    if "production" in kinds:
        base = known_tonnes(f)
        for m in answer.get("production") or []:
            bad = usable(m, "production")
            what, year = str(m.get("what") or "").strip(), m.get("year")
            if not bad and (not m.get("actual") or not what or NOT_OUTPUT.search(what)):
                bad = "실적이 아닌 값"
            if not bad and (type(year) is not int or not store.RECENT <= year <= today.year or not re.search(rf"{year}|\b(?:FY|CY)?'?{year % 100:02d}\b", text)):
                bad = "연도가 분명하지 않음"
            if not bad and base and f["facility_type"] != "metal_mine" and not .1 <= m["value"] * TONNES[m["unit"]] / base <= 10:
                bad = "기존 값과 10배 넘게 차이"
            if bad:
                why.setdefault("production", bad)
                continue
            good.setdefault("production", []).append(dict(commodity=m["commodity"], value=m["value"], unit=m["unit"], year=year, reporting_period=str(m["period"])[:60] if m.get("period") else None,
                                                          basis=what[:120], scope="mine", source=source))
    if "owners" in kinds:
        rows, as_of = [o for o in answer.get("owners") or [] if o.get("name")], month(answer.get("owners_as_of")) or month(source.get("date"))
        shares = [o.get("share_pct") for o in rows]
        if not rows:
            pass
        elif not as_of or int(as_of[:4]) < today.year - 2:
            why["owners"] = "기준일이 없거나 오래됨"
        elif not all(fold(o["name"]) in fold(text) for o in rows) or any(s is not None and not (isinstance(s, (int, float)) and 0 < s <= 100 and prints(text, s)) for s in shares) or sum(s or 0 for s in shares) > 100.01:
            why["owners"] = "원문에서 회사 이름이나 지분을 찾지 못함"
        else:
            good["owners"] = [[o["name"], o.get("share_pct")] for o in rows]
            good["owners_as_of"] = as_of
            good["owners_source"] = source
    for k in ("reserves", "production"):  # the same row read twice
        if k in good:
            good[k] = list({json.dumps(m, sort_keys=True): m for m in good[k]}.values())[:12]
    return good, why


def usable_url(url):
    host = (urlsplit(str(url)).hostname or "").lower()
    return str(url).startswith("https://") and "." in host and not NOT_ORIGINAL.search(host)


def try_source(f, src, kinds, words, models, today, fetch=pages):
    """One document. (accepted rows, reasons, final url)"""
    url = str(src.get("url") or "")
    try:
        url, sheets = fetch(url)
    except Exception as e:  # noqa: BLE001 -- any refusal or broken file: leave the site alone
        return {}, {k: "원문을 열지 못함" for k in kinds}, url
    if not usable_url(url):
        return {}, {k: "원문이 아닌 사이트" for k in kinds}, url
    picked = passages(sheets, words, kinds)
    if not picked:
        return {}, {k: "원문에 이 광산 이름이 없음" for k in kinds}, url
    text = "\n\n".join(sheets[n] for n in picked)[:30000]
    source = dict(title=str(src.get("title") or "")[:160] or url.rsplit("/", 1)[-1], publisher=str(src.get("publisher") or urlsplit(url).hostname)[:80], url=url, date=month(src.get("date")))
    answer = models.read(READ.format(name=f["name"], goods=", ".join(f["commodities"]), country=f["country_iso3"], codes=json.dumps(f["commodities"]), text=text))
    good, why = accept(answer, f, kinds, text, source, today)
    return good, why, url


def owner_keys(f, owned):
    names = [o["name"] for o in f.get("owners") or []] + [n for n, _ in owned.get(f["id"], [])]
    drop = r"\b(?:ltd|limited|inc|corp|corporation|co|company|plc|llc|jsc|pjsc|sa|pty|group|mining|minerals?|resources?|iron|ore|the|of)\b"
    return [k for k in dict.fromkeys(" ".join(re.sub(drop, " ", fold(re.sub(r"[^\w\s]", " ", n))).split()) for n in names) if len(k) > 2]


def work(f, kinds, docs, owned, models, grok_left, today, fetch=pages):
    """Everything found for one mine and the state of each kind asked for."""
    owners = [o["name"] for o in f.get("owners") or []] + [n for n, _ in owned.get(f["id"], [])]
    words, keys = tokens(f["name"], owners), owner_keys(f, owned)
    rec, why, tried, left = {}, {}, set(), list(kinds)
    def take(src):
        nonlocal left
        url = str(src.get("url") or "")
        if not left or url in tried or not usable_url(url):
            return
        tried.add(url)
        good, bad, final = try_source(f, src, left, words, models, today, fetch)
        tried.add(final)
        rec.update(good)
        for k, v in bad.items():
            why.setdefault(k, v)
        if good:
            for k in keys:
                row = dict(url=final, title=src.get("title"), publisher=src.get("publisher"), date=month(src.get("date")))
                docs[k] = [row, *[d for d in docs.get(k, []) if d["url"] != final]][:6]
        left = [k for k in left if k not in rec]
    for k in keys:
        for d in list(docs.get(k, []))[:3]:
            take(d)
    where = f.get("location") or {}
    for who in ("gemini", "grok"):
        if not left or not getattr(models, "gemini" if who == "gemini" else "xai") or who == "grok" and grok_left() <= 0:
            continue
        needs = dict(reserves="ore reserves and mineral resources with date, category and reporting standard", production=f"annual output {today.year - 3}-{today.year - 1}", owners="current owners with shares")
        ask = ASK.format(name=f["name"], kind=f["facility_type"].replace("_", " "), goods=", ".join(f["commodities"]), country=f["country_iso3"], lat=where.get("lat"), lon=where.get("lon"),
                         owner=", ".join(owners[:3]) or "unknown", needs="; ".join(needs[k] for k in left))
        try:
            got = models.search(who, ask)
        except Down as e:
            if who == "grok" or not models.xai:
                raise
            print("  gemini did not answer, going on with grok:", str(e)[:120])
            if "HTTP 40" in str(e):  # no credit or no access: it will not come back during this run
                models.gemini = ""
            continue
        for s in (got.get("sources") or [])[:4] if isinstance(got, dict) else []:
            if isinstance(s, dict):
                take(s)
    day = today.isoformat()
    rec["checked"] = {k: dict(state="found", date=day) if k in rec else dict(state="unverified", date=day, reason=why[k]) if k in why else dict(state="not_found", date=day) for k in kinds}
    return rec


def queue(sites, ups, facts, owned, today):
    """Mines to look at, big and working ones first, the three mine types in turn."""
    lanes = {t: [] for t in store.MINES}
    for f in sites:
        if f["facility_type"] not in lanes or not tokens(f["name"]):
            continue
        # The metal mine source gives no status at all; its own confidence grade says which entries are only old workings.
        status = (ups.get(f["id"]) or {}).get("status") or f["status"]
        if status not in ("operating", "development") and not (status == "unknown" and (f.get("detail") or {}).get("confidence") == "High"):
            continue
        fact = facts.get(f["id"], {})
        kinds = store.due(fact, store.missing(f, ups.get(f["id"]), fact, owned), today)
        if kinds:
            known = bool(f.get("owners") or f["id"] in owned)
            lanes[f["facility_type"]].append(((status == "operating") * 2 + known, known_tonnes(f) or 0, f["id"], f, kinds))
    for rows in lanes.values():
        rows.sort(key=lambda r: (-r[0], -r[1], r[2]))
    out = []
    while any(lanes.values()):
        for t in store.MINES:
            if lanes[t]:
                out.append(lanes[t].pop(0)[3:])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--mines", type=int, default=20)
    ap.add_argument("--grok", type=int, default=12, help="most Grok searches in one run")
    ap.add_argument("--minutes", type=float, default=40)
    ap.add_argument("--only", nargs="*", help="facility ids")
    a = ap.parse_args()
    models, today, start = Models(), date.today(), time.time()
    if not models.gemini and not models.xai:
        print("no AI_STUDIO_API_KEY or XAI_API_KEY: nothing searched")
        return
    sites = list(store.facilities())
    facts, docs = store.found(), store.read(DOCS, {})
    owned = {k: v["owners"] for k, v in store.read(store.DATA / "facility_owners_v1.json", {"facilities": {}})["facilities"].items()}
    owned.update({k: v["owners"] for k, v in facts.items() if v.get("owners") and k not in owned})
    todo = [q for q in queue(sites, store.updates(), facts, owned, today) if not a.only or q[0]["id"] in a.only]
    print("mines waiting", len(todo))
    down, last = 0, ""
    for f, kinds in todo[:a.mines]:
        if time.time() - start > a.minutes * 60:
            break
        try:
            rec = work(f, kinds, docs, owned, models, lambda: a.grok - models.calls["grok_search"], today)
            down = 0
        except Down as e:  # leave the mine unmarked so that it comes up again
            print("  service", f["name"], e)
            down, last = down + 1, str(e)
            if down == 3:
                break
            continue
        old = facts.get(f["id"], {})
        facts[f["id"]] = {**old, **rec, "checked": {**(old.get("checked") or {}), **rec["checked"]}}
        print(" ", f["id"], f["name"], {k: (c["state"], c.get("reason", "")) for k, c in rec["checked"].items()})
    index = store.save(facts, {f["id"]: f["country_iso3"] for f in sites})
    DOCS.write_text(json.dumps(docs, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("calls", models.calls, index["totals"])
    if down == 3:
        if "HTTP 40" in last:  # no credit or no key: known, and nothing here can mend it
            print("::warning::찾기 단계가 쉬었습니다. AI 크레딧이나 키를 확인하세요: " + " ".join(last.split())[:160])
        else:
            sys.exit("the model services did not answer three times in a row")


if __name__ == "__main__":
    main()
