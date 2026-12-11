"""RSS / Atom / list-page fetching for official commodity report publishers.

Deliberately a separate copy of the parsing that `official_reports/fetch.py`
does rather than an import of it. That pipeline reads macro and finance feeds
where the item body is a press-release blurb; this one keeps the body -- the
summary is the product here, not a scoring input -- so it reads
`content:encoded`, prefers the longest available text, and carries the
per-source commodity/country priors that tagging needs. Sharing the module
would mean one of the two pipelines constantly bending the other's parser.
"""

from __future__ import annotations

import email.utils
import hashlib
import urllib.parse
import json
import re
import ssl
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from html import unescape
from typing import Any, Dict, List, Optional
from urllib.parse import quote, unquote, urljoin

_TAG_RE = re.compile(r"<[^>]+>", re.S)
_SCRIPT_RE = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.I | re.S)
_WS_RE = re.compile(r"\s+")

# Summaries are quoted, not republished: a headline plus a few sentences is
# the fair-use shape the ticker already uses, and the card links out for the
# rest. 600 chars is roughly the first two paragraphs of a USDA release.
SUMMARY_CHARS = 600


@dataclass
class RawReport:
    """One publication as the feed described it, before any tagging."""

    source_id: str
    agency: str
    agency_ko: str
    url: str
    title: str
    summary: str
    published_at: Optional[str]
    lang: str = "en"
    # "month" when only the year and month are known (a GAIN page with no
    # dated element falls back to the /YYYY/MM/ in its URL). The card then
    # shows 2026.09, not a day nobody published.
    date_precision: str = "day"
    # Source-level relevance switches (config/sources.json): market_only drops
    # an item whose text has no market term at all (publisher PR boards);
    # commodity_from "title" tags commodities from the headline only (broad
    # policy feeds whose bodies mention crops in passing).
    market_only: bool = False
    commodity_from: str = "text"
    # commodity_scope: the only commodities this source may be filed under. A
    # grain exchange's macro column that says "petróleo" once is not an oil
    # report (BCR, 2026-09-27). Empty means no restriction.
    commodity_scope: List[str] = field(default_factory=list)
    # board: a named list the source also feeds, independent of commodity
    # windows (MOFCOM's export-control bureau -> "cn_export_controls"). A
    # board item is kept even when it names no commodity this dashboard
    # tracks -- an entity-list addition is the news, whatever it ships.
    board: Optional[str] = None
    weight: float = 1.0
    # Priors from the source catalog, used only where the text itself is silent.
    default_country: Optional[str] = None
    commodity_hint: List[str] = field(default_factory=list)
    scope_hint: str = "country"
    # Aggregator items (Google News): the outlet's own site, from <source url>,
    # which the resolved article address must sit on. And the short hash of the
    # aggregator link, kept on the published item so a later build does not ask
    # Google for the same address twice.
    publisher_url: Optional[str] = None
    src_ref: Optional[str] = None
    also: int = 0   # carried from the last build: other outlets already folded into this row
    # Standing report pages (kind "standing_pages"): the page config, not the
    # text, says which windows the issue belongs on. A WASDE cover page names
    # no crop in words the tagger can read, and a GIEWS country brief names
    # every crop the country grows. Empty means "tag from the text" as usual.
    fixed_commodities: List[str] = field(default_factory=list)
    fixed_country: Optional[str] = None


def strip_html(doc: str) -> str:
    doc = _SCRIPT_RE.sub(" ", doc)
    doc = _TAG_RE.sub(" ", doc)
    return _WS_RE.sub(" ", unescape(doc)).strip()


# Some ministries drop or reset a connection that does not look like a
# browser's (MOFCOM's English site resets ours and serves Chrome's). A source
# opts in with "headers": "browser"; everyone else keeps the honest UA.
# MOFCOM also cuts the first connection from a new client and serves the
# next one: in both 2026-10-01 probes the first request to each of its hosts
# was reset or timed out and the requests right after it got 200, whatever
# the headers. A single try is what failed all 14 builds -- so a browser-
# headers source is retried (BROWSER_RETRIES, a short pause between).
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
}


BROWSER_RETRIES = 3


def fetch_text(url: str, *, user_agent: str, timeout: float = 22.0, browser: bool = False,
               pause: float = 2.0) -> str:
    if not browser:
        return _fetch_text_once(url, user_agent=user_agent, timeout=timeout, browser=False)
    for attempt in range(1, BROWSER_RETRIES + 1):
        try:
            return _fetch_text_once(url, user_agent=user_agent, timeout=timeout, browser=True)
        except urllib.error.HTTPError:
            raise  # the server answered; asking again will not change it
        except (urllib.error.URLError, OSError):
            if attempt == BROWSER_RETRIES:
                # Last resort: a Chrome TLS handshake. MOFCOM's export-control
                # bureau has failed urllib's handshake outright on some runs
                # (SSLV3_ALERT_HANDSHAKE_FAILURE) while curl_cffi got 200 on
                # every probe. Optional -- without the package, the error stands.
                text = _fetch_impersonated(url, timeout=timeout)
                if text is not None:
                    return text
                raise
            time.sleep(pause)
    raise AssertionError("unreachable")


def _fetch_impersonated(url: str, *, timeout: float) -> Optional[str]:
    try:
        from curl_cffi import requests as creq  # type: ignore
    except ImportError:
        return None
    try:
        r = creq.get(url, impersonate="chrome", timeout=timeout, allow_redirects=True)
    except Exception:  # noqa: BLE001 -- the urllib error is the one reported
        return None
    if r.status_code != 200:
        return None
    raw = r.content
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace")


def _fetch_text_once(url: str, *, user_agent: str, timeout: float, browser: bool) -> str:
    headers = dict(BROWSER_HEADERS) if browser else {
        "User-Agent": user_agent,
        "Accept": "application/rss+xml, application/atom+xml, application/xml, "
        "text/xml, text/html, */*",
        "Accept-Language": "en,pt;q=0.8,es;q=0.8,fr;q=0.6",
    }
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
        raw = resp.read()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def fetch_post_text(url: str, body: str, *, user_agent: str, timeout: float = 22.0) -> str:
    """A form POST -- the list endpoints a JS-rendered page calls (CISA's
    getIndexArticleList), found by tools/ops/feed_probe.py's render mode."""
    req = urllib.request.Request(url, data=body.encode("utf-8"), method="POST", headers={
        "User-Agent": user_agent, "Accept": "application/json, text/html, */*",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "X-Requested-With": "XMLHttpRequest"})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clip(text: str, limit: int = SUMMARY_CHARS) -> str:
    """Trim to `limit` on a word boundary, marking that there is more.

    Cutting mid-word reads as a broken feed rather than an excerpt, and the
    card gives no other signal that the agency wrote more than this.
    """
    text = text.strip()
    if len(text) <= limit:
        return text
    head = text[:limit]
    cut = head.rfind(" ")
    # No space in 600 chars means a CJK body, where every position is a word
    # boundary anyway.
    return (head[:cut] if cut > limit * 0.6 else head).rstrip(" ,;:.-") + "…"


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def parse_date(raw: str) -> Optional[str]:
    if not raw:
        return None
    raw = raw.strip()
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        # A bare date ("2026-09-30", the Federal Register's publication_date)
        # has no zone. astimezone() on a naive value reads it as the machine's
        # local time, so a build run in Seoul moved it to the previous day.
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except (TypeError, ValueError, IndexError):
        return None


def _board_for(source: Dict[str, Any], title: str) -> Optional[str]:
    """The board an item goes on. A general ministry feed (Indonesia's trade
    ministry) sets board_title_re so only its export-policy headlines join
    the board; the rest stay ordinary commodity reports."""
    board = source.get("board") or None
    pattern = source.get("board_title_re")
    if board and pattern and not re.search(pattern, title or ""):
        return None
    return board


def _raw_from(source: Dict[str, Any], **kw: Any) -> RawReport:
    # A news outlet's item is a headline and a link, nothing else: no summary
    # is kept, and what it is about is read from the headline alone.
    is_news = source.get("publisher_type") == "news"
    if is_news:
        kw["summary"] = ""
    # A feed whose item titles say nothing ("Data For 10/05/26") gets a label.
    if source.get("title_prefix") and kw.get("title"):
        kw["title"] = f"{source['title_prefix']}{kw['title']}"
    base = {
        "agency": source.get("agency", source["id"]),
        "agency_ko": source.get("agency_ko", source.get("agency", source["id"])),
    }
    base.update({k: kw.pop(k) for k in ("agency", "agency_ko") if k in kw})
    return RawReport(
        source_id=source["id"],
        agency=base["agency"],
        agency_ko=base["agency_ko"],
        lang=source.get("lang", "en"),
        weight=float(source.get("weight", 1.0)),
        default_country=source.get("default_country") or None,
        commodity_hint=list(source.get("commodity_hint") or []),
        scope_hint=source.get("scope_hint", "country"),
        market_only=bool(source.get("market_only")),
        commodity_from="title" if is_news else source.get("commodity_from", "text"),
        commodity_scope=list(source.get("commodity_scope") or []),
        board=_board_for(source, kw.get("title", "")),
        **kw,
    )


def parse_feed(body: str, source: Dict[str, Any], max_items: int = 40) -> List[RawReport]:
    """RSS 2.0, RDF and Atom, whichever the publisher happens to serve."""
    try:
        root = ET.fromstring(body)
    except ET.ParseError:
        return []
    root_l = _local(root.tag).lower()
    if root_l in {"rss", "rdf"}:
        channel = next((c for c in list(root) if _local(c.tag) == "channel"), root)
        entries = [c for c in list(channel) if _local(c.tag) == "item"]
        # RDF (RSS 1.0) hangs <item> off the root, not off <channel>.
        if not entries:
            entries = [c for c in list(root) if _local(c.tag) == "item"]
    elif root_l == "feed":
        entries = [c for c in list(root) if _local(c.tag) == "entry"]
    else:
        return []

    # A feed of everything a government publishes keeps only matching
    # headlines (Russia: export bans, quotas, duties).
    title_keep = re.compile(source["title_re"]) if source.get("title_re") else None
    items: List[RawReport] = []
    for el in entries[:max_items]:
        title = link = pub = publisher = publisher_url = ""
        bodies: List[str] = []
        for child in list(el):
            name = _local(child.tag)
            text = "".join(child.itertext()).strip()
            if name == "title":
                title = text
            elif name in {"description", "summary", "encoded", "content"}:
                # Keep every candidate: a feed that carries both a one-line
                # <description> and a full <content:encoded> should give the
                # card the longer one, and which element that is varies by
                # publisher.
                if text:
                    bodies.append(text)
            elif name == "link":
                link = child.attrib.get("href") or text or link
            elif name in {"pubDate", "published", "updated", "date"} and not pub:
                pub = text
            elif name == "source" and text and not publisher:
                publisher = text
                publisher_url = child.attrib.get("url", "")
        title = strip_html(title)
        summary = strip_html(max(bodies, key=len) if bodies else "")
        if not title or not link:
            continue
        if title_keep and not title_keep.search(title):
            continue
        # Feeds that repeat the headline as the body add nothing to the card.
        if summary.lower().startswith(title.lower()):
            summary = summary[len(title):].strip(" -–—:·")
        # RSS 2.0 technically requires <link> to be an absolute URL, but not
        # every publisher's feed generator honors that -- EIA's press feed
        # emits "/pressroom/releases/press589.php" with no scheme or host.
        # Left as-is, that string is a relative path on *this* site, not
        # theirs, and the card's "원문으로 이동" link 404s on our own domain.
        # The feed's own URL is the base every publisher's relative link is
        # actually relative to, since it lives on the same site as the pages
        # it points at.
        absolute_url = urljoin(source.get("url", ""), link.strip())
        names: Dict[str, str] = {}
        if source.get("item_publisher") and publisher:
            # An aggregator feed (Google News): the feed's owner is not the
            # author. Credit the outlet the item names, say it came through
            # the aggregator, and drop the " - Outlet" tail it appends to
            # every headline.
            for tail in (f" - {publisher}", f" | {publisher}", f" — {publisher}"):
                # Case-insensitive: the tail says "CHOSUNBIZ" where <source> says "Chosunbiz".
                if title.lower().endswith(tail.lower()) and len(title) > len(tail) + 8:
                    title = title[: -len(tail)].rstrip()
                    break
            if summary.lower().startswith(title.lower()):
                summary = summary[len(title):].strip(" -–—:·")
            # The body is the aggregator's list of related headlines; once the
            # headline and outlet are removed nothing of the item is left.
            if summary.strip().lower() == publisher.lower():
                summary = ""
            names = {
                "agency": f"{publisher} · {source.get('agency', 'Google News')}",
                "agency_ko": f"{publisher} ({source.get('agency_ko', '구글 뉴스 경유')})",
                "publisher_url": publisher_url or None,
            }
        items.append(
            _raw_from(
                source,
                title=title,
                url=absolute_url,
                summary=clip(summary),
                published_at=parse_date(pub),
                **names,
            )
        )
    return items


_LIST_DATE_RE = re.compile(r"(20\d{2})[-./年](\d{1,2})[-./月](\d{1,2})")


def parse_html_list(body: str, source: Dict[str, Any]) -> List[RawReport]:
    """Link harvest for publishers with no feed (WASDE, OPEC press room…).

    No summary: a list page carries headlines and hrefs, and guessing a body
    out of the surrounding markup produced navigation chrome more often than
    prose. The card renders headline-only rows for these, which is exactly
    what the source actually published.
    """
    cfg = source.get("html") or {}
    base = cfg.get("base") or source.get("url") or ""
    href_re = cfg.get("item_href_re") or r"[^\"']+"
    max_items = int(cfg.get("max_items") or 20)
    pattern = re.compile(rf"href=[\"']({href_re})[\"'][^>]*>", re.I | re.S)
    # Chinese headlines run short ("关于对稀土实施出口管制的公告" is 14
    # characters), and a hash slug (MOFCOM's art_5f65b9c9…) is no title.
    min_chars = int(cfg.get("min_title_chars") or 12)
    slug_fallback = cfg.get("slug_fallback", True)
    # List pages that print the date beside each link (MOFCOM: the row's
    # <span>2026-09-28</span>) -- looked for between this anchor and the next.
    date_window = int(cfg.get("date_window") or 0)
    # Keep only headlines matching this (a ministry homepage also links its
    # contact page, party-branch news and white papers).
    title_keep = re.compile(cfg["title_re"]) if cfg.get("title_re") else None
    # A date the URL itself carries (OFAC: /recent-actions/20260930), with
    # groups year, month, day.
    url_date = re.compile(cfg["date_from_url_re"]) if cfg.get("date_from_url_re") else None
    # Lists that cut the visible headline ("...") but keep it whole in the
    # anchor's title attribute (CISA).
    title_attr = bool(cfg.get("title_attr"))
    # Articles told apart only by their query string (content.html?articleId=).
    keep_query = bool(cfg.get("keep_query"))

    def anchors():
        # The anchor's text is whatever sits before its </a>. Card layouts
        # (WGC, ILZSG) wrap a whole teaser in the link, so the closing tag can
        # be kilobytes away; a text that long is not a headline and the slug
        # stands in for it.
        for m in pattern.finditer(body):
            end = body.find("</a>", m.end(), m.end() + 4000)
            inner = body[m.end():end] if end != -1 else ""
            tail = ""
            if date_window and end != -1:
                tail = body[end:end + date_window]
                nxt = tail.find("<a ", 4)
                tail = tail[:nxt] if nxt != -1 else tail
            attr = ""
            if title_attr:
                ta = re.search(r"title=[\"']([^\"']+)[\"']", m.group(0))
                attr = unescape(ta.group(1)) if ta else ""
            yield m.group(1), attr or inner, tail

    items: List[RawReport] = []
    seen = set()
    for href, inner, tail in anchors():
        full = urljoin(base, href)
        key = (full if keep_query else full.split("?", 1)[0]).rstrip("/").lower()
        if key in seen:
            continue
        title = strip_html(inner)
        if len(title) > 200:
            title = ""
        if len(title) < min_chars and not slug_fallback:
            continue
        if len(title) < min_chars:
            # Icon-only or "read more" links: fall back to the slug, which for
            # these publishers is a readable title -- once its %-escapes are
            # decoded (ANRPC's "report%2C june 2026") and its first letter
            # capitalized.
            slug = unquote(full.rstrip("/").rsplit("/", 1)[-1])
            slug = re.sub(r"\.(?:html?|php|aspx?|pdf)$|\.\d+\.html?$", "", slug, flags=re.I)
            title = re.sub(r"\s+", " ", re.sub(r"[-_]+", " ", slug)).strip(" .")
            title = title[:1].upper() + title[1:]
        if len(title) < min_chars:
            continue
        if title_keep and not title_keep.search(title):
            continue
        seen.add(key)
        published = None
        dm = url_date.search(full) if url_date else None
        dm = dm or (_LIST_DATE_RE.search(tail) if tail else None)
        if dm:
            try:
                published = datetime(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)),
                                     tzinfo=timezone.utc).isoformat()
            except ValueError:
                published = None
        items.append(
            _raw_from(source, title=title, url=full, summary="", published_at=published)
        )
        if len(items) >= max_items:
            break
    return items


_DMY_RE = re.compile(r"(\d{1,2})[/.-](\d{1,2})[/.-](20\d{2})")


def parse_html_table(body: str, source: Dict[str, Any]) -> List[RawReport]:
    """Rows of a server-rendered table whose headline sits in its own cell
    and whose link is a bare "Download" (India's DGFT notifications: number,
    year, description, date, PDF).

    cfg ("table"): title_col and date_col are 0-based <td> indexes;
    number_col, when set, prefixes the headline ("Notification 35/2026-27:
    ..."); date_order "dmy" (default) or "ymd"; title_re keeps matching
    headlines only; max_items caps the rows read.
    """
    cfg = source.get("table") or {}
    base = cfg.get("base") or source.get("url") or ""
    title_col = int(cfg.get("title_col", 0))
    date_col = cfg.get("date_col")
    number_col = cfg.get("number_col")
    prefix = cfg.get("number_prefix", "")
    title_keep = re.compile(cfg["title_re"]) if cfg.get("title_re") else None
    max_items = int(cfg.get("max_items") or 30)
    items: List[RawReport] = []
    seen = set()
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S | re.I):
        cells = [strip_html(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S | re.I)]
        if len(cells) <= title_col:
            continue
        title = cells[title_col].strip()
        if not title or (title_keep and not title_keep.search(title)):
            continue
        href = re.search(r"href=[\"']([^\"']+)[\"']", row, re.I)
        if not href:
            continue
        # DGFT's PDF names carry spaces ("Notif 39 E.pdf").
        url = quote(urljoin(base, href.group(1).strip()), safe=":/?&=%#~+,;@!$'()*")
        if url in seen:
            continue
        seen.add(url)
        if number_col is not None and len(cells) > int(number_col) and cells[int(number_col)]:
            title = f"{prefix}{cells[int(number_col)]}: {title}"
        published = None
        if date_col is not None and len(cells) > int(date_col):
            raw = cells[int(date_col)]
            m = _LIST_DATE_RE.search(raw) if cfg.get("date_order") == "ymd" else _DMY_RE.search(raw)
            if m:
                y, mo, d = (m.group(1), m.group(2), m.group(3)) if cfg.get("date_order") == "ymd" \
                    else (m.group(3), m.group(2), m.group(1))
                try:
                    published = datetime(int(y), int(mo), int(d), tzinfo=timezone.utc).isoformat()
                except ValueError:
                    published = None
        items.append(_raw_from(source, title=title, url=url, summary="", published_at=published))
        if len(items) >= max_items:
            break
    return items


def fetch_bytes(url: str, *, user_agent: str, timeout: float = 30.0, limit: int = 12_000_000) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent, "Accept": "application/pdf,*/*"})
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
        return resp.read(limit)


def pdf_text(data: bytes, max_pages: int = 2) -> str:
    """Text of a PDF's first pages, or "" when pypdf is missing or the file
    will not parse. The pipeline must build without it; the workflow installs it."""
    try:
        import io

        from pypdf import PdfReader  # type: ignore
    except Exception:  # noqa: BLE001 -- ImportError, or a broken crypto backend
        return ""
    try:
        reader = PdfReader(io.BytesIO(data))
        return " ".join((page.extract_text() or "") for page in reader.pages[:max_pages])
    except Exception:  # noqa: BLE001
        return ""


def add_pdf_summaries(
    items: List[RawReport], *, fetch_pdf, extract=pdf_text, max_pdfs: int = 3, skip_urls=()
) -> int:
    """Quote the opening of each newest PDF item as its summary.

    Study-group press releases (ILZSG) are PDFs with the month's balance in
    the first paragraph; the list page only gives a file name. Only the
    newest few are fetched per run, and reports already summarized in the
    previous build (skip_urls) are not fetched again.
    """
    done = 0
    for item in items:
        if done >= max_pdfs:
            break
        if item.summary or not item.url.lower().split("?", 1)[0].endswith(".pdf") or item.url in skip_urls:
            continue
        try:
            text = extract(fetch_pdf(item.url))
        except Exception:  # noqa: BLE001
            continue
        done += 1
        text = _WS_RE.sub(" ", text).strip()
        if text:
            item.summary = clip(text)
    return done


_GAIN_CARD_SPLIT_RE = re.compile(r"(?=<time\s+datetime=[\"'])", re.I)
_GAIN_DATETIME_RE = re.compile(r"<time\s+datetime=[\"']([^\"']+)[\"']", re.I)
_GAIN_LINK_RE = re.compile(r'<a\s+href=["\']([^"\']+)["\'][^>]*class=["\'][^"\']*c-card__url[^"\']*["\']', re.I)
_GAIN_TITLE_RE = re.compile(r'c-card__title[^>]*>(.*?)</h3>', re.I | re.S)
_GAIN_SUMMARY_RE = re.compile(r'c-card__content[^>]*>(.*?)</div>', re.I | re.S)


def parse_fas_gain_cards(body: str, source: Dict[str, Any], max_items: int = 40) -> List[RawReport]:
    """USDA FAS GAIN attaché reports (fas.usda.gov/data/search, report_type:10251).

    Moved off gain.fas.usda.gov in 2026; the replacement is a Drupal 10
    Views+Facets listing that server-renders each result as a `.c-card`
    block -- date, title, link and a real summary paragraph are all present
    in the raw HTML, so this is a scrape rather than an API client. Cards
    nest divs too deeply for one balanced-tag regex to bound reliably, so
    the body is cut on every `<time datetime="` boundary (one per card,
    confirmed from a real page source) and each chunk mined independently.
    """
    cfg = source.get("html") or {}
    base = cfg.get("base") or source.get("url") or ""
    chunks = _GAIN_CARD_SPLIT_RE.split(body)[1:]  # [0] is the page header, before any card

    items: List[RawReport] = []
    seen = set()
    for chunk in chunks:
        dt_m = _GAIN_DATETIME_RE.search(chunk)
        link_m = _GAIN_LINK_RE.search(chunk)
        title_m = _GAIN_TITLE_RE.search(chunk)
        if not link_m or not title_m:
            continue
        full = urljoin(base, link_m.group(1))
        key = full.split("?", 1)[0].rstrip("/").lower()
        if key in seen:
            continue
        title = strip_html(title_m.group(1))
        if not title:
            continue
        summary_m = _GAIN_SUMMARY_RE.search(chunk)
        summary = clip(strip_html(summary_m.group(1))) if summary_m else ""
        seen.add(key)
        items.append(
            _raw_from(
                source,
                title=title,
                url=full,
                summary=summary,
                published_at=parse_date(dt_m.group(1)) if dt_m else None,
            )
        )
        if len(items) >= max_items:
            break
    return items


_GAIN_PAGE_LINK_RE = re.compile(
    r"href=[\"'](?:https?://(?:www\.)?fas\.usda\.gov)?(/data/gain/(\d{4})/(\d{2})/[a-z0-9-]+)[\"'?#]", re.I
)
_META_RE = re.compile(r"<meta\s+[^>]*>", re.I)
_META_KEY_RE = re.compile(r"(?:property|name|itemprop)=[\"']([^\"']+)[\"']", re.I)
# Quote-paired: a summary like content="Brazil's crop..." must not stop at
# the apostrophe.
_META_CONTENT_RE = re.compile(r"content=(?:\"([^\"]*)\"|'([^']*)')", re.I)
_TIME_RE = re.compile(r"<time[^>]+datetime=[\"']([^\"']+)[\"']", re.I)
_LD_DATE_RE = re.compile(r"\"datePublished\"\s*:\s*\"([^\"]+)\"")
_PDF_RE = re.compile(r"href=[\"']([^\"']*/data/gain-report/[^\"']+\.pdf)[\"']", re.I)


def _metas(body: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for tag in _META_RE.findall(body):
        k = _META_KEY_RE.search(tag)
        v = _META_CONTENT_RE.search(tag)
        if k and v and k.group(1).lower() not in out:
            out[k.group(1).lower()] = unescape(v.group(1) if v.group(1) is not None else v.group(2)).strip()
    return out


def gain_links(list_html: str) -> List[tuple]:
    """(path, year, month) for every GAIN report a FAS list page links to."""
    seen, out = set(), []
    for path, year, month in _GAIN_PAGE_LINK_RE.findall(list_html):
        if path not in seen:
            seen.add(path)
            out.append((path, int(year), int(month)))
    return out


def parse_fas_gain_page(body: str, url: str, year: int, month: int, source: Dict[str, Any]) -> Optional[RawReport]:
    """One GAIN report page (fas.usda.gov/data/gain/YYYY/MM/slug).

    The page is server-rendered with Open Graph tags: og:title is the report
    title as FAS lists it ("Malaysia: Oilseeds and Products Update") and the
    description is the report's own summary paragraph. The date comes from the
    page when it carries one inside the URL's month; otherwise from the URL.
    """
    meta = _metas(body)
    title = meta.get("og:title") or meta.get("twitter:title") or ""
    if not title:
        m = re.search(r"<title[^>]*>(.*?)</title>", body, re.I | re.S)
        title = strip_html(m.group(1)).split(" | ")[0] if m else ""
    title = strip_html(title)
    if not title:
        return None
    summary = meta.get("og:description") or meta.get("description") or ""
    published, precision = None, "month"
    for raw in [meta.get("article:published_time", "")] + _TIME_RE.findall(body) + _LD_DATE_RE.findall(body):
        iso = parse_date(raw)
        if iso and iso[:7] == f"{year:04d}-{month:02d}":
            published, precision = iso, "day"
            break
    if published is None:
        published = datetime(year, month, 1, tzinfo=timezone.utc).isoformat()
    item = _raw_from(source, title=title, url=url, summary=clip(strip_html(summary)), published_at=published)
    item.date_precision = precision
    return item


def fetch_fas_gain_pages(
    source: Dict[str, Any], *, fetch, max_items: int, now: Optional[datetime] = None,
    known: Optional[List[RawReport]] = None, pause=None,
) -> Dict[str, Any]:
    """GAIN reports gathered from FAS's commodity and country pages.

    fas.usda.gov/data/search -- the only page that lists every GAIN report --
    answers "Access Denied" to Actions runners (urllib, browser headers, a
    Chrome TLS fingerprint and a real headless Chrome alike; checked
    2026-09-26 with tools/ops/feed_probe.py). The commodity pages
    (/data/commodities/<x>) and country pages (/regions/<x>) are not blocked
    and each links its latest few GAIN reports, and the report pages
    themselves are readable, so the list is assembled from those.

    `fetch(url) -> str` is injected so fixture builds and tests run offline.
    `known` are the reports the last build already read; their pages are not
    fetched again. `pause()` runs between requests (a delay, live only). Five
    list pages failing in a row stops the run: that is a block, and asking
    forty more times only makes it last longer.
    """
    pause = pause or (lambda: None)
    known_by_url = {r.url: r for r in (known or [])}
    cfg = source.get("html") or {}
    base = cfg.get("base") or "https://www.fas.usda.gov"
    now = now or datetime.now(timezone.utc)
    max_age_days = int(cfg.get("max_age_days") or 150)
    max_pages = int(cfg.get("max_pages") or max_items)
    exclude = re.compile(cfg["exclude_slug_re"]) if cfg.get("exclude_slug_re") else None
    slug_hints: Dict[str, List[str]] = cfg.get("slug_commodities") or {}

    lists_ok, errors, failed_in_row = 0, [], 0
    found: Dict[str, tuple] = {}
    for n, path in enumerate(cfg.get("list_urls") or []):
        if n:
            pause()
        try:
            html = fetch(urljoin(base, path))
        except Exception as exc:  # noqa: BLE001 -- one dead list page must not sink the rest
            errors.append(f"{path}: {type(exc).__name__}")
            failed_in_row += 1
            if failed_in_row >= 5 and not lists_ok:
                break
            continue
        failed_in_row = 0
        lists_ok += 1
        for link, year, month in gain_links(html):
            slug = link.rsplit("/", 1)[-1]
            if exclude and exclude.search(slug):
                continue
            age = (now - datetime(year, month, 1, tzinfo=timezone.utc)).days
            if age > max_age_days or age < -31:
                continue
            found.setdefault(link, (year, month))
    if not lists_ok:
        return {"ok": False, "items": [], "error": "no list page answered: " + "; ".join(errors[:3])}

    newest_first = sorted(found.items(), key=lambda kv: kv[1], reverse=True)[:max_pages]
    items: List[RawReport] = []
    reused = 0
    for link, (year, month) in newest_first:
        url = urljoin(base, link)
        if url in known_by_url:
            items.append(known_by_url[url])
            reused += 1
            continue
        pause()
        try:
            body = fetch(url)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{link}: {type(exc).__name__}")
            continue
        item = parse_fas_gain_page(body, url, year, month, source)
        if item is None:
            continue
        slug = link.rsplit("/", 1)[-1]
        hints = [c for key, cs in slug_hints.items() if key in slug for c in cs]
        if hints:
            item.commodity_hint = list(dict.fromkeys(hints))
        items.append(item)
    return {"ok": True, "items": items, "error": None,
            "note": f"{lists_ok} list pages, {len(found)} reports linked, {len(items) - reused} read, {reused} already known"
            + (f"; {len(errors)} failed" if errors else "")}


# --------------------------------------------------------------------------
# Standing report pages
#
# Many of the reports a commodity desk actually reads are not in any feed:
# USDA FAS's "World Markets and Trade" circulars sit at one fixed PDF address
# that is overwritten every month, ERS's market outlooks are a topic page
# stamped "Updated: 11/16/2026", FAO GIEWS keeps one brief per country with a
# "Reference Date", the World Bank's Pink Sheet is a link on a landing page.
# Each page is read for the date of the issue it currently carries, and that
# issue becomes one report. The issue date goes into the link (#issue-...), so
# next month's issue is a new report and this month's stays in the archive.
#
# Added 2026-12-09: USDA FAS GAIN (fas.usda.gov) has answered 403 to every
# Actions run since 2026-11-28, which emptied the country windows of rice and
# others; these pages are on other hosts and answer an honest User-Agent.
# --------------------------------------------------------------------------

_MONTHS = ("January February March April May June July August September "
           "October November December").split()
_MONTH_RE = re.compile(r"\b(" + "|".join(_MONTHS) + r")\s+(20\d\d)\b")


def fetch_with_headers(url: str, *, user_agent: str, timeout: float = 40.0,
                       limit: int = 15_000_000) -> tuple:
    req = urllib.request.Request(url, headers={
        "User-Agent": user_agent,
        "Accept": "text/html,application/pdf,*/*",
        "Accept-Language": "en",
    })
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
        return resp.read(limit), {k.lower(): v for k, v in resp.headers.items()}


def _decode(raw: bytes) -> str:
    for enc in ("utf-8", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def _release_list_date(text: str, spec: Dict[str, Any], now: datetime) -> Optional[datetime]:
    """The latest date not after `now` in a published release calendar
    ("Monthly release dates for 2026: 2 January, 6 February, ...")."""
    m = re.search(spec["release_list_re"], text)
    if not m:
        return None
    year = int(m.group(1))
    best = None
    for d, mon in re.findall(r"(\d{1,2})\s+(" + "|".join(_MONTHS) + r")", m.group(2)):
        dt = datetime(year, _MONTHS.index(mon) + 1, int(d), tzinfo=timezone.utc)
        if dt <= now and (best is None or dt > best):
            best = dt
    return best


def standing_issue_date(spec: Any, *, text: str, link: Optional[str], headers: Dict[str, str],
                        now: datetime) -> tuple:
    """(datetime, precision) of the issue a page carries, or (None, None)."""
    spec = spec or "last_modified"
    if spec == "last_modified":
        raw = headers.get("last-modified")
        if not raw:
            return None, None
        try:
            return email.utils.parsedate_to_datetime(raw).astimezone(timezone.utc), "day"
        except (TypeError, ValueError, IndexError):
            return None, None
    if spec == "text_month":
        m = _MONTH_RE.search(text)
        if not m:
            return None, None
        return datetime(int(m.group(2)), _MONTHS.index(m.group(1)) + 1, 1, tzinfo=timezone.utc), "month"
    if isinstance(spec, dict) and spec.get("release_list_re"):
        dt = _release_list_date(text, spec, now)
        return (dt, "day") if dt else (None, None)
    if isinstance(spec, dict) and spec.get("re"):
        hay = link if spec.get("from") == "link" else text
        m = re.search(spec["re"], hay or "")
        if not m:
            return None, None
        try:
            dt = datetime.strptime(" ".join(g for g in m.groups() if g), spec["fmt"])
        except ValueError:
            return None, None
        return dt.replace(tzinfo=timezone.utc), spec.get("precision", "day")
    return None, None


def standing_page_item(page: Dict[str, Any], source: Dict[str, Any], body: bytes,
                       headers: Dict[str, str], *, now: datetime,
                       extract_pdf=pdf_text) -> Optional[RawReport]:
    """The issue a standing page currently carries, as one report."""
    is_pdf = body[:5] == b"%PDF-"
    html = "" if is_pdf else _decode(body)
    text = _WS_RE.sub(" ", extract_pdf(body, max_pages=1)) if is_pdf else strip_html(html)
    if not text:
        return None
    link = None
    if page.get("link_re"):
        m = re.search(page["link_re"], html)
        if not m:
            return None  # the page no longer links the report: a layout change, not an issue
        link = urljoin(page["url"], unescape(m.group(0)))
    dt, precision = standing_issue_date(page.get("date"), text=text, link=link, headers=headers, now=now)
    if dt is None:
        return None
    if (now - dt).days > int(page.get("max_age_days") or source.get("max_age_days") or 400):
        return None  # a page nobody has updated in over a year is not this season's report
    issue = dt.strftime("%Y-%m" if precision == "month" else "%Y-%m-%d")
    url = link or page.get("item_url") or page["url"]
    if not link:
        url = f"{url}#issue-{issue}"
    summary = ""
    after = page.get("summary_after")
    if after:
        m = re.search(after, text)
        if m:
            summary = text[m.end():]
    elif is_pdf:
        m = _MONTH_RE.search(text)
        summary = text[m.end():] if m else ""
    if page.get("summary_until"):
        summary = re.split(page["summary_until"], summary, maxsplit=1)[0]
    item = _raw_from(
        source,
        title=f"{page['title']} ({dt:%B %Y})",
        url=url,
        summary=clip(summary.strip()),
        published_at=dt.isoformat(),
    )
    item.date_precision = precision
    item.fixed_commodities = list(page.get("commodities") or [])
    item.fixed_country = page.get("country") or None
    return item


def fetch_standing_pages(source: Dict[str, Any], *, fetch, now: Optional[datetime] = None,
                         pause=None, extract_pdf=None) -> Dict[str, Any]:
    """`fetch(url) -> (bytes, headers)` is injected so tests run offline."""
    now = now or datetime.now(timezone.utc)
    pause = pause or (lambda: None)
    items: List[RawReport] = []
    errors: List[str] = []
    pages = source.get("pages") or []
    for n, page in enumerate(pages):
        if n:
            pause()
        try:
            body, headers = fetch(page["url"])
        except Exception as exc:  # noqa: BLE001 -- one dead page must not sink the rest
            errors.append(f"{page['url']}: {type(exc).__name__}")
            continue
        item = standing_page_item(page, source, body, headers, now=now,
                                  extract_pdf=extract_pdf or pdf_text)
        if item is None:
            errors.append(f"{page['url']}: no dated issue")
            continue
        items.append(item)
    if not items and errors:
        return {"ok": False, "items": [], "error": "; ".join(errors[:3])}
    return {"ok": True, "items": items, "error": None,
            **({"note": f"{len(items)} of {len(pages)} pages; " + "; ".join(errors[:4])} if errors else {})}


def fetch_source(
    source: Dict[str, Any], *, user_agent: str, timeout: float, max_items: int,
    known: Optional[List[RawReport]] = None,
) -> Dict[str, Any]:
    sid = source["id"]
    max_items = int(source.get("max_items") or max_items)
    if source.get("kind") == "fas_gain_pages":
        delay = float((source.get("html") or {}).get("delay_sec", 1.0))
        res = fetch_fas_gain_pages(
            source,
            fetch=lambda u: fetch_text(u, user_agent=user_agent, timeout=timeout),
            max_items=max_items,
            known=known,
            pause=lambda: time.sleep(delay),
        )
        return {"source_id": sid, "ok": res["ok"], "items": res["items"],
                "count": len(res["items"]), "error": res["error"], "note": res.get("note")}
    if source.get("kind") == "standing_pages":
        res = fetch_standing_pages(
            source,
            fetch=lambda u: fetch_with_headers(u, user_agent=user_agent, timeout=timeout + 20),
            pause=lambda: time.sleep(float(source.get("delay_sec", 1.0))),
        )
        return {"source_id": sid, "ok": res["ok"], "items": res["items"],
                "count": len(res["items"]), "error": res["error"], "note": res.get("note")}
    if source.get("kind") == "federal_register":
        seen: Dict[str, RawReport] = {}
        errors: List[str] = []
        for url in federal_register_urls(source):
            try:
                for it in parse_federal_register(fetch_text(url, user_agent=user_agent, timeout=timeout), source):
                    seen.setdefault(it.url, it)
            except Exception as exc:  # noqa: BLE001 -- one term failing must not lose the rest
                errors.append(f"{type(exc).__name__}")
        items = list(seen.values())
        if not items and errors:
            return {"source_id": sid, "ok": False, "items": [], "count": 0,
                    "error": f"all_queries_failed: {errors[0]}"}
        return {"source_id": sid, "ok": True, "items": items, "count": len(items), "error": None,
                **({"note": f"{len(errors)} of {len(federal_register_urls(source))} queries failed"} if errors else {})}
    try:
        if source.get("post") is not None:
            body = fetch_post_text(source["url"], source["post"], user_agent=user_agent, timeout=timeout)
        else:
            body = fetch_text(source["url"], user_agent=user_agent, timeout=timeout,
                              browser=source.get("headers") == "browser")
        if source.get("json_field"):
            # The endpoint answers JSON whose one field is the list's HTML.
            body = str(json.loads(body).get(source["json_field"]) or "")
    except Exception as exc:  # noqa: BLE001 -- one dead publisher must not fail the build
        return {"source_id": sid, "ok": False, "items": [], "count": 0,
                "error": f"{type(exc).__name__}: {exc}"}

    kind = source.get("kind", "rss")
    if kind == "rss":
        low = body[:4000].lower()
        if "<rss" not in low and "<feed" not in low and "<rdf" not in low:
            # Agencies answer a retired feed URL with their 200-OK homepage,
            # which parses as zero items and looks like a quiet week.
            return {"source_id": sid, "ok": False, "items": [], "count": 0,
                    "error": "not_a_feed_payload"}
        items = parse_feed(body, source, max_items=max_items)
    elif kind == "html_list":
        items = parse_html_list(body, source)
        if (source.get("html") or {}).get("pdf_summary"):
            known_by_url = {r.url: r for r in (known or []) if r.summary}
            for it in items:
                if it.url in known_by_url:
                    it.summary = known_by_url[it.url].summary
            add_pdf_summaries(
                items,
                fetch_pdf=lambda u: fetch_bytes(u, user_agent=user_agent, timeout=timeout + 10),
                skip_urls=set(known_by_url),
            )
    elif kind == "fas_gain_cards":
        items = parse_fas_gain_cards(body, source, max_items=max_items)
    elif kind == "html_table":
        items = parse_html_table(body, source)

    else:
        return {"source_id": sid, "ok": False, "items": [], "count": 0,
                "error": f"unknown_kind:{kind}"}
    return {"source_id": sid, "ok": True, "items": items, "count": len(items), "error": None}


FR_API = "https://www.federalregister.gov/api/v1/documents.json"
FR_FIELDS = ("title", "abstract", "html_url", "publication_date", "agency_names", "type")


def federal_register_urls(source: Dict[str, Any]) -> List[str]:
    """One API query per search term. The HTML search pages (and their RSS)
    sit behind a bot-check; the JSON API does not."""
    cfg = source.get("federal_register") or {}
    per_page = int(cfg.get("per_page") or 15)
    urls = []
    for term in cfg.get("terms") or []:
        q = [("per_page", str(per_page)), ("order", "newest"), ("conditions[term]", term)]
        q += [(f"fields[]", f) for f in FR_FIELDS]
        urls.append(f"{FR_API}?{urllib.parse.urlencode(q)}")
    return urls


def parse_federal_register(body: str, source: Dict[str, Any]) -> List[RawReport]:
    """Federal Register documents.json -> reports.

    The API matches a term anywhere in the full text, so most hits are not
    about the mineral; the title and abstract are what the commodity tagger
    reads afterwards, and a document that does not name it there is dropped.
    """
    try:
        rows = json.loads(body).get("results") or []
    except (ValueError, AttributeError):
        return []
    # (title_exclude is also applied in build.py, so reports carried over from
    # an earlier build are filtered the same way.)
    exclude = re.compile(source.get("title_exclude") or r"(?!x)x", re.I)
    items: List[RawReport] = []
    for r in rows:
        title = strip_html(str(r.get("title") or "")).strip()
        url = str(r.get("html_url") or "").strip()
        if not title or not url or exclude.search(title):
            continue
        abstract = strip_html(str(r.get("abstract") or "")).strip()
        agencies = "; ".join(r.get("agency_names") or [])
        summary = f"{agencies}: {abstract}" if agencies and abstract else (abstract or agencies)
        items.append(_raw_from(source, title=title, url=url, summary=clip(summary),
                               published_at=parse_date(str(r.get("publication_date") or ""))))
    return items


def report_id(raw: RawReport) -> str:
    return hashlib.sha1(f"{raw.source_id}|{raw.url}".encode()).hexdigest()[:16]
