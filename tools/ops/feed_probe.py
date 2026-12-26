#!/usr/bin/env python3
"""Check candidate report feeds from a GitHub Actions runner.

The Claude Code sessions that edit scripts/commodity_reports/config/sources.json
cannot reach most publishers (their egress proxy refuses the CONNECT), so a
feed URL written there is a guess until a runner fetches it. This script is
that fetch, for a whole list at once, before anything is enabled.

For each target in feed_probe_targets.json it reports the HTTP status, whether
the body is RSS/Atom/RDF, how many items it carries and how recent the newest
one is. An HTML page is searched for the feeds it advertises
(<link rel="alternate" type="application/rss+xml">, plus hrefs that look like
feed paths), and those are fetched too, so a publisher's real feed URL is
found rather than guessed. `link_re` counts matching hrefs on an HTML page,
for publishers that only have a list page (html_list sources).

`variants` refetches a blocked URL with other client fingerprints -- the
pipeline's own urllib request, browser-like headers, and curl_cffi
impersonating Chrome's TLS handshake when it is installed -- to tell a
User-Agent rule from a TLS fingerprint rule (what Akamai Bot Manager uses).

Read-only: GETs only, nothing written anywhere but stdout and, on Actions,
the job summary.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse

HERE = Path(__file__).resolve().parent
TARGETS = HERE / "feed_probe_targets.json"
PIPELINE_UA = "GlobalTradeDashboard-CommodityReports/1.0 (+research; official sources only)"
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
PIPELINE_HEADERS = {
    "User-Agent": PIPELINE_UA,
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, text/html, */*",
    "Accept-Language": "en,pt;q=0.8,es;q=0.8,fr;q=0.6",
}
TIMEOUT = 20.0
MAX_DISCOVERED = 4

_ALT_RE = re.compile(r"<link\b[^>]*>", re.I)
_HREF_RE = re.compile(r"href=[\"']([^\"'#]+)[\"']", re.I)
_TYPE_RE = re.compile(r"type=[\"'](application/(?:rss|atom|rdf)\+xml|text/xml|application/xml)[\"']", re.I)
_FEEDISH_RE = re.compile(r"(?:/rss(?:[./?_-]|$)|/feed/?$|/feeds?/|\.rss$|\.atom$|rss\.xml|atom\.xml|format=feed)", re.I)


def _get(url: str, headers: Dict[str, str], post: Optional[str] = None) -> Dict[str, Any]:
    # `post`: a form body for the JSON endpoints a rendered page calls
    # (render's xhr list). Still read-only -- these are the page's own queries.
    if post is not None:
        headers = {**headers, "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                   "X-Requested-With": "XMLHttpRequest"}
    req = urllib.request.Request(url, headers=headers, method="POST" if post is not None else "GET",
                                 data=post.encode() if post is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl.create_default_context()) as resp:
            body = resp.read(12_000_000)
            return {"status": resp.status, "ctype": resp.headers.get("Content-Type", ""),
                    "final": resp.geturl(), "body": body, "server": resp.headers.get("Server", "")}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code, "ctype": exc.headers.get("Content-Type", "") if exc.headers else "",
                "final": url, "body": exc.read(20_000) if hasattr(exc, "read") else b"",
                "server": exc.headers.get("Server", "") if exc.headers else ""}
    except Exception as exc:  # noqa: BLE001 -- a probe reports, never raises
        return {"status": None, "error": f"{type(exc).__name__}: {exc}"[:160], "body": b"", "ctype": "", "final": url}


def _get_impersonated(url: str) -> Dict[str, Any]:
    try:
        from curl_cffi import requests as creq  # type: ignore
    except ImportError:
        return {"status": None, "error": "curl_cffi not installed", "body": b"", "ctype": "", "final": url}
    try:
        r = creq.get(url, impersonate="chrome", timeout=TIMEOUT, allow_redirects=True)
        return {"status": r.status_code, "ctype": r.headers.get("Content-Type", ""), "final": str(r.url),
                "body": r.content[:12_000_000], "server": r.headers.get("Server", "")}
    except Exception as exc:  # noqa: BLE001
        return {"status": None, "error": f"{type(exc).__name__}: {exc}"[:160], "body": b"", "ctype": "", "final": url}


def _text(body: bytes) -> str:
    if body.startswith(b"\xef\xbb\xbf"):
        body = body[3:]
    for enc in ("utf-8", "cp1252", "latin-1"):
        try:
            return body.decode(enc)
        except UnicodeDecodeError:
            continue
    return body.decode("utf-8", errors="replace")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _date(raw: str) -> Optional[datetime]:
    raw = (raw or "").strip()
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = parsedate_to_datetime(raw)
        except (TypeError, ValueError, IndexError):
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def feed_summary(text: str) -> Optional[Dict[str, Any]]:
    head = text[:4000].lower()
    if "<rss" not in head and "<feed" not in head and "<rdf" not in head:
        return None
    try:
        root = ET.fromstring(text.encode("utf-8"))
    except ET.ParseError as exc:
        return {"items": 0, "parse_error": str(exc)[:80]}
    entries = [el for el in root.iter() if _local(el.tag) in {"item", "entry"}]
    titles: List[str] = []
    newest: Optional[datetime] = None
    for el in entries:
        for ch in el:
            name = _local(ch.tag)
            if name == "title" and len(titles) < 3:
                titles.append(re.sub(r"\s+", " ", "".join(ch.itertext())).strip()[:90])
            elif name in {"pubDate", "published", "updated", "date"}:
                d = _date("".join(ch.itertext()))
                if d and (newest is None or d > newest):
                    newest = d
    return {"items": len(entries), "newest": newest.date().isoformat() if newest else None, "titles": titles}


def discover(url: str, html: str, limit: int = MAX_DISCOVERED) -> List[str]:
    found: List[str] = []
    for tag in _ALT_RE.findall(html):
        if "alternate" in tag.lower() and _TYPE_RE.search(tag):
            m = _HREF_RE.search(tag)
            if m:
                found.append(urljoin(url, unescape(m.group(1))))
    host = urlparse(url).netloc
    for href in _HREF_RE.findall(html):
        full = urljoin(url, unescape(href))
        if urlparse(full).netloc == host and _FEEDISH_RE.search(full) and not full.lower().endswith((".pdf", ".xlsx")):
            found.append(full)
    out: List[str] = []
    for f in found:
        if f not in out and f.rstrip("/") != url.rstrip("/"):
            out.append(f)
    return out[:limit]


_ANCHOR_RE = re.compile(r"<a\b[^>]*href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", re.I | re.S)


def pdf_text(body: bytes, chars: int = 900, tail: bool = False) -> str:
    """First characters of a PDF's text (needs pypdf; empty when it is not installed or not a PDF)."""
    if not body.startswith(b"%PDF"):
        return ""
    try:
        import io
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(body))
        text = " ".join((page.extract_text() or "") for page in reader.pages[:10])
        flat = re.sub(r"\s+", " ", text)
        return f"[{len(reader.pages)} pages, {len(flat)} chars] " + (flat[-chars:] if tail else flat[:chars])
    except Exception as exc:  # noqa: BLE001
        return f"pdf read failed: {exc}"


def page_context(text: str, patterns: List[str], width: int = 200, limit: int = 3) -> List[str]:
    """Snippets of the page's visible text around each pattern (a regex)."""
    visible = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", text)
    visible = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", visible)))
    out: List[str] = []
    for pat in patterns:
        for i, m in enumerate(re.finditer(pat, visible)):
            if i >= limit:
                break
            out.append(f"[{pat}] ..." + visible[max(0, m.start() - width): m.end() + width] + "...")
    return out


def visible_text(html: str, chars: int, start: Optional[str] = None) -> str:
    visible = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", html)
    visible = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", visible))).strip()
    if start:
        m = re.search(start, visible)
        if m:
            visible = visible[m.start():]
    return visible[:chars]


def describe(res: Dict[str, Any], link_re: Optional[str] = None, samples: int = 4, show_body: int = 0,
             link_text: bool = False, context: Optional[List[str]] = None, context_width: int = 200,
             pdf_chars: int = 0, pdf_tail: bool = False) -> Dict[str, Any]:
    out: Dict[str, Any] = {"status": res.get("status")}
    if res.get("error"):
        out["error"] = res["error"]
    if res.get("final") and res.get("final") != res.get("url"):
        out["final"] = res["final"]
    body = res.get("body") or b""
    text = _text(body)
    fs = feed_summary(text) if body else None
    if fs is not None:
        out["feed"] = fs
    elif body:
        out["html_bytes"] = len(body)
        m = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
        if m:
            out["page_title"] = re.sub(r"\s+", " ", unescape(m.group(1))).strip()[:70]
        if res.get("status") and res["status"] >= 400:
            out["server"] = res.get("server", "")
            low = text.lower()
            out["block_hint"] = next((k for k in ("akamai", "cloudflare", "access denied", "captcha", "incapsula", "forbidden") if k in low), "")
        if link_re:
            links = []
            if link_text:
                # "url | anchor text": what a list-page parser would title it.
                seen = set()
                for href, inner in _ANCHOR_RE.findall(text):
                    full = urljoin(res.get("final") or "", unescape(href))
                    if re.search(link_re, full) and full not in seen:
                        seen.add(full)
                        label = re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", inner))).strip()
                        links.append(f"{full} | {label[:150]}")
            else:
                for href in _HREF_RE.findall(text):
                    full = urljoin(res.get("final") or "", unescape(href))
                    if re.search(link_re, full) and full not in links:
                        links.append(full)
            out["links"] = len(links)
            out["link_samples"] = links[:samples]
        if show_body:
            out["body_head"] = re.sub(r"\s+", " ", text)[:show_body]
        if context:
            out["context"] = page_context(text, context, context_width)
    if pdf_chars and body.startswith(b"%PDF"):
        out["pdf"] = pdf_text(body, pdf_chars, pdf_tail)
        out.setdefault("html_bytes", len(body))
    return out


_SCRIPT_SRC_RE = re.compile(r"<script[^>]+src=[\"']([^\"']+)[\"']", re.I)
_API_RE = re.compile(r"[\"'`](https?://[^\"'`\s]*(?:api|Api|API)[^\"'`\s]*|/[A-Za-z0-9_/-]*api/[A-Za-z0-9_/{}.-]+)[\"'`]")


def script_endpoints(url: str, html: str) -> List[str]:
    """For single-page apps: the API paths their bundles call."""
    found: List[str] = []
    for src in _SCRIPT_SRC_RE.findall(html)[:8]:
        full = urljoin(url, unescape(src))
        res = _get(full, BROWSER_HEADERS)
        for m in _API_RE.findall(_text(res.get("body") or b"")):
            if m not in found:
                found.append(m)
    return found[:40]


def rendered(url: str, link_re: Optional[str], samples: int = 6, link_text: bool = False,
             context: Optional[List[str]] = None, context_width: int = 200,
             js: Optional[str] = None) -> Dict[str, Any]:
    """Load the page in the runner's installed Chrome (runs the page's JS).

    Also lists the XHR/fetch calls the page made: a JS-rendered list usually
    reads a JSON or HTML-fragment endpoint, which a collector can call
    directly instead of driving a browser every run.
    """
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError:
        return {"status": None, "error": "playwright not installed"}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page()
            calls: List[str] = []
            page.on("request", lambda r: calls.append(f"{r.method} {r.url}" + (f" body={r.post_data[:160]}" if r.post_data else ""))
                    if r.resource_type in ("xhr", "fetch") else None)
            resp = page.goto(url, wait_until="domcontentloaded", timeout=90000)
            page.wait_for_timeout(8000)
            if js:
                # A menu reached only through a JS call (KTC's goMenu(37)).
                try:
                    page.evaluate(js)
                except Exception:  # noqa: BLE001 -- navigation tears down the context
                    pass
                page.wait_for_timeout(8000)
            html = page.content()
            status = resp.status if resp else None
            # A challenge page that resolves reloads itself; take the final state.
            out = describe({"status": status, "body": html.encode("utf-8"), "final": page.url, "url": url},
                           link_re, samples, link_text=link_text, context=context, context_width=context_width)
            out["xhr"] = calls[:25]
            browser.close()
            return out
    except Exception as exc:  # noqa: BLE001
        return {"status": None, "error": f"{type(exc).__name__}: {exc}"[:200]}


def gnews_resolve_check(body: bytes, limit: int) -> List[str]:
    """Try the pipeline's own Google News resolver on the first items of a
    Google News feed and say what came back (resolved address, whether it sits
    on the outlet's own domain). Needs the commodity_reports package."""
    import time as _time
    sys.path.insert(0, str(HERE.parent.parent / "New for anti" / "scripts" / "commodity_reports"))
    from commodity_reports.newsfilter import resolve_google_news_url, same_outlet  # type: ignore

    def get(u: str) -> str:
        r = _get(u, BROWSER_HEADERS)
        return _text(r.get("body") or b"")

    def post(u: str, data: str) -> str:
        req = urllib.request.Request(u, data=data.encode(), method="POST", headers={
            **BROWSER_HEADERS, "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"})
        with urllib.request.urlopen(req, timeout=25, context=ssl.create_default_context()) as resp:
            return resp.read().decode("utf-8", "replace")

    out: List[str] = []
    items = re.findall(r"<item>(.*?)</item>", _text(body), re.S)[:limit]
    for item in items:
        link = (re.search(r"<link>(.*?)</link>", item, re.S) or [None, ""])[1].strip()
        src = re.search(r'<source url="([^"]*)">(.*?)</source>', item, re.S)
        title = re.sub(r"<[^>]+>", "", (re.search(r"<title>(.*?)</title>", item, re.S) or [None, ""])[1])[:60]
        t0 = _time.time()
        resolved = resolve_google_news_url(link, get=get, post=post)
        out.append(f"  gnews {'OK ' if resolved else 'NONE'} {round(_time.time()-t0,1)}s outlet_match={same_outlet(resolved or '', src.group(1) if src else None)} "
                   f"| {title} | {(resolved or '')[:90]} | source={(src.group(1) if src else '')}")
        _time.sleep(1.0)
    return out


def probe(target: Dict[str, Any]) -> Dict[str, Any]:
    url = target["url"]
    link_re = target.get("link_re")
    samples = int(target.get("samples", 4))
    show_body = int(target.get("show_body", 0))
    primary = BROWSER_HEADERS if target.get("headers") == "browser" else PIPELINE_HEADERS
    raw: Dict[str, Dict[str, Any]] = {"pipeline": _get(url, primary, target.get("post"))}
    blocked = not raw["pipeline"].get("status") or raw["pipeline"]["status"] >= 400
    if (target.get("variants") or blocked) and not target.get("no_variants"):
        raw["browser"] = _get(url, BROWSER_HEADERS)
        raw["impersonate"] = _get_impersonated(url)
    report: Dict[str, Any] = {"id": target["id"], "group": target.get("group", ""), "url": url}
    for key, res in raw.items():
        res["url"] = url
        report[key] = describe(res, link_re, samples, show_body, bool(target.get("link_text")),
                                  target.get("context"), int(target.get("context_width", 200)),
                                  int(target.get("pdf_text", 0)), bool(target.get("pdf_tail")))
        if target.get("text"):
            # Read the page: its visible text from `text_start` (a regex, to
            # skip the site's navigation) for `text` characters.
            report[key]["text"] = visible_text(_text(res.get("body") or b""), int(target["text"]),
                                               target.get("text_start"))
        if target.get("find"):
            # Smoke checks: is each string in the body? (a deployed menu item,
            # a cache-busting version, a config key)
            body_text = _text(res.get("body") or b"")
            report[key]["found"] = {f: (f in body_text) for f in target["find"]}
    if target.get("gnews_resolve"):
        report["gnews"] = gnews_resolve_check(raw["pipeline"].get("body") or b"", int(target["gnews_resolve"]))
    if target.get("render"):
        report["render"] = rendered(url, link_re, samples, bool(target.get("link_text")), target.get("context"), int(target.get("context_width", 200)), target.get("render_js"))
    # Feed discovery from the first variant that got a readable page.
    for key, res in raw.items():
        if target.get("discover") is False:
            break
        d = report[key]
        if d.get("html_bytes") and (d.get("status") or 0) < 400:
            page_url = res.get("final") or url
            html = _text(res["body"])
            report["discovered"] = []
            limit = 40 if target.get("list_feeds") else MAX_DISCOVERED
            for f in discover(page_url, html, limit):
                fr = _get(f, PIPELINE_HEADERS)
                fr["url"] = f
                fd = describe(fr)
                fd["url"] = f
                report["discovered"].append(fd)
            if target.get("scripts"):
                report["endpoints"] = script_endpoints(page_url, html)
            break
    return report


def line(r: Dict[str, Any]) -> str:
    def fmt(d: Dict[str, Any]) -> str:
        if not d:
            return "-"
        s = str(d.get("status"))
        if d.get("error"):
            s += f" {d['error']}"
        if "feed" in d:
            f = d["feed"]
            s += f" FEED items={f.get('items')} newest={f.get('newest')} {f.get('titles', [])[:2]}"
            if f.get("parse_error"):
                s += f" parse_error={f['parse_error']}"
        elif "html_bytes" in d:
            s += f" html={d['html_bytes']} title={d.get('page_title', '')!r}"
            if "links" in d:
                s += f" links={d['links']} {d.get('link_samples', [])}"
            if d.get("body_head"):
                s += f" body={d['body_head']!r}"
            for c in d.get("context", []):
                s += f"\n      ctx {c}"
            if d.get("pdf"):
                s += f"\n      pdf {d['pdf']}"
            if d.get("block_hint") is not None and (d.get("status") or 0) >= 400:
                s += f" server={d.get('server', '')!r} hint={d.get('block_hint')!r}"
        if d.get("found"):
            s += f" found={d['found']}"
        if d.get("final"):
            s += f" -> {d['final']}"
        return s

    out = [f"### [{r['group']}] {r['id']}  {r['url']}", f"  pipeline: {fmt(r['pipeline'])}"]
    for key in ("pipeline", "browser", "impersonate"):
        if r.get(key, {}).get("text"):
            out.append(f"  text[{key}]: {r[key]['text']}")
            break
    if "browser" in r:
        out.append(f"  browser: {fmt(r['browser'])}")
        out.append(f"  impersonate: {fmt(r['impersonate'])}")
    if "render" in r:
        out.append(f"  render: {fmt(r['render'])}")
        for call in r["render"].get("xhr") or []:
            out.append(f"      xhr {call}")
    if r.get("endpoints"):
        out.append(f"  endpoints: {r['endpoints']}")
    for d in r.get("discovered", []):
        out.append(f"  found {d['url']}: {fmt(d)}")
    out.extend(r.get("gnews", []))
    return "\n".join(out)


def site_of(url: str) -> str:
    """The registrable-ish site of a URL: mofcom.gov.cn for both
    www.mofcom.gov.cn and aqygzj.mofcom.gov.cn."""
    host = urlparse(url).netloc.lower().split(":")[0]
    parts = host.split(".")
    keep = 3 if len(parts) >= 3 and parts[-2] in {"gov", "com", "org", "go", "ac", "co", "edu", "net"} else 2
    return ".".join(parts[-keep:])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--targets", default=str(TARGETS))
    ap.add_argument("--only", help="comma-separated groups")
    ap.add_argument("--json-out")
    args = ap.parse_args()
    targets = json.loads(Path(args.targets).read_text(encoding="utf-8"))["targets"]
    # "skip": true keeps a target on file (what was checked, and how) without
    # fetching it again on every push.
    targets = [t for t in targets if not t.get("skip")]
    if args.only:
        groups = set(args.only.split(","))
        targets = [t for t in targets if t.get("group") in groups]
    # Targets on one site run one after another, `delay` seconds apart (some
    # government sites -- Indonesia's ESDM, China's MOFCOM -- block a burst of
    # requests); different sites still run in parallel.
    groups: Dict[str, List[int]] = {}
    for i, t in enumerate(targets):
        groups.setdefault(site_of(t["url"]), []).append(i)
    results: Dict[int, Dict[str, Any]] = {}

    def run_site(indices: List[int]) -> None:
        for n, i in enumerate(indices):
            if n:
                time.sleep(float(targets[i].get("delay", 0)))
            results[i] = probe(targets[i])

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(run_site, groups.values()))
    reports = [results[i] for i in range(len(targets))]
    text = "\n".join(line(r) for r in reports)
    print(text)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(reports, ensure_ascii=False, indent=1), encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write("```\n" + text + "\n```\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
