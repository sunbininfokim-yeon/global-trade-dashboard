"""News for each mine, oil field, plant, power station and port.

Headlines come from two places: the snapshot commodity_reports already keeps,
and daily Google News searches (config.json). match.py ties a headline to
facilities by name AND country, company or kind; Gemini then answers one narrow
question per pair -- is this headline about this site? -- and translates the
headline. Without a key the rules decide alone and pairs they
mark as mere candidates (match.WEAK) are left out.

Output public/data/facility_news_v1.json holds headline, link, outlet and date.
No article text, no figures of our own. Export-control and sanction headlines
are dropped (they have their own monitor).

    python facility_news.py --out ../../public/data/facility_news_v1.json [--window 60]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "commodity_reports"))
from commodity_reports import feeds, gemini, newsfilter  # noqa: E402
from commodity_reports.build import make_gnews_resolver  # noqa: E402

import match  # noqa: E402

UA = "Mozilla/5.0 (compatible; global-trade-dashboard facility news)"
KEEP_DAYS = 365
PER_FACILITY = 30
SKIP_SOURCES = {"us_ofac", "us_bis", "cn_mofcom"}
SKIP_TITLE = re.compile(r"stock(?:s| price)?\b.*(?:buy|sell|rating)|shares? (?:jump|slump|rise|fall)|market (?:size|report|forecast)|horoscope|obituar|football|soccer|cricket|\bvs\.?\b|concert|parade|weather forecast|child crisis|기부|기탁|김장|떡국|봉사|장학|발전기금|나눔|축제|공연|무대|포토뉴스|문화 예술|콘서트|헌혈|캠페인|바자회", re.I)

_PROMPT = """You check whether news headlines are about specific industrial sites.

Each item has a headline and one or more candidate sites (id, name, kind, country, owner).
For each item return:
- "ko": a faithful Korean translation of the headline. Do not add facts. If the headline is already Korean, return it unchanged.
- "about": the ids of the candidate sites the headline is really about, i.e. something that happened at, or was decided for, that very site or its expansion. Leave out a site when the headline means a town, a person, a company, a region, or another site with a similar name, when it is about charity, culture, sport or local politics that has nothing to do with running the site, or when you are not sure. When the headline names a specific part (a phase, a block), pick only that part; when it names the whole and all candidates are parts of it, return all of them.
- "topic": one of accident, labor, output, investment, ownership, permit, environment, price_trade, other.

Return a JSON array with one object per item, each carrying its "key".

Items:
{items}"""
TOPICS = ["accident", "labor", "output", "investment", "ownership", "permit", "environment", "price_trade", "other"]
_SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "properties": {
    "key": {"type": "STRING"}, "ko": {"type": "STRING"}, "about": {"type": "ARRAY", "items": {"type": "STRING"}},
    "topic": {"type": "STRING", "enum": TOPICS}}, "required": ["key", "ko", "about", "topic"]}}


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def matcher(cfg: Dict[str, Any]) -> match.Matcher:
    countries = load(HERE.parent / "commodity_reports/config/countries.json")["countries"]
    names = {iso: (c.get("aliases") or []) + (c.get("cased_aliases") or []) + (c.get("regions") or []) for iso, c in countries.items()}
    places = {match.fold(a).lower() for v in names.values() for a in v}
    # Provinces share names with mines and plants too.
    for path in (match.DATA / "resource_provinces").glob("???.json"):
        for f in load(path)["features"]:
            places.add(match.fold(f["properties"].get("name") or "").lower())
    return match.Matcher(match.load_targets(cfg["ko_names"], cfg["en_names"]), names, places,
                         {match.fold(a).lower() for c in countries.values() for a in [c["name"], *(c.get("aliases") or []), *(c.get("cased_aliases") or [])]})


def queries(cfg: Dict[str, Any], window: int) -> List[tuple]:
    out = [(f"({g}) {cfg['events']} when:{window}d", "en") for g in cfg["generic"]]
    for word, names in cfg["named"].items():
        for i in range(0, len(names), 8):
            out.append((f"({' OR '.join(chr(34) + n + chr(34) for n in names[i:i + 8])}) ({word}) when:{window}d", "en"))
    return out + [(f"{q} when:{window}d", "ko") for q in cfg["korean"]]


def search_url(q: str, lang: str) -> str:
    tail = "hl=ko&gl=KR&ceid=KR:ko" if lang == "ko" else "hl=en-US&gl=US&ceid=US:en"
    return f"https://news.google.com/rss/search?q={quote(q)}&{tail}"


def parse_search(body: str, lang: str) -> List[Dict[str, Any]]:
    out = []
    for raw in re.findall(r"<item>(.*?)</item>", body, re.S):
        def tag(name: str) -> str:
            m = re.search(rf"<{name}\b[^>]*>(.*?)</{name}>", raw, re.S)
            return feeds.strip_html(m.group(1).replace("<![CDATA[", "").replace("]]>", "")).strip() if m else ""
        src = re.search(r'<source url="([^"]+)"[^>]*>(.*?)</source>', raw, re.S)
        outlet = feeds.strip_html(src.group(2)).strip() if src else ""
        title = tag("title")
        if outlet and title.endswith(" - " + outlet):
            title = title[: -len(outlet) - 3].strip()
        try:
            date = parsedate_to_datetime(tag("pubDate")).astimezone(timezone.utc).date().isoformat()
        except (TypeError, ValueError):
            continue
        out.append(dict(title=title, url=tag("link"), outlet=outlet, site=src.group(1) if src else None, date=date, lang=lang, stated=[]))
    return out


def from_reports() -> List[Dict[str, Any]]:
    out = []
    for x in load(match.DATA / "commodity_reports_v1.json")["items"]:
        t = x["title"]
        if x["source_id"] in SKIP_SOURCES or not x.get("published_at") or newsfilter.is_google_news_url(x["url"]):
            continue
        original = t["original"]
        lang = t.get("original_lang") or "en"
        out.append(dict(title=original, read=original if lang in ("en", "ko") else (t.get("en") or original), url=x["url"], outlet=x.get("agency_ko") or x["agency"], site=x["url"],
                        date=x["published_at"][:10], lang=lang, stated=x.get("countries") or [] if x.get("country_source") == "text" else []))
    return out


def review(rows: List[Dict[str, Any]], asker: gemini.GeminiAnnotator) -> Dict[str, Dict[str, Any]]:
    """key -> {ko, about, topic}; a missing key means nobody answered."""
    out: Dict[str, Dict[str, Any]] = {}
    for i in range(0, len(rows), 20):
        if asker.error:
            break
        batch = rows[i:i + 20]
        items = [{"key": r["id"], "headline": r.get("read") or r["title"], "sites": [
            {"id": t.id, "name": t.name, "kind": t.kind.replace("_", " "), "country": t.iso, "owner": ", ".join(t.companies[:3])} for t, _ in r["hits"]]} for r in batch]
        body = {"contents": [{"role": "user", "parts": [{"text": _PROMPT.format(items=json.dumps(items, ensure_ascii=False))}]}],
                "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "responseSchema": _SCHEMA}}
        for attempt in range(3):
            payload = None
            for model in [asker.model_used] if asker.model_used else asker.models:
                try:
                    payload = asker.post(gemini.ENDPOINT.format(model=model), body, asker.api_key, asker.timeout)
                    asker.model_used, asker.error = model, None
                    asker.calls += 1
                    break
                except urllib.error.HTTPError as exc:
                    asker.error = f"HTTP {exc.code} on {model}"
                    if exc.code != 404:
                        break
                except Exception as exc:  # noqa: BLE001 -- the rules still stand without it
                    asker.error = f"{type(exc).__name__} on {model}"
                    break
            if payload is not None or not re.search(r"HTTP (?:429|5\d\d)|Timeout|URLError", asker.error or ""):
                break
            time.sleep(20 * (attempt + 1))
        if payload is None:
            break
        try:
            answers = json.loads(payload["candidates"][0]["content"]["parts"][0]["text"])
        except (KeyError, IndexError, TypeError, ValueError):
            continue
        allowed = {r["id"]: {t.id for t, _ in r["hits"]} for r in batch}
        for a in answers if isinstance(answers, list) else []:
            if isinstance(a, dict) and a.get("key") in allowed:
                out[a["key"]] = dict(ko=str(a.get("ko") or "").strip() or None, topic=a.get("topic") if a.get("topic") in TOPICS else "other",
                                     about=[x for x in a.get("about") or [] if x in allowed[a["key"]]])
    return out


def decide(row: Dict[str, Any], answer: Optional[Dict[str, Any]]) -> List[str]:
    if answer is not None:
        return answer["about"]
    return [t.id for t, why in row["hits"] if why != match.WEAK]


def recheck(old: List[Dict[str, Any]], m: match.Matcher) -> List[Dict[str, Any]]:
    """Yesterday's rows pass today's rules too, so a tightened rule also cleans what is already published.
    Titles in other languages were matched on a translation that is not kept: they stay."""
    out = []
    for r in old:
        if SKIP_TITLE.search(r["title"]):
            continue
        if r["lang"] in ("en", "ko"):
            hits = {t.id for t, _ in m.match(r["title"])}
            r = {**r, "facilities": [f for f in r["facilities"] if f in hits]}
        if r["facilities"]:
            out.append(r)
    return out


def merge(old: Iterable[Dict[str, Any]], new: Iterable[Dict[str, Any]], known: Any, today: datetime) -> List[Dict[str, Any]]:
    """One row per story and site set, newest first, at most PER_FACILITY for a site."""
    floor = (today - timedelta(days=KEEP_DAYS)).date().isoformat()
    rows, seen_url, stories, count = [], set(), defaultdict(list), Counter()
    for r in sorted([*old, *new], key=lambda r: (r["date"], r["id"]), reverse=True):
        r = {**r, "facilities": [f for f in r["facilities"] if f in known]}
        if r["date"] < floor or r["url"] in seen_url or not r["facilities"]:
            continue
        words = newsfilter.story_tokens(r["title"]) if r["lang"] != "ko" else set(re.findall(r"[가-힣A-Za-z0-9]{2,}", r["title"]))
        keep = []
        for f in r["facilities"]:
            day = datetime.fromisoformat(r["date"])
            if count[f] >= PER_FACILITY or any(abs((day - d).days) <= 10 and newsfilter.same_story(words, w, min_shared=3, ratio=0.6) for d, w in stories[f]):
                continue
            keep.append(f)
        if not keep:
            continue
        for f in keep:
            count[f] += 1
            stories[f].append((datetime.fromisoformat(r["date"]), words))
        seen_url.add(r["url"])
        rows.append({**r, "facilities": keep})
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=match.DATA / "facility_news_v1.json")
    ap.add_argument("--window", type=int, default=4, help="days each search looks back")
    ap.add_argument("--resolve", type=int, default=250, help="Google News links to open at most")
    ap.add_argument("--no-search", action="store_true")
    args = ap.parse_args()
    cfg = load(HERE / "config.json")
    now = datetime.now(timezone.utc)
    old = load(args.out)["items"] if args.out.exists() else []
    m = matcher(cfg)
    old = recheck(old, m)
    trusted = {newsfilter.registrable_domain(d) for d in load(HERE.parent / "commodity_reports/config/news_outlets.json")["trusted_domains"] + cfg["outlets_extra"]}
    stats: Counter = Counter()
    unlisted: Counter = Counter()
    raw = from_reports()
    stats["reports"] = len(raw)
    if not args.no_search:
        for q, lang in queries(cfg, args.window):
            try:
                got = parse_search(feeds.fetch_text(search_url(q, lang), user_agent=UA, browser=True), lang)
            except Exception as exc:  # noqa: BLE001 -- one failed search must not end the run
                stats["search_failed"] += 1
                print("search failed:", type(exc).__name__, getattr(exc, "code", ""), q[:70])
                continue
            stats["searches"] += 1
            stats["headlines"] += len(got)
            raw += got
            time.sleep(1.2)
    done = {r["ref"] for r in old if r.get("ref")} | {r["url"] for r in old}
    old_titles = {(r["title"], r["outlet"]) for r in old}
    fresh: Dict[str, Dict[str, Any]] = {}
    for r in raw:
        ref = hashlib.sha1(r["url"].encode()).hexdigest()[:12]
        if ref in done or r["url"] in done or ref in fresh or (r["title"], r["outlet"]) in old_titles or SKIP_TITLE.search(r["title"]):
            continue
        hits = m.match(r.get("read") or r["title"], stated=r["stated"])
        if not hits:
            continue
        if newsfilter.is_google_news_url(r["url"]) and newsfilter.registrable_domain(r["site"] or "") not in trusted:
            stats["unlisted_outlet"] += 1
            unlisted[newsfilter.registrable_domain(r["site"] or "")] += 1
            continue
        fresh[ref] = {**r, "id": ref, "hits": hits}
    rows = sorted(fresh.values(), key=lambda r: r["date"], reverse=True)
    stats["matched"] = len(rows)
    asker = gemini.GeminiAnnotator()
    answers = review(rows, asker) if asker.enabled else {}
    stats["reviewed"] = len(answers)
    resolve = make_gnews_resolver(UA, 22.0)
    new = []
    for r in rows:
        a = answers.get(r["id"])
        ids = decide(r, a)
        if not ids:
            stats["not_about"] += 1
            continue
        url = r["url"]
        if newsfilter.is_google_news_url(url):
            if stats["opened"] >= args.resolve:
                stats["left_for_next_run"] += 1
                continue
            stats["opened"] += 1
            url = resolve(url)
            if not url or newsfilter.registrable_domain(url) not in trusted:
                stats["link_not_found"] += 1
                continue
        new.append(dict(id=r["id"], ref=r["id"], title=r["title"], title_ko=(a or {}).get("ko") if r["lang"] != "ko" else None, lang=r["lang"], url=url,
                        outlet=r["outlet"], date=r["date"], topic=(a or {}).get("topic"), checked=a is not None, facilities=ids))
    known = {t.id: t for v in m.by_core.values() for t in v} | {t.id: t for _, t in m.ko}
    items = merge(old, new, known, now)
    sites = {f: [known[f].name, known[f].iso, known[f].kind, known[f].commodities] for f in sorted({f for r in items for f in r["facilities"]})}
    stats["added"] = len(new)
    stats["items"] = len(items)
    stats["facilities"] = len({f for r in items for f in r["facilities"]})
    args.out.write_text(json.dumps(dict(schema_version="facility_news_v1", generated_at=now.isoformat(timespec="seconds"),
        method_ko="제목에 시설 이름과 함께 나라·회사·시설 종류가 맞을 때만 연결한다. 제목과 링크만 싣는다.", sites=sites, items=items), ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(dict(stats))
    print("gemini:", asker.model_used, asker.error, asker.calls)
    print("outlets not listed:", unlisted.most_common(40))


if __name__ == "__main__":
    main()
