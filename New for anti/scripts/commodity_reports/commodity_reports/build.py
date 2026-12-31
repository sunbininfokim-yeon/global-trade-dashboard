"""Assemble commodity_reports_v1.json."""

from __future__ import annotations

import hashlib
import json
import os
import re
import ssl
import time
import urllib.request
from collections import Counter, OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from typing import Any, Dict, Iterable, List, Optional

from . import newsfilter
from .feeds import BROWSER_HEADERS, RawReport, _board_for, fetch_text, report_id, fetch_fas_gain_pages, fetch_source, parse_fas_gain_cards, parse_feed, parse_html_list
from .gemini import GeminiAnnotator
from .score import ReportScorer, ScoredReport
from .tag import CommodityTagger, CountryTagger, Tagged, tag_report, mine_wide_head
from .issues import issue_for, load_issues

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config"
CACHE = ROOT / "cache"

# The bucket key for reports that name no country: world balance sheets,
# which every country view on that commodity should still be able to show.
GLOBAL_BUCKET = "_global"


def apply_series_commodity_fallback(
    tagged: Tagged, scorer: ReportScorer, title: str, summary: str
) -> None:
    """Give a bare series wrapper headline the commodities it actually covers.

    "USDA releases September WASDE" names no crop -- the report itself
    revises a dozen of them -- so the text tagger finds nothing and the
    "no commodity, no window" gate in score.py would drop it outright, right
    when it's the most authoritative report in the bucket. Only fires when
    the text-based tagger found nothing at all; a report that already names
    a crop keeps that, series list or not.

    Series marked "covers_all": true (WASDE, EIA's STEO and AEO) are
    multi-commodity reports by construction: they go on every window they
    cover even when the headline happens to name only one ("STEO: oil
    demand to fall" still revises natural gas).
    """
    series = scorer.match_series(f"{title}\n{summary}".lower())
    if not series or not series.get("commodities"):
        return
    if not tagged.commodities:
        tagged.commodities = list(series["commodities"])
    elif series.get("covers_all") and scorer.match_series(title.lower()) is series:
        # Only when the headline is the release itself. A crude oil story
        # that cites "our STEO" in its body stays a crude oil story.
        tagged.commodities = list(dict.fromkeys(tagged.commodities + list(series["commodities"])))


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _collect_fixtures(
    sources: List[Dict[str, Any]], fixture_dir: Path, max_per: int, now: Optional[datetime] = None
):
    raw: List[RawReport] = []
    status: List[Dict[str, Any]] = []
    for s in sources:
        xml = fixture_dir / f"{s['id']}.xml"
        html = fixture_dir / f"{s['id']}.html"
        pages = fixture_dir / f"{s['id']}.pages.json"
        if s.get("kind") == "fas_gain_pages" and pages.exists():
            # {"<url>": "<html>"} for every list page and report page it reads.
            store = json.loads(pages.read_text(encoding="utf-8"))

            def fetch(url: str, store=store) -> str:
                if url not in store:
                    raise FileNotFoundError(url)
                return store[url]

            res = fetch_fas_gain_pages(s, fetch=fetch, max_items=max_per, now=now)
            raw.extend(res["items"])
            status.append({"source_id": s["id"], "ok": res["ok"], "count": len(res["items"]),
                           "error": res["error"], "mode": "fixture"})
            continue
        if xml.exists():
            items = parse_feed(xml.read_text(encoding="utf-8", errors="replace"), s, max_per)
        elif html.exists():
            body = html.read_text(encoding="utf-8", errors="replace")
            if s.get("kind") == "fas_gain_cards":
                items = parse_fas_gain_cards(body, s, max_per)
            else:
                items = parse_html_list(body, s)
        else:
            status.append({"source_id": s["id"], "ok": False, "count": 0,
                           "error": "fixture_missing", "mode": "fixture"})
            continue
        raw.extend(items)
        status.append({"source_id": s["id"], "ok": True, "count": len(items),
                       "error": None, "mode": "fixture"})
    return raw, status


# How far back the board keeps reports: every build re-adds the previous
# build's reports, so a report that has scrolled off its publisher's feed
# stays browsable (the panel pages through them) until it is this old. A
# source that lists older reports on purpose (GAIN: max_age_days 150) keeps
# them as long as it would list them. Dateless reports age from first_seen_at.
ARCHIVE_DAYS = 84
CARRY_OVER_DAYS = ARCHIVE_DAYS  # kept for callers that tune it (tests)


def source_home(src: Dict[str, Any]) -> Optional[str]:
    if src.get("home"):
        return src["home"]
    if src.get("item_publisher"):
        return None  # an aggregator's host is not the outlet that wrote the item
    parts = urlsplit(src.get("url") or "")
    return f"{parts.scheme}://{parts.netloc}/" if parts.scheme in ("http", "https") and parts.netloc else None


# A build asks Google about at most this many new links; the rest wait for the next one.
RESOLVE_BUDGET = 150
# A one-market outlet also runs general business news; only its mining headlines are about its market.
OUTLET_TRADE = re.compile(r"\b(?:RKAB|tambang|pertambangan|penambang|smelter|hilirisasi|mineral|bijih|ESDM|APNI|HPM|mining|mines?|ore)\b", re.I)


def load_trusted_outlets() -> List[str]:
    path = CONFIG / "news_outlets.json"
    return list(load_json(path).get("trusted_domains") or []) if path.exists() else []


def drop_untrusted_outlets(raw: List[RawReport], by_src: Dict[str, Dict[str, Any]], trusted: List[str], dropped=None):
    """Aggregator items from an outlet we do not list never get tagged.

    Only a fresh, still-unresolved aggregator link is checked; a carried item
    was vetted when it came in. Returns (kept, dropped_count, Counter of the
    domains dropped).
    """
    kept: List[RawReport] = []
    domains: Counter = Counter()
    for r in raw:
        src = by_src.get(r.source_id) or {}
        if src.get("item_publisher") and newsfilter.is_google_news_url(r.url):
            if not newsfilter.trusted_outlet(r.publisher_url, trusted):
                domains[newsfilter.registrable_domain(r.publisher_url or "") or "(no outlet named)"] += 1
                if dropped:
                    dropped(r, "untrusted_outlet")
                continue
        kept.append(r)
    return kept, sum(domains.values()), domains


def make_gnews_resolver(ua: str, timeout: float, pause: float = 0.7):
    """Ask Google for the article address behind a Google News link."""
    def get(url: str) -> str:
        return fetch_text(url, user_agent=ua, timeout=timeout, browser=True)

    def post(url: str, body: str) -> str:
        req = urllib.request.Request(url, data=body.encode(), method="POST", headers={
            **BROWSER_HEADERS, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
        with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
            return resp.read().decode("utf-8", "replace")

    failed = 0

    def resolve(url: str) -> Optional[str]:
        nonlocal failed
        if failed >= 6:
            return None     # refused again after the rest: the next build asks
        # One article at a time, and politely; three misses in a row mean Google wants a rest.
        time.sleep(GNEWS_COOL_DOWN if failed == 3 else pause)
        direct = newsfilter.resolve_google_news_url(url, get=get, post=post)
        failed = 0 if direct else failed + 1
        return direct

    return resolve


def _news_within(a: Optional[str], b: Optional[str], days: int = 4) -> bool:
    """Same story only if published close together; an undated one is judged on words alone."""
    try:
        da, db = datetime.fromisoformat(a), datetime.fromisoformat(b)
    except (TypeError, ValueError):
        return True
    return abs((da - db).total_seconds()) <= days * 86400


def merge_stories(reports: List[ScoredReport], news_source_ids: set) -> List[ScoredReport]:
    """Fold news headlines that tell one story into the best one (in place).

    `reports` is most-important first, so the survivor is the direct outlet
    feed over an aggregator, the heavier source over the lighter. Only news is
    merged; an official report is never folded into a headline. Returns the
    rows that were folded away.
    """
    kept: List[tuple] = []
    out: List[ScoredReport] = []
    folded: List[ScoredReport] = []
    for r in reports:
        if r.source_id not in news_source_ids:
            out.append(r)
            continue
        toks = newsfilter.story_tokens(r.title) | newsfilter.story_tokens(r.title_en or "")
        twin = next((k for k, ktoks in kept
                     if k.board == r.board and set(k.commodities) & set(r.commodities)
                     and _news_within(k.published_at, r.published_at)
                     and newsfilter.same_story(toks, ktoks)), None)
        if twin is not None:
            twin.also += 1
            folded.append(r)
            continue
        kept.append((r, toks))
        out.append(r)
    reports[:] = out
    return folded


def stamp_source_fields(items: List[Dict[str, Any]], sources: List[Dict[str, Any]]) -> None:
    """Source-level facts the consumers need on each item.

    publisher_type "news": a news outlet, not an agency. The weekly digest
    caps these so wire headlines do not crowd out agency reports.
    source_agency[_ko]: the SOURCE's own name. An aggregator source's items
    carry the outlet each one names in agency, so the mypage source filter --
    one checkbox per source_id, stored in commodity_digest_source_prefs --
    needs a stable label of its own or it would be named after whichever
    outlet happened to come first.
    """
    by_id = {s["id"]: s for s in sources}
    for it in items:
        src = by_id.get(it.get("source_id")) or {}
        if src.get("publisher_type"):
            it["publisher_type"] = src["publisher_type"]
        if src.get("item_publisher"):
            it["source_agency"] = src.get("agency")
            it["source_agency_ko"] = src.get("agency_ko") or src.get("agency")
        if src.get("publisher_type") == "news":
            if src.get("item_publisher"):
                # The link now opens the outlet's own article, so the credit is
                # the outlet alone; "via Google News" would only mislead.
                for key, tail in (("agency", f" · {src.get('agency', 'Google News')}"),
                                  ("agency_ko", f" ({src.get('agency_ko', '구글 뉴스 경유')})")):
                    value = it.get(key)
                    if value and value.endswith(tail) and len(value) > len(tail):
                        it[key] = value[: -len(tail)]
            # A headline and a link, nothing more: no summary, no scoring notes.
            it["summary"] = None
            for key in ("reasons", "series_id", "series_label_ko"):
                it.pop(key, None)


def horizon_days(src: Optional[Dict[str, Any]]) -> int:
    # A news feed's rolling headlines go stale in days, and every item kept is
    # parsed by the Worker on each /api/commodity-reports request, so a source
    # may ask for a shorter window than the archive's (retention_days).
    keep = int((src or {}).get("retention_days") or 0)
    if keep > 0:
        return keep
    return max(CARRY_OVER_DAYS, int(((src or {}).get("html") or {}).get("max_age_days") or 0),
               int((src or {}).get("max_age_days") or 0))


def news_time(published: Optional[str], precision: Optional[str], first_seen: Optional[str],
              now: datetime) -> datetime:
    """When a report became news: its date, the end of its month for a
    month-only date, else when the pipeline first saw it, else now."""
    for raw in (published, first_seen):
        if not raw:
            continue
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError:
            continue
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        if raw is published and precision == "month":
            dt = dt + timedelta(days=30)
        return dt
    return now


def previous_raws(
    previous: Optional[Dict[str, Any]], sources: List[Dict[str, Any]], now: datetime
) -> Dict[str, List[RawReport]]:
    """The last build's published reports, back as RawReports per source.

    Rebuilt from the published items (headline, summary, link, date) plus the
    source's own config, then tagged and scored again like a fresh fetch --
    so a config or alias fix applies to carried reports too.
    """
    out: Dict[str, List[RawReport]] = {}
    if not previous:
        return out
    by_id = {s["id"]: s for s in sources}
    for item in previous.get("items") or []:
        src = by_id.get(item.get("source_id"))
        if not src:
            continue
        published = item.get("published_at")
        seen = news_time(published, item.get("published_precision"), item.get("first_seen_at"), now)
        if (now - seen).days > horizon_days(src):
            continue
        # An aggregator source credits the outlet each item names; the
        # snapshot kept that, the source config does not have it.
        own = bool(src.get("item_publisher")) and bool(item.get("agency"))
        r = RawReport(
            source_id=src["id"],
            agency=item["agency"] if own else src.get("agency", src["id"]),
            agency_ko=(item.get("agency_ko") or item["agency"]) if own
            else src.get("agency_ko", src.get("agency", src["id"])),
            url=item.get("url") or "",
            title=(item.get("title") or {}).get("original") or "",
            summary=item.get("summary") or "",
            published_at=published,
            lang=src.get("lang", "en"),
            weight=float(src.get("weight", 1.0)),
            default_country=src.get("default_country") or None,
            commodity_hint=list(src.get("commodity_hint") or []),
            scope_hint=src.get("scope_hint", "country"),
            date_precision=item.get("published_precision") or "day",
            market_only=bool(src.get("market_only")),
            commodity_from="title" if src.get("publisher_type") == "news" else src.get("commodity_from", "text"),
            commodity_scope=list(src.get("commodity_scope") or []),
            src_ref=item.get("src_ref") or None,
            also=int(item.get("also") or 0),
            # Same rule as a fresh fetch: a general ministry feed's carried-over
            # item joins the board only if its headline passes board_title_re
            # (2026-10-20: every Kemendag news item had piled onto the
            # export-controls board through this path).
            board=_board_for(src, (item.get("title") or {}).get("original") or ""),
        )
        if src.get("kind") == "standing_pages":
            # Keep the windows the page config gave it; its text is a cover page.
            r.fixed_commodities = list(item.get("commodities") or [])
            r.fixed_country = (item.get("countries") or [None])[0] if item.get("scope") == "country" else None
        if r.url and r.title:
            out.setdefault(src["id"], []).append(r)
    return out


# Google answered 429 in 3 of 8 builds when 25 searches went out back to back (2026-12-26).
GNEWS_PAUSE = 4.0          # seconds between two searches
GNEWS_COOL_DOWN = 60.0     # after a refusal, once
# 39 searches in one build left Google refusing every article address after them
# (2026-12-30: 0 of 107), and a day of extra builds left it refusing every search.
# Builds now start about seven times a day instead of three, so 13 a build keeps the
# daily total where it was (~90) and still asks each search about every ten hours.
GNEWS_PER_BUILD = 13
GNEWS_PAUSED = "paused: Google News asked us to slow down"


def google_allowed() -> bool:
    """Only the scheduled main build asks Google News. Work branches and local runs keep the last
    headlines: seven branch builds in 90 minutes got every search refused (2026-12-30)."""
    return os.environ.get("GITHUB_REF") == "refs/heads/main" or os.environ.get("ASK_GOOGLE_NEWS") == "1"


def _asks_google(source: Dict[str, Any]) -> bool:
    """A Google News search. newsfilter.is_google_news_url knows only the article links inside one."""
    return "//news.google.com/" in (source.get("url") or "")


def google_news_turns(sources: List[Dict[str, Any]], turn: int) -> List[Dict[str, Any]]:
    """Same sources, but a different Google search goes first each build, so a refusal never hits the same ones."""
    spots = [i for i, s in enumerate(sources) if _asks_google(s)]
    out = list(sources)
    for k, spot in enumerate(spots):
        out[spot] = sources[spots[(k + turn) % len(spots)]]
    return out


def google_news_waiting(sources: List[Dict[str, Any]], asked_at: Dict[str, str], carried: Dict[str, Any]) -> set:
    """Searches that sit this build out: all but the longest unasked, those with nothing to show first."""
    searches = [s["id"] for s in sources if _asks_google(s)]
    searches.sort(key=lambda i: (asked_at.get(i) or "", bool(carried.get(i))))
    return set(searches[GNEWS_PER_BUILD if google_allowed() else 0:])


def _collect_live(
    sources: List[Dict[str, Any]], *, ua: str, timeout: float, max_per: int,
    carried: Optional[Dict[str, List[RawReport]]] = None, asked_at: Optional[Dict[str, str]] = None,
    asked_count: Optional[Dict[str, int]] = None,
):
    """asked_at, asked_count: when each Google News search last answered and with how many
    headlines, from the previous build. A resting search keeps both, so the watchdog still sees it."""
    raw: List[RawReport] = []
    status: List[Dict[str, Any]] = []
    carried = carried or {}
    asked_google, refused = False, 0
    asked_at = asked_at or {}
    waiting = google_news_waiting(sources, asked_at, carried)
    for s in google_news_turns(sources, int(time.time() // (4 * 3600))):
        def fetch(s=s):
            return fetch_source(s, user_agent=ua, timeout=timeout, max_items=max_per, known=carried.get(s["id"]))

        if s["id"] in waiting:
            kept = carried.get(s["id"]) or []
            raw.extend(kept)
            status.append({"source_id": s["id"], "ok": True, "count": 0, "error": None, "mode": "waiting",
                           "carried_over": len(kept), "asked_at": asked_at.get(s["id"]),
                           "asked_count": (asked_count or {}).get(s["id"], 0)})
            continue
        if not _asks_google(s):
            res = fetch()
        elif refused >= 2:
            # Told twice: leave Google alone until the next build; last good headlines carry over.
            res = {"source_id": s["id"], "ok": False, "count": 0, "items": [], "error": GNEWS_PAUSED}
        else:
            if asked_google:
                time.sleep(GNEWS_PAUSE)
            asked_google = True
            res = fetch()
            if "429" in str(res.get("error") or ""):
                refused += 1
                if refused == 1:
                    time.sleep(GNEWS_COOL_DOWN)
                    res = fetch()
                    refused += "429" in str(res.get("error") or "")
        raw.extend(res["items"])
        row = {"source_id": res["source_id"], "ok": res["ok"], "count": res["count"],
               "error": res["error"], "mode": "live"}
        if _asks_google(s):
            # A refused search keeps its old time, so it is among the first next build.
            row["asked_at"] = datetime.now(timezone.utc).isoformat() if res["ok"] else asked_at.get(s["id"])
        if res.get("note"):
            row["note"] = res["note"]
        previous = carried.get(s["id"]) or []
        if not res["ok"] and previous:
            # A publisher that blocked this one run (fas.usda.gov answers 403
            # to some runners and not others) keeps what it last published.
            raw.extend(previous)
            row["carried_over"] = len(previous)
        elif previous:
            # Reports that have scrolled off the publisher's feed since the
            # last build stay on the board, for paging back through, until
            # they pass the archive horizon (previous_raws drops those).
            fresh = {r.url for r in res["items"]}
            older = [r for r in previous if r.url not in fresh]
            raw.extend(older)
            if older:
                row["archived"] = len(older)
        status.append(row)
    return raw, status


def _dedupe(scored: Iterable[ScoredReport]) -> List[ScoredReport]:
    """One row per publication.

    Agencies cross-post the same release to several feeds (USDA's newsroom
    and ERS both announce the same outlook), so the URL is the identity --
    not the title, which the two feeds word differently.
    """
    best: "OrderedDict[str, ScoredReport]" = OrderedDict()
    titles = set()
    for item in sorted(scored, key=lambda x: -x.importance):
        key = item.url.split("?", 1)[0].rstrip("/").lower()
        # One publisher sometimes links the same post under two addresses
        # (ITA's feed: a permalink and a ?p= link); same source, same
        # headline is one report.
        title_key = (item.source_id, " ".join(item.title.lower().split()))
        if key not in best and title_key not in titles:
            best[key] = item
            titles.add(title_key)
        elif key in best:
            # The same article seen twice (a fresh feed item and the carried
            # copy): the folded-story count of either must survive.
            best[key].also = max(best[key].also, item.also)
            best[key].src_ref = best[key].src_ref or item.src_ref
    return list(best.values())


def _recency_sort_key(report: ScoredReport) -> tuple:
    """Newest first within a bucket; dateless reports sink to the bottom.

    ISO 8601 UTC strings (what published_at always is once parsed) compare
    correctly as plain strings, so no datetime parsing is needed here.
    """
    has_date = report.published_at is not None
    return (has_date, report.published_at or "")


MINED_KEYS = {"coal": ("thermal_coal", "met_coal"), **{k: (k,) for k in (
    "iron_ore", "bauxite", "chromium", "cobalt", "copper", "gold", "graphite", "lead", "lithium", "manganese",
    "nickel", "platinum", "rare_earths", "silver", "tin", "zinc", "uranium_ore")}}


def mined_by_country() -> Dict[str, List[str]]:
    """ISO3 -> what the country mines, from the resource monitor's facility counts."""
    path = CONFIG.parents[2] / "public" / "data" / "resource_monitor" / "index.json"
    try:
        rows = load_json(path)
    except (OSError, ValueError):
        return {}
    return {iso: [c for key, names in MINED_KEYS.items() if ((row or {}).get(key) or {}).get("count") for c in names]
            for iso, row in rows.items() if isinstance(row, dict)}


def build_index(
    reports: List[ScoredReport], *, per_bucket: int, skip_sources: Iterable[str] = ()
) -> Dict[str, Dict[str, List[str]]]:
    """commodity -> country (or _global) -> report ids, newest first.

    A report tagged with two commodities lands on both windows; one tagged
    with two countries lands on both country cards. That duplication is the
    point -- "Argentina's drought lifts US soybean exports" is a real entry on
    both boards -- and the index holds ids, not copies, so it stays cheap.

    Which reports make a bucket's cap is still decided by importance (a named
    series and a real figure should win a slot over routine administrative
    notices) -- only the order they're then shown in is by date. Sorting by
    importance throughout looked like a bug in practice: the day's top NASS
    release could sit below a multi-year-old procedural notice just because
    the notice's series carries slightly more weight.
    """
    by_id = {r.id: r for r in reports}
    skip = set(skip_sources)
    index: Dict[str, Dict[str, List[str]]] = {}
    for r in sorted(reports, key=lambda x: -x.importance):
        # A mining-wide step would sit on a dozen windows; the measures card shows it instead.
        if r.source_id in skip or r.mine_wide:
            continue
        buckets = r.countries if r.scope == "country" else [GLOBAL_BUCKET]
        for commodity in r.commodities:
            per_commodity = index.setdefault(commodity, {})
            for bucket in buckets:
                rows = per_commodity.setdefault(bucket, [])
                if len(rows) < per_bucket and r.id not in rows:
                    rows.append(r.id)
    for buckets in index.values():
        for ids in buckets.values():
            ids.sort(key=lambda rid: _recency_sort_key(by_id[rid]), reverse=True)
    return index


BOARD_LIMIT = 200
# The board whose headlines also get a control reading; others (freight) are plain lists.
CONTROL_BOARD = "export_controls"


def annotate_raws(raw: List[RawReport], sources: Dict[str, Dict[str, Any]],
                  previous: Optional[Dict[str, Any]], annotator: GeminiAnnotator) -> Dict[str, Dict[str, Any]]:
    """report id -> {"en", "ko", "control"?, "fresh"} for opted-in reports.

    Reused from the previous build when the same URL still carries the same
    headline; only new or re-titled headlines are sent.
    """
    prev: Dict[str, Dict[str, Any]] = {}
    for it in (previous or {}).get("items") or []:
        title = it.get("title") or {}
        if title.get("en"):
            prev[it.get("url") or ""] = {
                "original": title.get("original"), "en": title["en"], "ko": title.get("ko"),
                "control": {k: v for k, v in (it.get("control") or {}).items()
                            if k in ("measure", "items", "targets")} or None,
            }
    notes: Dict[str, Dict[str, Any]] = {}
    ask: List[Dict[str, Any]] = []
    for r in raw:
        src = sources.get(r.source_id) or {}
        controlled = r.board == CONTROL_BOARD
        if not (src.get("translate") or controlled):
            continue
        rid = report_id(r)
        if rid in notes:
            continue
        hit = prev.get(r.url)
        if hit and hit["original"] == r.title and (hit["control"] or not controlled):
            notes[rid] = {"en": hit["en"], "ko": hit["ko"], "fresh": False,
                          **({"control": hit["control"]} if hit["control"] else {})}
            continue
        ask.append({"key": rid, "title": r.title, "lang": r.lang, "control": controlled})
    for rid, res in annotator.annotate(ask).items():
        notes[rid] = {**res, "fresh": True}
    return notes


def control_record(src: Dict[str, Any], note: Dict[str, Any]) -> Dict[str, Any]:
    """The export-controls window's fields for one board item.

    issuer / issuer_body come from the source catalog (who published it);
    measure / items / targets are Gemini's reading of the headline, null
    until one has been made.
    """
    reading = note.get("control") or {}
    return {
        "issuer": src.get("issuer") or src.get("default_country"),
        "issuer_body": src.get("issuer_body") or src.get("agency"),
        "issuer_body_ko": src.get("agency_ko") or src.get("agency"),
        "measure": reading.get("measure"),
        "items": reading.get("items") or [],
        "targets": reading.get("targets") or [],
        "extracted_by": "gemini" if reading else None,
    }


def build_boards(reports: List[ScoredReport], *, limit: int = BOARD_LIMIT) -> Dict[str, List[str]]:
    """board -> report ids, newest first (dateless ones after, by importance)."""
    out: Dict[str, List[ScoredReport]] = {}
    for r in reports:
        if r.board:
            out.setdefault(r.board, []).append(r)
    return {
        name: [r.id for r in sorted(rows, key=lambda r: (_recency_sort_key(r), r.importance), reverse=True)[:limit]]
        for name, rows in out.items()
    }


def build_commodity_reports(
    *,
    fetch_live: bool = True,
    fixture_dir: Optional[Path] = None,
    per_bucket: int = 500,
    max_items: int = 5000,
    translate: bool = False,
    translate_limit: int = 60,
    annotator: Optional[GeminiAnnotator] = None,
    now: Optional[datetime] = None,
    previous_path: Optional[Path] = None,
    news_resolver=None,
    drop_log: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    sources_cfg = load_json(CONFIG / "sources.json")
    commodities_cfg = load_json(CONFIG / "commodities.json")
    countries_cfg = load_json(CONFIG / "countries.json")
    series_cfg = load_json(CONFIG / "series_catalog.json")

    commodity_tagger = CommodityTagger.from_config(commodities_cfg)
    country_tagger = CountryTagger.from_config(countries_cfg)
    scorer = ReportScorer(series_cfg, label_history_path=CACHE / "label_history.jsonl")

    ua = sources_cfg.get("user_agent", "GTradeCommodityReports/1.0")
    timeout = float(sources_cfg.get("fetch_timeout_sec", 22))
    max_per = int(sources_cfg.get("max_items_per_source", 40))
    sources = [s for s in sources_cfg.get("sources", []) if s.get("enabled", True)]

    previous = None
    if previous_path and Path(previous_path).exists():
        try:
            previous = load_json(Path(previous_path))
        except (OSError, ValueError):
            previous = None
    if fixture_dir:
        raw, feed_status = _collect_fixtures(sources, Path(fixture_dir), max_per, now)
    elif fetch_live:
        raw, feed_status = _collect_live(
            sources, ua=ua, timeout=timeout, max_per=max_per,
            carried=previous_raws(previous, sources, now),
            asked_at={s["source_id"]: s.get("asked_at") for s in (previous or {}).get("feed_status") or []},
            asked_count={s["source_id"]: s.get("asked_count", s.get("count") or 0) for s in (previous or {}).get("feed_status") or []},
        )
        if any(s.get("error") == GNEWS_PAUSED for s in feed_status):
            news_resolver = None   # new links wait too; the addresses already known still work
    else:
        raw, feed_status = [], [{"source_id": "_", "ok": False, "count": 0,
                                 "error": "no_fetch", "mode": "none"}]

    # English (and Korean) headlines for sources that opt in, and a control
    # reading for export-control boards -- before tagging, so the English is
    # what the taggers see. Off without GEMINI_API_KEY.
    annotator = annotator or GeminiAnnotator()
    by_src = {s["id"]: s for s in sources}
    # Source-level title exclusion (sources.json title_exclude), applied to
    # fresh and carried-over reports alike: a title that names a mineral for
    # an unrelated reason (a feed additive, brake drums) must not survive
    # because an earlier build once collected it.
    exclusions = {sid: re.compile(s["title_exclude"], re.I) for sid, s in by_src.items() if s.get("title_exclude")}
    # Event and ticket pages that trade-press feeds carry ("Bauxite & Alumina
    # 2027 Tickets & Pricing") are marketing, not news: dropped from every news source.
    news_noise = re.compile(sources_cfg["news_title_exclude"], re.I) if sources_cfg.get("news_title_exclude") else None
    noise_ids = {sid for sid, s in by_src.items() if s.get("publisher_type") == "news"} if news_noise else set()

    drop_counts: Dict[str, Counter] = {}

    def dropped(r: RawReport, reason: str) -> None:
        """Every news headline that goes no further says why (logs/dropped_headlines.json)."""
        if (by_src.get(r.source_id) or {}).get("publisher_type") != "news":
            return
        drop_counts.setdefault(r.source_id, Counter())[reason] += 1
        if drop_log is not None:
            drop_log.append({"id": hashlib.sha1(f"{r.source_id}|{r.title}".encode()).hexdigest()[:12], "date": (r.published_at or now.isoformat())[:10],
                             "source_id": r.source_id, "outlet": newsfilter.registrable_domain(r.publisher_url or r.url or ""),
                             "reason": reason, "title": r.title})

    if exclusions or noise_ids:
        kept = []
        for r in raw:
            if (r.source_id in exclusions and exclusions[r.source_id].search(r.title)) or (r.source_id in noise_ids and news_noise.search(r.title)):
                dropped(r, "title_rule")
            else:
                kept.append(r)
        raw = kept
    # News outlets: an aggregator item from an outlet we do not list is dropped
    # before anything is spent on it (config/news_outlets.json).
    raw, untrusted_n, untrusted_domains = drop_untrusted_outlets(raw, by_src, load_trusted_outlets(), dropped)
    news_stats: Dict[str, Any] = {"resolved_new": 0, "resolved_cached": 0, "unresolved": 0, "outlet_mismatch": 0,
                                  "skipped_known": 0, "deferred": 0}
    # Links already judged not worth showing (folded into another outlet's
    # story, or resolving to the wrong site) are not asked about again.
    skip_refs = set(((previous or {}).get("news") or {}).get("skip_refs") or [])
    new_skip: set = set()
    asked = 0
    cached_direct = {
        it["src_ref"]: it["url"]
        for it in (previous or {}).get("items") or [] if it.get("src_ref") and it.get("url")
    }
    if news_resolver is None and fetch_live and not fixture_dir and not any(s.get("error") == GNEWS_PAUSED for s in feed_status):
        news_resolver = make_gnews_resolver(ua, timeout)
    notes = annotate_raws(raw, by_src, previous, annotator)
    gemini_status = {
        "enabled": annotator.enabled, "model": annotator.model_used, "calls": annotator.calls,
        "annotated": sum(1 for n in notes.values() if n.get("fresh")),
        "reused": sum(1 for n in notes.values() if not n.get("fresh")),
        "error": annotator.error,
    }

    scored: List[ScoredReport] = []
    unclassified = 0
    rejected = 0
    mined = mined_by_country()
    outlet_goods = load_json(CONFIG / "news_outlets.json").get("outlet_commodities") or {}
    issues = load_issues()
    for r in raw:
        note = notes.get(report_id(r)) or {}
        tagged = tag_report(
            title=f"{r.title}\n{note['en']}" if note.get("en") else r.title,
            summary=r.summary,
            commodity_tagger=commodity_tagger,
            country_tagger=country_tagger,
            commodity_hint=r.commodity_hint,
            default_country=r.default_country,
            commodity_text=r.commodity_from,
        )
        # scope_hint lets a world publisher opt out of its own default: FAO's
        # untagged releases are world balance sheets, not FAO-the-country news.
        if r.scope_hint == "global" and tagged.country_source == "source_default":
            tagged.countries, tagged.scope, tagged.country_source = [], "global", "none"
        apply_series_commodity_fallback(tagged, scorer, r.title, r.summary)
        if by_src.get(r.source_id, {}).get("publisher_type") == "news":
            issue = issue_for(r.title, tagged.countries or [r.default_country], tagged.commodities, issues)
            if not tagged.commodities:
                # An outlet about one market first, then the watched issue the headline is about.
                own = outlet_goods.get(newsfilter.registrable_domain(r.publisher_url or r.url)) if OUTLET_TRADE.search(r.title) else None
                tagged.commodities = list(own or (issue or {}).get("commodities") or [])
            if issue and not tagged.countries and r.default_country in issue["iso3"]:
                # A national paper does not name its own country: "the regulator raised rail tariffs".
                tagged.countries, tagged.scope, tagged.country_source = [r.default_country], "country", "watched_issue"
        # A standing report page (WASDE, a GIEWS country brief) is filed where
        # its page config says, not where its text happens to point.
        if r.fixed_commodities:
            tagged.commodities = [c for c in r.fixed_commodities if c in commodity_tagger.patterns]
            tagged.countries = [r.fixed_country] if r.fixed_country else []
            tagged.scope = "country" if r.fixed_country else "global"
            tagged.country_source = "source_page" if r.fixed_country else "none"
        # A narrow publisher's off-topic piece loses its tags here and is then
        # dropped like any untagged item.
        if r.commodity_scope:
            tagged.commodities = [c for c in tagged.commodities if c in r.commodity_scope]
        head = "" if r.commodity_scope or r.fixed_commodities else mine_wide_head(r.title)
        wide = False
        if head and not commodity_tagger.tag(head):
            where = country_tagger.tag(head) or ([r.default_country] if r.default_country else [])
            if len(where) == 1 and mined.get(where[0]):
                tagged.commodities, tagged.countries, tagged.scope, wide = list(mined[where[0]]), where, "country", True
        item = scorer.score(r, tagged, now=now)
        if item is not None:
            item.mine_wide = wide
        # No commodity this dashboard tracks, or rejected outright (photo
        # galleries etc.) -- dropped. News headlines are logged with the reason;
        # `commodity_measures/measures.py review` reads the log.
        if item is None:
            if not tagged.commodities:
                unclassified += 1
                dropped(r, "no_commodity")
            else:
                rejected += 1
                dropped(r, "not_market_news")
            continue
        if note.get("en"):
            item.title_en = note["en"]
            item.title_ko = item.title_ko or note.get("ko")
        item.src_ref = r.src_ref
        if newsfilter.is_google_news_url(item.url):
            # Only an item that survived tagging is worth a request, and it is
            # shown only with the article's own address, on the outlet's domain.
            ref = hashlib.sha1((newsfilter.google_news_ref(item.url) or "").encode()).hexdigest()[:12]
            direct = cached_direct.get(ref)
            if direct:
                news_stats["resolved_cached"] += 1
            elif ref in skip_refs:
                news_stats["skipped_known"] += 1
                dropped(r, "seen_before")
                new_skip.add(ref)
                continue
            elif news_resolver is None:
                news_stats["unresolved"] += 1
                dropped(r, "no_article_address")
                continue
            elif asked >= RESOLVE_BUDGET:
                # A first run over a long backlog: the rest wait for the next build.
                news_stats["deferred"] += 1
                dropped(r, "waits_for_next_run")
                continue
            else:
                asked += 1
                direct = news_resolver(item.url)
                if not direct:
                    news_stats["unresolved"] += 1
                    dropped(r, "no_article_address")
                    continue
                if not newsfilter.same_outlet(direct, r.publisher_url):
                    news_stats["outlet_mismatch"] += 1
                    dropped(r, "outlet_mismatch")
                    new_skip.add(ref)
                    continue
                news_stats["resolved_new"] += 1
            item.url = direct
            item.id = hashlib.sha1(f"{item.source_id}|{direct}".encode()).hexdigest()[:16]
            item.src_ref = ref
        item.also = r.also
        if r.board == CONTROL_BOARD:
            item.control = control_record(by_src.get(r.source_id) or {}, note)
        scored.append(item)

    # The board is the last ARCHIVE_DAYS (or a source's own longer window).
    # Some feeds carry a rolling archive years deep (NASS's ASB and news
    # feeds reach back to 2023); those stay out now that the panel pages
    # through history instead of showing the top eight.
    prev_first_seen = {
        it.get("id"): it.get("first_seen_at")
        for it in (previous or {}).get("items") or []
        if it.get("first_seen_at")
    }
    by_source = {s["id"]: s for s in sources}
    scored = [
        r for r in scored
        if (now - news_time(r.published_at, r.date_precision, prev_first_seen.get(r.id), now)).days
        <= horizon_days(by_source.get(r.source_id))
    ]

    reports = _dedupe(scored)[:max_items]
    news_ids = {s["id"] for s in sources if s.get("publisher_type") == "news"}
    folded = merge_stories(reports, news_ids)
    new_skip.update(f.src_ref for f in folded if f.src_ref)

    if translate:
        from .translate import apply_korean_titles

        apply_korean_titles(reports, limit=translate_limit)

    # board_only sources (OFAC, BIS) feed their board and nothing else until
    # the export-controls window that shows them exists -- an Iran tanker
    # designation would otherwise start appearing on the oil board.
    board_only = {s["id"] for s in sources if s.get("board_only")}
    index = build_index(reports, per_bucket=per_bucket, skip_sources=board_only)

    # Only ship the reports some window actually references. Everything else
    # is weight in a file the browser downloads on the static fallback path.
    boards = build_boards(reports)
    referenced = {rid for buckets in index.values() for ids in buckets.values() for rid in ids}
    referenced |= {rid for ids in boards.values() for rid in ids}
    # On no window by design; commodity_measures reads these from the item list.
    referenced |= {r.id for r in reports if r.mine_wide}
    items = [r.to_item() for r in reports if r.id in referenced]
    # A feed that brings in headlines and shows none must be visible at a glance.
    shown = Counter(it["source_id"] for it in items)
    for row in feed_status:
        if (by_src.get(row.get("source_id")) or {}).get("publisher_type") == "news":
            row["published"] = shown.get(row["source_id"], 0)
            row["dropped"] = dict(drop_counts.get(row["source_id"], {}))
    # The publisher's own site, so the card's agency name links there (the
    # title already links the report itself). A source's "home" wins; else
    # the scheme and host of the URL it is collected from.
    homes = {s["id"]: source_home(s) for s in sources}
    for it in items:
        if homes.get(it["source_id"]):
            it["agency_url"] = homes[it["source_id"]]
    stamp_source_fields(items, sources)
    # When this build first saw each report. List-page sources publish no
    # date, and the weekly favorites digest mails what is new in the last
    # week -- without this those reports (ANRPC, VRA, CONAB, USGS...) could
    # never be mailed. Carried from the previous build by id; never shown as
    # a publication date.
    first_seen = {
        it.get("id"): it.get("first_seen_at")
        for it in (previous or {}).get("items") or []
        if it.get("first_seen_at")
    }
    for it in items:
        it["first_seen_at"] = first_seen.get(it["id"]) or now.isoformat()

    commodity_labels = {
        key: meta.get("label_ko") or key
        for key, meta in (commodities_cfg.get("commodities") or {}).items()
    }
    country_names = {
        iso: {"name": meta.get("name") or iso, "name_ko": meta.get("name_ko") or iso}
        for iso, meta in (countries_cfg.get("countries") or {}).items()
    }

    bucket_count = sum(len(b) for b in index.values())
    return {
        "schema_version": "commodity-reports-v1",
        "generated_at": now.isoformat(),
        "model": {
            "name": "commodity_reports_v1",
            "description": (
                "Official crop/energy/metal reports tagged (commodity × country) so the "
                "dashboard's stage-2 country window can show what was published about that "
                "country's commodity. The report's text picks the country, not the publisher: "
                "a USDA release on Brazilian wheat belongs on BRA·wheat."
            ),
            "buckets": "index[commodity][ISO3 | _global] -> item ids, most important first",
            "learning": {
                "label_file": "scripts/commodity_reports/cache/label_history.jsonl",
                "labels": ["promote", "keep", "drop"],
                "how": "build_reports.py label --series-id ... --label promote; next build re-weights that series.",
            },
            "per_bucket_limit": per_bucket,
        },
        "stats": {
            "sources_ok": sum(1 for s in feed_status if s.get("ok")),
            "sources_failed": sum(1 for s in feed_status if not s.get("ok")),
            "raw_items": len(raw),
            "scored": len(scored),
            "unclassified": unclassified,
            "rejected": rejected,
            "published": len(items),
            "commodities": len(index),
            "buckets": bucket_count,
        },
        "feed_status": feed_status,
        "translation": gemini_status,
        # News outlets: what was admitted and what was turned away.
        "news": {
            "rows": sum(1 for it in items if it.get("publisher_type") == "news"),
            "folded_same_story": len(folded),
            "dropped_untrusted_outlet": untrusted_n,
            "untrusted_outlets": dict(untrusted_domains.most_common(30)),
            "skip_refs": sorted(new_skip),
            **news_stats,
        },
        # Named lists fed by a source regardless of commodity: board -> ids,
        # newest first. "cn_export_controls": MOFCOM's export-control bureau.
        "boards": boards,
        "commodity_labels": commodity_labels,
        "country_names": country_names,
        "index": index,
        "items": items,
    }


def write_json(doc: Dict[str, Any], path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
