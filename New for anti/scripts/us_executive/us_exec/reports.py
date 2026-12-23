"""Engine 5 -- 부처별 보고서. Five adapters, one item shape.

  feed      an agency's RSS/Atom
  list      an agency's own publication page (config: which links count)
  cmr       GovInfo's Congressionally Mandated Reports -- every department, one place
  pinned    flagship reports whose agency page cannot be read as a list (config: exact URLs)
  oversight Oversight.gov inspector-general reports -- every department, one place

The abstract is the publisher's own words: the feed summary, the landing page's
description or opening paragraphs, or the opening of the PDF. abstract_source
says which. Nothing is written when none of them yields text.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Optional
from urllib.parse import unquote, urljoin

from . import text, web

ABSTRACT = 900
ENRICH_SECONDS = 240  # what is not read in this time waits for the next run
MAX_PDF, MAX_FLAGSHIP_PDF = 12_000_000, 45_000_000  # pure-Python PDF parsing is slow past this
_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_LONG_DATE = re.compile(rf"\b({_MONTHS})\s+(\d{{1,2}}),\s+(20\d\d)\b")


def soup_of(body: bytes):
    import warnings
    from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
    return BeautifulSoup(body, "html.parser")


def parse_date(value: Any) -> Optional[str]:
    value = str(value or "").strip()
    match = re.match(r"(20\d\d-\d\d-\d\d)", value)
    if match:
        return match.group(1)
    match = _LONG_DATE.search(value)
    if match:
        return datetime.strptime(" ".join(match.groups()), "%B %d %Y").date().isoformat()
    match = re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d\d)\b", value)
    if match:
        month, day, year = map(int, match.groups())
        return f"{year}-{month:02d}-{day:02d}" if month < 13 else None
    try:
        return parsedate_to_datetime(value).date().isoformat()
    except (TypeError, ValueError, IndexError):
        return None


_TRACKING = re.compile(r"[?&](?:tmstv|s_cid|utm_\w+)=[^&#]*")
_TITLE_NOISE = [
    re.compile(r"^(?:Featured Reports & Statements Image|DOCUMENTS RELEASED at .*?20\d\d)\s+", re.I),
    re.compile(rf"^(?:{_MONTHS}) \d{{1,2}}, 20\d\d\s+(?=\S)"),
    re.compile(r"\s*(?:Date Published|Share: Facebook)\b.*$"),
    re.compile(r"\s*(?:Read (?:now|more)|Learn more|PDF document|:\s*PDF Format|[\[(]?\bPDF\b[\])]?)\s*$", re.I),
]


def tidy(title: str) -> str:
    title = text.clean(title).replace("\u200b", "")
    if " " not in title:  # a file name
        title = title.replace("_", " ")
    for pattern in _TITLE_NOISE:
        title = pattern.sub("", title)
    return title.strip(" .:")


def item(source: dict, title: str, url: str, **extra: Any) -> dict:
    url = _TRACKING.sub("", url)
    title = tidy(title)
    for rule in source.get("retitle", []):  # the page's link text does not name the document
        if re.search(rule["url"], url, re.I):
            title = re.sub(rule["url"], rule["title"], re.search(rule["url"], url, re.I).group(0), flags=re.I)
    title = source.get("title_prefix", "") + title
    series = next((s for s in source.get("series", []) if re.search(s["match"], title, re.I)), {})
    default = {"cmr": "statutory", "oversight": "oversight"}.get(source["adapter"], source.get("type", "other"))
    kind = series.get("type") or source.get("fixed_type") or text.report_type(title, default)
    return {"id": hashlib.sha1(url.encode()).hexdigest()[:14], "title": title, "url": url, "date": None,
            "type": kind, "origin": source["adapter"], "source_id": source["id"], "publisher": source.get("publisher"),
            "series": series.get("name_ko"), "flagship": bool(series), "abstract": None, "abstract_source": None, **extra}


# ---------------------------------------------------------------- abstracts

_BOILER = re.compile(r"official website|secure \.gov|https:// means|subscribe|javascript|cookie|sign up for|skip to|"
                     r"share this|media contact|for immediate release|an official form|^\[\d+\]|published on a fixed schedule|"
                     r"provides the military forces needed|^Content Files|updated after its initial release", re.I)
_BYLINE = re.compile(r"\b(?:MD|PhD|MPH|DrPH|DVM|MSPH?|ScD)\b")



def page_abstract(body: bytes, title: str) -> Dict[str, Optional[str]]:
    soup = soup_of(body)

    def meta(*names):
        for name in names:
            tag = soup.find("meta", attrs={"name": name}) or soup.find("meta", attrs={"property": name})
            if tag and tag.get("content"):
                return text.clean(tag["content"])
        return None

    published = parse_date(meta("article:published_time", "dcterms.date", "DC.date.issued", "citation_publication_date", "date"))
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "noscript"]):
        tag.decompose()
    main = soup.find("article") or soup.find("main") or soup.find(id=re.compile("content", re.I)) or soup.body or soup
    if not published:
        stamp = main.find("time")
        published = parse_date((stamp.get("datetime") or stamp.get_text(" ")) if stamp else None) \
            or parse_date(main.get_text(" ")[:3000])
    paragraphs, size = [], 0
    for tag in main.find_all("p"):
        value = text.clean(tag.get_text(" "))
        if len(value) < 70 or _BOILER.search(value) or value in paragraphs or len(_BYLINE.findall(value)) > 2:
            continue
        paragraphs.append(value)
        size += len(value)
        if size > ABSTRACT:
            break
    if paragraphs:
        rest = paragraphs[0].removeprefix(title).lstrip(" .:-")
        paragraphs[0] = rest if rest and not rest[0].islower() else paragraphs[0]
        return {"date": published, "abstract": text.clip(" ".join(paragraphs), ABSTRACT), "abstract_source": "page"}
    description = meta("description", "og:description") or ""
    if len(description.replace(title, "")) < 70:  # only repeats the title
        description = ""
    if description and len(description) > 70 and not _BOILER.search(description) and description.lower() not in title.lower():
        return {"date": published, "abstract": text.clip(description, ABSTRACT), "abstract_source": "description"}
    return {"date": published, "abstract": None, "abstract_source": None}


_SUMMARY_HEAD = re.compile(r"\b(?:EXECUTIVE SUMMARY|Executive Summary|ABSTRACT|Abstract|HIGHLIGHTS|Highlights|INTRODUCTION|Introduction|"
                           r"What We Found|Why We Did This|OVERVIEW|Overview|PURPOSE|Purpose|BACKGROUND|Background)\b")


def prose_from(raw: str) -> Optional[str]:
    """First run of real sentences after a summary heading (or from the top)."""
    raw = re.sub(r"-\n(?=[a-z])", "", raw)
    raw = re.sub(r"\s+", " ", raw)
    starts = [m.end() for m in _SUMMARY_HEAD.finditer(raw)] + [0]
    for start in starts:
        picked: List[str] = []
        for sentence in text.sentences(raw[start:start + 6000]):
            words = sentence.split()
            letters = sum(c.isalpha() or c == " " for c in sentence) / max(1, len(sentence))
            lower = sum(w[:1].islower() for w in words) / max(1, len(words))
            broken = sum(len(w) == 1 and w.isalpha() and w not in "aAI" for w in words) > 1 or re.search(r"[a-z][A-Z][a-z]*[A-Z]", sentence)
            good = not broken and 8 <= len(words) <= 90 and letters > .86 and lower > .5 and "...." not in sentence and ". . ." not in sentence and " | " not in sentence \
                and not re.match(r"\d+ [A-Z]", sentence) and (picked or not sentence[:1].islower())  # footnotes, half sentences
            if good:
                picked.append(sentence)
                if sum(map(len, picked)) > ABSTRACT:
                    break
            elif len(picked) >= 2:
                break
            else:
                picked = []
        if len(picked) >= 2:
            return text.clip(" ".join(picked), ABSTRACT)
    return None


def month_of(raw: str) -> Optional[str]:
    """A cover that only says "March 2026" gives a month, not an invented day."""
    match = re.search(rf"\b({_MONTHS})\s+(20\d\d)\b", raw, re.I)
    return datetime.strptime(f"{match.group(1)} {match.group(2)}", "%B %Y").strftime("%Y-%m") if match else None


def pdf_abstract(body: bytes, pages: int = 6) -> Dict[str, Optional[str]]:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(body))
    raw = "\n".join((page.extract_text() or "") for page in reader.pages[:pages])
    created = None
    try:
        created = reader.metadata and reader.metadata.creation_date
    except Exception:  # noqa: BLE001 -- malformed PDF dates are common
        pass
    found = prose_from(raw)
    return {"date": parse_date(raw[:1500]) or (created.date().isoformat() if created else None) or month_of(raw[:1500]),
            "abstract": found, "abstract_source": "pdf" if found else None}


def enrich(row: dict, deadline: float = float("inf")) -> dict:
    """Fill abstract and date from the document itself. Marks the row tried either way."""
    if time.monotonic() > deadline:
        return row
    row = dict(row, tried=True)
    target = row.get("landing_url") or row["url"]
    try:
        body = web.get(target, timeout=25, retries=0)
        if body[:5] == b"%PDF-" and len(body) > (MAX_FLAGSHIP_PDF if row["flagship"] else MAX_PDF):
            raise ValueError("PDF too large to read")
        found = pdf_abstract(body, 24 if row["flagship"] else 6) if body[:5] == b"%PDF-" else page_abstract(body, row["title"])
    except Exception as exc:  # noqa: BLE001
        row["date"] = row.get("date") or row.get("year")
        row["fetch_error"] = f"{type(exc).__name__}: {str(exc)[:80]}"
        row["gone"] = "404" in str(exc) or "410" in str(exc)
        return row
    row.pop("fetch_error", None)
    row["date"] = row.get("date") or found["date"] or row.get("year")
    if not row.get("abstract") and found["abstract"]:
        row["abstract"], row["abstract_source"] = found["abstract"], found["abstract_source"]
    return row


# ----------------------------------------------------------------- adapters

def _allowed(source: dict, title: str) -> bool:
    return bool(title) and (not source.get("include") or re.search(source["include"], title, re.I)) \
        and not (source.get("exclude") and re.search(source["exclude"], title, re.I))


def from_feed(source: dict) -> List[dict]:
    root = ET.fromstring(web.get(source["url"]).lstrip())
    out = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        values: Dict[str, str] = {}
        for child in node:
            name = child.tag.rsplit("}", 1)[-1]
            value = child.get("href") if name == "link" and child.get("href") else "".join(child.itertext())
            values.setdefault(name, (value or "").strip())
        title, url = text.clean(values.get("title", "")), values.get("link", "")
        if not url or not _allowed(source, title):
            continue
        summary = text.clean(values.get("description") or values.get("summary") or values.get("encoded") or "")
        row = item(source, title, urljoin(source["url"], url),
                   date=None if source.get("feed_date") is False else parse_date(values.get("pubDate") or values.get("published") or values.get("date") or values.get("updated")))
        if source.get("landing"):  # the feed links to a wrapper page; read the document itself
            row["landing_url"] = re.sub(source["landing"]["match"], source["landing"]["to"], row["url"])
        if len(summary) > 90 and summary != title and not _BOILER.search(summary):
            row.update(abstract=text.clip(summary, ABSTRACT), abstract_source="feed")
        out.append(row)
    return out


def from_pinned(source: dict) -> List[dict]:
    """Exact official URLs. A page that is gone is dropped after enrich; one that refuses robots keeps its link."""
    return [item({**source, "publisher": e.get("publisher"), "series": [{"match": ".", "name_ko": e["series"], "type": e["type"]}]},
                 e["title"], e["url"], dept=e["dept"], date=e.get("date"), **({"landing_url": e["landing"]} if e.get("landing") else {}))
            for e in source["items"]]


def from_list(source: dict) -> List[dict]:
    soup = soup_of(web.get(source["url"]))
    for tag in soup(["nav", "header", "footer", "script", "style"]):
        if not tag.decomposed and not tag.find_parent(["article", "li"]):  # a card may have its own <header>
            tag.decompose()
    out, seen = [], set()
    for anchor in soup.find_all("a", href=True):
        url = urljoin(source["url"], anchor["href"]).split("#")[0]
        if not re.search(source["href"], unquote(url), re.I) or url in seen or url.rstrip("/") == source["url"].rstrip("/"):
            continue
        title = text.clean(anchor.get("title") if source.get("title_attr") and anchor.get("title") else anchor.get_text(" "))
        box = anchor.find_parent(["tr", "li", "article"]) or anchor.parent
        near = text.clean(box.get_text(" ")) if box else ""
        if len(title) < 12 and box is not None:  # "PDF", "Read more": the row carries the name
            title = text.clip(near, 160) or title
        if not _allowed(source, title):
            continue
        seen.add(url)
        out.append(item(source, title, url, date=parse_date(near[:400]), **({"year": source["year"]} if source.get("year") else {})))
    if not out:  # the page moved or changed shape: show what it links to now
        links = [unquote(a["href"]) for a in soup.find_all("a", href=True)]
        print(f"  {source['id']}: no match among {len(links)} links {links[:6]} … {links[len(links) // 2:][:8]}", flush=True)
    return out


def _agencies(source: dict, raw: Any) -> Optional[str]:
    values = raw if isinstance(raw, list) else [raw]
    for value in values:
        dept = text.department_of(str(value))
        if dept:
            return dept
    return None


def from_cmr(source: dict, api_key: str, since: str) -> List[dict]:
    out, mark, seen, unmatched = [], "*", set(), Counter()
    for _ in range(60):  # 6,000 packages; the API has no documented end marker
        body = json.dumps({"query": f"collection:CMR and publishdate:range({since},{date.today().isoformat()})", "pageSize": 100,
                           "offsetMark": mark, "sorts": [{"field": "publishdate", "sortOrder": "DESC"}],
                           "historical": True, "resultLevel": "default"}).encode()
        data = json.loads(web.get("https://api.govinfo.gov/search", data=body,
                                  headers={"X-Api-Key": api_key, "Content-Type": "application/json"}))
        results = data.get("results") or []
        for row in results:
            package = row.get("packageId")
            dept = _agencies(source, row.get("governmentAuthor"))
            if not dept:
                unmatched[str(row.get("governmentAuthor"))[:90]] += 1
            if not package or not dept or not _allowed(source, row.get("title") or ""):
                continue
            pdf = f"https://www.govinfo.gov/content/pkg/{package}/pdf/{package}.pdf"
            out.append(item(source, row["title"], f"https://www.govinfo.gov/app/details/{package}", dept=dept,
                            date=parse_date(row.get("dateIssued")), landing_url=pdf, pdf_url=pdf,
                            publisher=(row.get("governmentAuthor") or [None])[-1]))
        fresh = {r.get("packageId") for r in results} - seen
        nxt = data.get("offsetMark")
        if not fresh or not nxt or nxt == mark:
            break
        seen |= fresh
        mark = nxt
    print(f"  cmr: {len(out)} matched, {sum(unmatched.values())} from other bodies {unmatched.most_common(12)}", flush=True)
    return out


def from_oversight(source: dict, pages: int) -> List[dict]:
    out = []
    for page in range(pages):
        soup = soup_of(web.get(f"{source['url']}?page={page}"))
        rows = soup.select("table tbody tr") or soup.select(".views-row")
        for box in rows:
            anchor = next((a for a in box.find_all("a", href=True) if "/reports/" in a["href"] and len(a.get_text(strip=True)) > 12), None)
            if not anchor:
                continue
            near = text.clean(box.get_text(" "))
            dept = text.department_of(near.replace(text.clean(anchor.get_text(" ")), " ")) or text.department_of(near)
            if dept and _allowed(source, anchor.get_text(" ")):
                out.append(item(source, anchor.get_text(" "), urljoin(source["url"], anchor["href"]), dept=dept, date=parse_date(near)))
    return out


def collect(sources: List[dict], previous: List[dict], *, api_key: str = "", limit: int = 220,
            keep_days: int = 540) -> Dict[str, Any]:
    known = {r["id"]: r for r in previous}
    rows: Dict[str, dict] = {}
    status = []

    def run(source: dict):
        try:
            if source["adapter"] == "feed":
                found = from_feed(source)
            elif source["adapter"] == "list":
                found = from_list(source)
            elif source["adapter"] == "pinned":
                found = from_pinned(source)
            elif source["adapter"] == "cmr":
                if not api_key:
                    raise RuntimeError("DATA_GOV_API_KEY 없음")
                found = from_cmr(source, api_key, (date.today() - timedelta(days=source.get("days", 365))).isoformat())
            else:
                found = from_oversight(source, source.get("pages", 6))
            for row in found:
                row.setdefault("dept", source.get("dept"))
            return source, found[:source.get("max", 400)], None
        except Exception as exc:  # noqa: BLE001 -- one site down must not stop the others
            return source, [], f"{type(exc).__name__}: {str(exc)[:140]}"

    with ThreadPoolExecutor(8) as pool:
        for source, found, error in pool.map(run, sources):
            print(f"  source {source['id']}: {len(found)} {error or ''}", flush=True)
            status.append({"id": source["id"], "dept": source.get("dept"), "ok": error is None and bool(found),
                           "count": len(found), "error": error or (None if found else "항목 0건")})
            for row in found:
                old = known.get(row["id"])
                if old:  # keep what an earlier run read from the document
                    row = {**row, **{k: old[k] for k in ("date", "abstract", "abstract_source", "tried", "ko") if old.get(k)}}
                rows.setdefault(row["id"], row)
    # A list page only shows the newest; what has scrolled off stays in the archive.
    live = {s["id"]: s for s in sources}
    for key, row in known.items():
        if key not in rows and row["source_id"] in live and _allowed(live[row["source_id"]], row["title"]):
            rows[key] = row

    pending = [r for r in rows.values() if not r.get("tried") and not (r.get("abstract") and r.get("date"))]
    pending.sort(key=lambda r: (r["flagship"], r["origin"] in ("feed", "list"), r["date"] or ""), reverse=True)
    with ThreadPoolExecutor(12) as pool:
        deadline = time.monotonic() + ENRICH_SECONDS
        for row in pool.map(lambda r: enrich(r, deadline), pending[:limit]):
            rows[row["id"]] = row

    cutoff = (date.today() - timedelta(days=keep_days)).isoformat()
    kept = [r for r in rows.values() if not r.get("gone") and (r["flagship"] or (r["date"] or "9") >= cutoff)]
    kept.sort(key=lambda r: (r["date"] or "", r["id"]), reverse=True)
    return {"rows": kept, "status": status, "pending": sum(not rows[r["id"]].get("tried") for r in pending if r["id"] in rows)}
