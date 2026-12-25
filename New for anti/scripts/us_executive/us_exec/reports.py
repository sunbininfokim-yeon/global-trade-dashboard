"""Engine 5 -- 부처별 보고서. One item shape, one adapter per kind of source.

  feed      an agency's RSS/Atom
  list      an agency's own publication page (config: which links count)
  cmr       GovInfo's Congressionally Mandated Reports -- every department, one place
  pinned    flagship reports whose agency page cannot be read as a list (config: exact URLs)
  oversight Oversight.gov inspector-general reports -- every department, one place
  record    letters transmitting reports, as entered in the Congressional Record
  gao       GAO's monthly lists, filed under the department the title names
  eric      Department of Education publications in the ERIC catalogue
  usgs      USGS Publications Warehouse
  fr        notices departments publish in the Federal Register that are themselves reports
  nmic      USGS mineral surveys and commodity chapters, one page per mineral
  embedded  a list page that carries its rows as JSON
  monthly   files whose address carries the month
  current   a report whose address always serves the newest edition; only that edition is kept

A source with `pubs` stands for one source per publication (ESMIS).

`pages` walks a source's archive back to BACKFILL_FROM once; after that only new pages are read.

The abstract is the publisher's own words: the feed summary, the landing page's
description or opening paragraphs, or the opening of the PDF. abstract_source
says which. Nothing is written when none of them yields text.
"""
from __future__ import annotations

import hashlib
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

from . import pdftext, text, web

ABSTRACT = 900
BACKFILL_FROM = "2026-01-01"
ENRICH_SECONDS = 420  # what is not read in this time waits for the next run
MAX_PDF, MAX_FLAGSHIP_PDF = 12_000_000, 45_000_000  # pure-Python PDF parsing is slow past this
_MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
_LONG_DATE = re.compile(rf"\b({_MONTHS})\s+(\d{{1,2}}),\s+(20\d\d)\b")
_SHORT_DATE = re.compile(r"\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?\s+(\d{1,2}),?\s+(20\d\d)\b")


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
    match = _SHORT_DATE.search(value)
    if match:
        try:
            return datetime.strptime(" ".join(match.groups()), "%b %d %Y").date().isoformat()
        except ValueError:
            return None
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
    re.compile(r"^More\s*:\s*"),
    re.compile(r"\s*\(\s*PDF\s*\)\s*$", re.I),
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
    default = {"cmr": "statutory", "record": "statutory", "oversight": "oversight", "gao": "oversight"}.get(source["adapter"], source.get("type", "other"))
    kind = series.get("type") or source.get("fixed_type") or text.report_type(title, default)
    return {"id": hashlib.sha1(url.encode()).hexdigest()[:14], "title": title, "url": url, "date": None,
            "type": kind, "origin": source["adapter"], "source_id": source["id"], "publisher": source.get("publisher"),
            "series": series.get("name_ko"), "flagship": bool(series) and source.get("flagship", True), "abstract": None, "abstract_source": None, **extra}


# ---------------------------------------------------------------- abstracts

_BOILER = re.compile(r"official website|secure \.gov|https:// means|subscribe|javascript|cookie|sign up for|skip to|"
                     r"share this|media contact|for immediate release|an official form|^\[\d+\]|published on a fixed schedule|"
                     r"provides the military forces needed|^Content Files|updated after its initial release|data have been superseded|^Our reports may identify", re.I)
_BYLINE = re.compile(r"\b(?:MD|PhD|MPH|DrPH|DVM|MSPH?|ScD)\b")



def page_abstract(body: bytes, title: str) -> Dict[str, Optional[str]]:
    soup = soup_of(body)

    def meta(*names):
        for name in names:
            tag = soup.find("meta", attrs={"name": name}) or soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"itemprop": name})
            if tag and tag.get("content"):
                return text.clean(tag["content"])
        return None

    published = parse_date(meta("article:published_time", "dcterms.date", "DC.date.issued", "citation_publication_date", "datePublished", "date"))
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "noscript"]):
        tag.decompose()
    main = soup.find("article") or soup.find("main") or soup.find(id=re.compile("content", re.I)) or soup.body or soup
    if not published:
        stamp = main.find("time")
        published = parse_date((stamp.get("datetime") or stamp.get_text(" ")) if stamp else None) \
            or parse_date(main.get_text(" ")[:3000])
    paragraphs: List[str] = []
    for scope in dict.fromkeys([main, soup.find("main") or main, soup.find(id="main-content") or main]):  # the first <article> can be a teaser
        size = 0
        for tag in scope.find_all("p"):
            value = text.clean(tag.get_text(" "))
            if len(value) < 70 or _BOILER.search(value) or value in paragraphs or len(_BYLINE.findall(value)) > 2:
                continue
            paragraphs.append(value)
            size += len(value)
            if size > ABSTRACT:
                break
        if paragraphs:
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


_HEAD_FIRST = re.compile(r"(?:\w+ 20\d\d )?(?:executive summary|abstract|(?:report |key )?highlights|(?!weekly).{4,60} highlights|results in brief|summary)", re.I)
_HEAD_FOUND = re.compile(r"what (?:we|gao|oig|the oig) found|summary of findings", re.I)
_HEAD_NEXT = re.compile(r"(?:\d\.?\d?\s+|[IV]+\.\s+)?(?:introduction(?: and approach)?|overview|purpose|background|why (?:we|gao|oig|the oig) did this(?: \w+)?)", re.I)
_PDF_BOILER = re.compile(
    r"independent of approval by any other|data collection is currently underway|previous issues of this report|^definitions for|in the glossary|"
    r"haver analytics|views in this report|should not be construed|statistics board|will survey|copies of this|this report was approved|"
    r"contact .{0,60}@|reports are available|available (?:on|at) the .{0,30}website|equal opportunity|sum of components|due to (?:independent )?rounding|"
    # USGS survey workbooks: how to read the tables, not what they show
    r"this publication is provided by|includes data available through|nmic data included|comprehensive data releases|granular footnotes|significant digits|"
    r"data may include revisions|year-to-date indicates|marked with a superscript|not available\.|trade data are sourced|harmonized tariff schedule of|"
    r"imports for consumption|export valuation|import valuation|industry surveys, please|only the leading trade partners|data release file|"
    r"removetextbutton|text button|excel|double click|enable content|click here|govdelivery|email subscription|"
    # how a statistic is made, and what an office is
    r"data are collected on|withheld to avoid|survey procedure|this news release presents statistics|for more information about the concepts|"
    r"^in this report, the u\.s\. energy|^data in this report are|is prepared by the bureau of the fiscal|publication is based on data provided|"
    r"annual report will (?:also )?use|operating indicates the|operating status of|no data reported|embargoed until|^see tables? |^note:|"
    r"functions independently from all other|lapse in (?:federal )?(?:funding|appropriations)|government auditing standards|"
    r"^this (?:report|document) (?:references|is available|and all other)|issn|all rights reserved|supersede|^for additional|\bFY\d\d FY\d\d|^\$ bn|subject: |^dear m|\bdear mr|^for the purposes of this investigation|largest survey efforts|there is increasing international recognition|financing estimates released by|assumed buyback amounts|\bsoma\b|omb.s borrowing|^parties as relevant|[”\x22]\)\.?$|submit your responses|even if you are not scheduled|a dataset of all|not released by the time|published to meet the needs|modified cash basis|deductions from gross|final survey is conducted|ginners are asked|soma do not directly|^additionally, buybacks|liquidity support buybacks|cash management buyback|major information sources|triad of treasury|collected by telephone|bales ginned are estimated|not updated in this week|estimated cost of (?:this |the )?report|meant to be illustrative|^\*|marketable borrowing estimates are|shaded area|"
    r"is issued pursuant to|under contract to the|we publish this report to|^section [ivx]+ |chemical symbol and abbreviation|^\W?schedule b\W|^table \d", re.I)
_END = re.compile(r"[.!?:;][\"”’)]*\d{0,2}$")


_JOINING = {"of", "the", "and", "for", "in", "to", "a", "an", "on", "by", "with", "from", "at", "or", "as", "is", "was", "are", "were", "that"}


def blocks_of(raw: str) -> List[str]:
    """Paragraphs of a PDF's text. A heading gets a block of its own, so that it does not spoil the sentence after it."""
    lines = [re.sub(r"\s+", " ", line).strip() for line in raw.replace("\u00ad", "").splitlines()]
    out: List[str] = []
    current = ""

    def close():
        nonlocal current
        if current:
            out.append(current)
        current = ""

    for n, line in enumerate(lines):
        if not line:
            following = next((x for x in lines[n + 1:n + 4] if x), "")
            if not (current and not _END.search(current) and following[:1].islower()):  # a blank inside a sentence
                close()
            continue
        letters = [c for c in line if c.isalpha()]
        words = line.split()
        after = next((x for x in lines[n + 1:n + 3] if x), "")
        capitals = len(letters) > 3 and sum(c.isupper() for c in letters) / len(letters) > .8
        titled = len(line) < 90 and not _END.search(line) and not line.endswith((",", "-", "–", "—")) and not re.match(r"[a-z(]", after) \
            and words[-1].lower() not in _JOINING and not re.search(rf"[a-z]\. [A-Z]|\b(?:{_MONTHS})$", line) and line.count("(") == line.count(")") \
            and not (len(words) > 5 and words[0] in ("The", "A", "An", "In", "For", "On", "From", "During", "According", "As", "Under", "Total", "U.S.")) \
            and sum(w[:1].islower() for w in words) / len(words) < .5 and (not current or _END.search(current))
        if any(h.fullmatch(line.rstrip(" :.")) for h in (_HEAD_FOUND, _HEAD_FIRST, _HEAD_NEXT)):
            close()
            out.append(line)
        elif capitals and not (current and not _END.search(current) and after[:1].islower()):
            close()
            out.append(line)
        elif titled:
            close()
            out.append(line)
        elif current.endswith("-") and line[:1].islower() and not re.search(r"\d-$", current):
            current = current[:-1] + line
        else:
            current = f"{current} {line}".strip()
    close()
    return out


def _is_prose(sentence: str, first: bool, numeric: bool = False) -> bool:
    words = sentence.split()
    size = max(1, len(sentence))
    if not 8 <= len(words) <= 90 or not re.search(r"[.!?][\"”’)]*\d{0,2}$", sentence) or _PDF_BOILER.search(sentence):
        return False
    broken = sum(len(w) == 1 and w.isalpha() and w not in "aAI" for w in words) > 1 or re.search(r"\b[a-z]+[A-Z][a-z]*[A-Z]|[a-z] (?:The|An|In|This|These) [a-z]", sentence)
    readable = sum(c.isalnum() or c in " ,.%-–—$()'’" for c in sentence) / size
    figures = sum(c.isdigit() for c in sentence) / size
    lower = sum(w[:1].islower() for w in words) / len(words)
    return not broken and readable > .93 and figures < .22 and lower > (.3 if numeric and "percent" in sentence else .45) and not re.search(r"\.{4}|\. \. \.| \| ", sentence) \
        and not re.match(r"\d+ ?[A-Z(]|[•▪]", sentence) and not (first and (sentence[:1].islower() or sentence[:1] in "([:;,–—-*" or re.match(r"(?:These|This|Such|It|They|However|In addition|Among its|For example|Conversely|Therefore|Thus|Meanwhile|In contrast|In addition|Both programs)\b(?! (?:report|month|review|audit|inspection|evaluation|week|year|quarter|paper|document|analysis|notice))", sentence)))


def prose_from(raw: str, numeric: bool = False) -> Optional[str]:
    """The first run of real sentences: under a summary heading, else from the top, else under an introduction."""
    raw = re.sub(r"Prepared by [^\[]{3,80}\[[^\]]*\]|[(\[]Data in [^)\]]{5,160}(?:\([^)]*\)[^)\]]{0,80})?[)\]]", "\n", raw)  # the desk's phone and mail
    blocks = blocks_of(raw)

    def under(pattern: re.Pattern) -> List[int]:
        return [n + 1 for n, block in enumerate(blocks) if pattern.fullmatch(block.rstrip(" :.")) ]

    best = None
    for start in under(_HEAD_FOUND) + under(_HEAD_FIRST) + ([0] if numeric else []) + under(_HEAD_NEXT) + [0]:
        picked: List[str] = []
        seen = 0
        for block in blocks[start:start + 400]:
            seen += len(block)
            if seen > 14000:
                break
            if not _END.search(block) and len(block) < 120 and not re.search(r"\d{3}", block):
                continue  # a heading between two paragraphs
            for sentence in text.sentences(block):
                sentence = re.sub(r"^(?:[•▪●]\s*|(?i:executive summary|abstract)\s*[:—-]\s*)|(?<=\w)\s*[•▪●](?=\s)", "", sentence)
                if _is_prose(sentence, not picked, numeric):
                    picked.append(sentence)
                elif len(picked) >= 2 and sum(map(len, picked)) > 160:
                    break
                elif not _PDF_BOILER.search(sentence) and len(sentence) > 60:
                    best = best or (picked if picked else None)
                    picked = []
            else:
                if sum(map(len, picked)) <= ABSTRACT:
                    continue
            break
        if len(picked) >= 2 and sum(map(len, picked)) > 160:
            return text.clip(" ".join(picked), ABSTRACT)
        best = best or picked or None
    return text.clip(" ".join(best), ABSTRACT) if best and len(" ".join(best)) > 90 else None


def subject_of(title: str) -> Optional[str]:
    """The country in "Report: Malaysia's Acts, Policies, and Practices ..."."""
    found = re.match(r"Report: (?:The )?(.{3,40}?)['’]s? Acts, Policies", title)
    return found and found.group(1)


def untitled(row: Dict[str, Any]) -> Dict[str, Any]:
    """Some agencies' page descriptions open by repeating the title."""
    body, title = row.get("abstract") or "", row["title"]
    if row.get("abstract_source") in ("page", "description") and re.match(re.escape(title) + r"\s+[A-Z]", body) and len(body) > len(title) + 60:
        return {**row, "abstract": body[len(title):].strip()}
    return row


def tables_of(raw: str) -> Optional[str]:
    """A publication that is all tables says what it holds in its captions."""
    found = {}
    for number, caption in re.findall(r"(?m)^\s*T(?:able|ABLE) (\d+)[.—:-]+\s*([A-Z][^\n]{10,170}(?:\n[a-z][^\n]{3,120})?)", raw):
        caption = re.sub(r"\s+", " ", caption).strip()
        if "...." not in caption and "Continued" not in caption:
            found.setdefault(int(number), re.sub(r"(?<!U\.S)\.?\d?$", "", caption).removesuffix(" an"))
    return text.clip("Tables: " + "; ".join(v for _, v in sorted(found.items())) + ".", ABSTRACT) if found else None


def month_of(raw: str) -> Optional[str]:
    """A cover that only says "March 2026" gives a month, not an invented day."""
    match = re.search(rf"\b({_MONTHS})\s+(20\d\d)\b", raw, re.I)
    return datetime.strptime(f"{match.group(1)} {match.group(2)}", "%B %Y").strftime("%Y-%m") if match else None


def pdf_abstract(body: bytes, pages: int = 6, numeric: Any = False, subject: Optional[str] = None) -> Dict[str, Optional[str]]:
    read = pdftext.read(body, pages)
    raw, made = read["text"], read["made"]  # made: when the file was created
    workbook = re.search(r"this workbook includes \d+ tables?|RemoveTextButton", raw, re.I)
    # numeric "tables": the publication's only sentences explain how it is made
    if subject:  # sister reports share their opening pages; what each says about its own subject does not
        names = re.compile(rf"\b(?:{re.escape(subject)}{'|EU' if subject == 'European Union' else ''})\b")
        own = [b for b in blocks_of(raw) if len(b) > 160 and names.search((text.sentences(b) or [""])[0]) and "initiated" not in b[:260]]
        raw = "\n\n".join(own) if prose_from("\n\n".join(own)) else raw
    found, tables = None if numeric == "tables" else prose_from(raw, numeric), tables_of(raw) if numeric else None
    if workbook and tables and not re.search(r"\d(?:%|-? ?percent) (?:increase|decrease|more|less|higher|lower)|(?:creased|up|down) (?:by )?[\d.]+(?:%|-? ?percent)", found or ""):  # its only sentences are notes to the tables
        found = None
    tables = None if found else tables
    return {"date": parse_date(raw[:1500]) or made or month_of(raw[:1500]),
            "made": made, "abstract": found or tables, "abstract_source": "pdf" if found else "tables" if tables else None}


def attached_pdf(body: bytes, base: str) -> Optional[str]:
    """The page's own document: the one PDF it links, or the first when all are parts of the same report."""
    soup = soup_of(body)
    for tag in soup(["nav", "header", "footer", "aside"]):
        tag.decompose()
    links = list(dict.fromkeys(urljoin(base, a["href"]) for a in soup.find_all("a", href=True) if re.search(r"\.pdf(?:$|[?#])", a["href"], re.I)))
    return links[0].replace(" ", "%20") if 1 <= len(links) <= 3 else None


PARSER = 2  # raise it when prose_from or tables_of change: PDFs already read are then read again, a run's worth at a time
_FROM_PDF = ("pdf", "tables")
_BUSY = re.compile(r"timed? ?out|HTTP Error (?:429|50[0234])|reset|Remote end|too slow|IncompleteRead", re.I)
RETRIES = 5  # runs that ask again for a document its server was too busy to give


def enrich(row: dict, deadline: float = float("inf")) -> dict:
    """Fill abstract and date from the document itself. Marks the row tried either way."""
    if time.monotonic() > deadline:
        return row
    read_before = bool(row.get("tried") and not row.get("again") and not row.get("fetch_error"))
    row = dict(row, tried=True)
    target = row.get("landing_url") or row["url"]
    try:
        body = web.get(target, timeout=25, retries=0)
        if body[:5] == b"%PDF-" and len(body) > (MAX_FLAGSHIP_PDF if row["flagship"] else MAX_PDF):
            raise ValueError("PDF too large to read")
        found = pdf_abstract(body, 24 if row["flagship"] else 6, row.get("numeric"), subject_of(row["title"])) if body[:5] == b"%PDF-" else page_abstract(body, row["title"])
        if not found["abstract"] and row["type"] == "oversight" and body[:5] != b"%PDF-":  # an audit's page may only link its PDF
            link = attached_pdf(body, target)
            if link:
                inside = web.get(link, timeout=25, retries=0)
                if inside[:5] == b"%PDF-" and len(inside) <= MAX_PDF:
                    found = {**pdf_abstract(inside), "date": found["date"]}
    except Exception as exc:  # noqa: BLE001
        if read_before:  # only a newer parser asked for it: what the last reading found stands, and the next run asks again
            row["reread"] = row.get("reread", 0) + 1
            return {**row, "parser": PARSER} if row["reread"] > RETRIES or not (isinstance(exc, web.HostBusy) or _BUSY.search(f"{type(exc).__name__}: {exc}")) else row
        row["parser"] = PARSER
        row["date"] = row.get("date") or row.get("year")
        row["fetch_error"] = f"{type(exc).__name__}: {str(exc)[:80]}"
        row["gone"] = "404" in str(exc) or "410" in str(exc) or bool(row.get("guessed"))
        row["tried"] = "HTTP 202" not in str(exc)  # "accepted", no page: ask again next run
        row["again"] = max(1, row.get("again", 0)) if isinstance(exc, web.HostBusy) else \
            row.get("again", 0) + 1 if _BUSY.search(row["fetch_error"]) else 0
        return row
    row.pop("fetch_error", None)
    row.pop("again", None)
    row.pop("reread", None)
    month = row.get("year") or ""
    if (found["date"] or "") > date.today().isoformat() or (len(month) == 7 and not (found["date"] or "").startswith(month)):
        found["date"] = None  # a deadline named in the text, not the day it came out
    row["date"] = row.get("date") or (row.get("period_dated") and found.get("made")) or found["date"] or row.get("year")
    if found["abstract_source"] in _FROM_PDF or row.get("abstract_source") in _FROM_PDF or not row.get("abstract"):
        row["abstract"], row["abstract_source"] = found["abstract"], found["abstract_source"]
    row["parser"] = PARSER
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


def url_date(url: str) -> Optional[str]:
    """BLS and Treasury stamp MMDDYYYY into archive file names."""
    match = re.search(r"[_-]?(?<!\d)(\d\d)(\d\d)(20\d\d)(?:\.\w+)?$", url)
    return f"{match.group(3)}-{match.group(1)}-{match.group(2)}" if match and int(match.group(1)) < 13 else None


def list_page(source: dict, url: str) -> List[dict]:
    soup = soup_of(web.get(url))
    for tag in soup(["nav", "header", "footer", "script", "style"]):
        if not tag.decomposed and not tag.find_parent(["article", "li"]):  # a card may have its own <header>
            tag.decompose()
    out, seen = [], set()
    for anchor in soup.find_all("a", href=True):
        target = urljoin(url, anchor["href"].strip()).split("#")[0].replace(" ", "%20")
        if not re.search(source["href"], unquote(target), re.I) or target in seen or target.rstrip("/") == url.rstrip("/"):
            continue
        title = text.clean(anchor.get("title") if source.get("title_attr") and anchor.get("title") else anchor.get_text(" "))
        box = anchor.find_parent(["tr", "li", "article"]) or anchor.parent
        if source.get("title_from"):  # the name sits in an element before the link
            box = anchor.find_previous(source["title_from"])
            title = text.clean(box.get_text(" ")) if box else ""
        near = text.clean(box.get_text(" ")) if box else ""
        when = url_date(target) or parse_date(near[:400])
        if source.get("date_text"):  # the link's own text is the release date
            when = parse_date(title)
        elif source.get("date_match"):  # the row holds several dates; this one is the release
            stamp = re.search(source["date_match"], near)
            when = parse_date(stamp.group(1)) if stamp else None
        elif source.get("date_before"):  # "Monday, November 30, 2026" on the line above the link
            when = parse_date(anchor.find_previous(string=_SHORT_DATE))
        elif source.get("feed_date") is False:
            when = None
        if source.get("title_near"):  # GAO: topic and headline are separate links in one row
            rest = near.removeprefix(title).strip()
            title = f"{title}: {rest}" if near.startswith(title) and rest and not rest.startswith("GAO-") else near
        if source.get("title_until"):
            title = re.split(source["title_until"], title)[0]
        if source.get("quarter"):  # "4th Quarter" under a year heading
            year = anchor.find_previous(string=re.compile(r"^\W*20\d\d\W*$"))
            number = re.search(r"\b([1-4])", title)
            if not year or not number:
                continue
            title, when = f"{source['quarter']}, {re.sub(r'[^0-9]', '', year)} Q{number.group(1)}", url_date(target)
            if title[-7:-3] < BACKFILL_FROM[:4]:
                continue
        elif source.get("name") and when:  # links that only say "pdf"
            title = f"{source['name']}, {datetime.strptime(when, '%Y-%m-%d').strftime(source.get('name_date', '%B %Y'))}"
        elif len(title) < 12 and not source.get("short_title") and box is not None:  # "PDF", "Read more": the row carries the name
            title = text.clip(near, 160) or title
        if not _allowed(source, title) or (source.get("recent") and (when < BACKFILL_FROM if when else source.get("date_text"))):
            continue
        seen.add(target)
        row = item(source, title, target, date=when, **({"year": source["year"]} if source.get("year") else {}),
                   **{k: source[k] for k in ("period_dated", "numeric") if source.get(k)})  # the cover shows the period covered, not the release
        if source.get("landing"):
            row["landing_url"] = re.sub(source["landing"]["match"], source["landing"]["to"], target)
        out.append(row)
    if not out:  # the page moved or changed shape: show what it links to now
        links = [unquote(a["href"]) for a in soup.find_all("a", href=True)]
        print(f"  {source['id']}: no match among {len(links)} links {links[:6]} … {links[len(links) // 2:][:8]}", flush=True)
    return out


def months_since(first: str) -> List[tuple]:
    today, start = date.today(), date.fromisoformat(first)
    return [(y, m) for y in range(start.year, today.year + 1) for m in range(1, 13) if (start.year, start.month) <= (y, m) <= (today.year, today.month)]


def from_list(source: dict, known: Dict[str, dict]) -> List[dict]:
    """The page, then its archive pages until they predate BACKFILL_FROM or, once walked, hold nothing new."""
    pages = source.get("pages")
    walked = any(r.get("deep") and r["source_id"] == source["id"] for r in known.values())
    if source.get("monthly"):  # one page per month: .../{year}/{month}
        found: Dict[str, dict] = {}
        for year, month in months_since(BACKFILL_FROM)[-2 if walked else 0:]:
            try:
                rows = list_page(source, source["monthly"].format(year=year, month=f"{date(year, month, 1):%B}".lower()))
            except web.urllib.error.HTTPError as exc:
                if exc.code != 404:  # nothing published that month yet
                    raise
                continue
            found.update({r["id"]: dict(r, deep=True, year=r.get("year") or f"{year}-{month:02d}") for r in rows})
        return list(found.values())
    if not pages:
        return list_page(source, source["url"])
    out: List[dict] = []
    for number in range(pages["from"], pages["from"] + pages["count"]):
        rows = list_page(source, pages["url"].replace("{n}", str(number)))
        have = {r["id"] for r in out}
        fresh = [r for r in rows if r["id"] not in have]
        out += [dict(r, deep=True) for r in fresh if (r["date"] or "9") >= BACKFILL_FROM]
        dates = [r["date"] for r in fresh]
        if not fresh or (all(dates) and max(dates) < BACKFILL_FROM) or (walked and all(r["id"] in known for r in fresh)):
            break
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


_LETTER = re.compile(r"(?=\bEC-\d+\. )")
_NOT_A_REPORT = re.compile(r"DDTC|RSAT|final rule|temporary rule|interim|Final Regulation|airworthiness|invitation|proposed legislation|"
                           r"legislative proposal|IRB only|No FEAR|Transmittal No|Notification Number", re.I)


def record_reports(page: str, depts: List[str]) -> List[dict]:
    """Letters in "Executive Communications" that hand Congress a report: who sent it, its name, the statute behind it."""
    page = re.sub(r"\s+", " ", re.sub(r"\[\[Page \w+\]\]", " ", page))
    out = []
    for letter in _LETTER.split(page)[1:]:
        letter = re.split(r" _{5,}", letter)[0].strip()
        match = re.match(r"(EC-\d+)\. A letter from (.+?),? transmitting (.+?)(?:,? pursuant to\b|; to the Committee|$)", letter)
        if not match or _NOT_A_REPORT.search(letter) or not re.search(r"\breports?\b|\bstrategy\b|\bassessment\b", match.group(3), re.I):
            continue
        dept = text.department_of(match.group(2))
        if dept not in depts:
            continue
        name = re.search(r"``(.+?)''", match.group(3))
        title = name.group(1) if name else re.sub(r"^(?:the |an? )?(?:Department(?:'s| of \w+(?:'s)?) )?", "", match.group(3))
        title = re.sub(r"^(?:Department )?Report (?:Number:? ?\d+[,;]?|titled:?|Title:)\s*", "", title).strip(" ,;")
        title = re.sub(r"^(?:[\d, ]+)?Report [Tt]itle[d:]*[\s`]*", "", title)
        title = re.split(r",? (?:Department Report Number|Legislation):", title)[0].strip(" ,;`")
        if len(title) < 12:
            continue
        out.append({"number": match.group(1), "dept": dept, "title": title[:1].upper() + title[1:],
                    "letter": letter.replace("``", '"').replace("''", '"')})
    return out


def from_record(source: dict, api_key: str, known: Dict[str, dict]) -> List[dict]:
    dates = [r["date"] for r in known.values() if r["source_id"] == source["id"] and r.get("date")]
    since = (date.fromisoformat(max(dates)) - timedelta(days=21)).isoformat() if dates else BACKFILL_FROM
    issues, mark = {}, "*"
    for _ in range(20):
        body = json.dumps({"query": f'collection:CREC and title:"EXECUTIVE COMMUNICATIONS" and publishdate:range({since},{date.today().isoformat()})',
                           "pageSize": 100, "offsetMark": mark, "sorts": [{"field": "publishdate", "sortOrder": "DESC"}],
                           "historical": True, "resultLevel": "default"}).encode()
        data = json.loads(web.get("https://api.govinfo.gov/search", data=body, headers={"X-Api-Key": api_key, "Content-Type": "application/json"}))
        fresh = {r["granuleId"]: r for r in data.get("results") or [] if "-PgH" in (r.get("granuleId") or "")}
        if not data.get("results") or data.get("offsetMark") in (None, mark):
            issues.update(fresh)
            break
        issues.update(fresh)
        mark = data["offsetMark"]
    out = []
    for granule, row in issues.items():
        url = f"https://www.govinfo.gov/content/pkg/{row['packageId']}/html/{granule}.htm"
        page = re.sub(r"<[^>]+>", "", web.get(url).decode("utf-8", "replace"))
        for found in record_reports(page, source["depts"]):
            out.append(item(source, found["title"], f"{url}#{found['number']}", dept=found["dept"], date=parse_date(row["dateIssued"]),
                            tried=True) | {"abstract": text.clip(found["letter"], ABSTRACT), "abstract_source": "record"})
    print(f"  record: {len(issues)} issues since {since}, {len(out)} reports", flush=True)
    return out


def from_gao(source: dict, known: Dict[str, dict]) -> List[dict]:
    """GAO's monthly lists. Kept only when the title itself names the department or its programme."""
    walked = any(r.get("deep") and r["source_id"] == source["id"] for r in known.values())
    out, months = [], months_since(BACKFILL_FROM)
    for year, month in months[-3:] if walked else months:
        base = f"{source['url']}/{year}/{date(year, month, 1):%B}"
        seen = set()
        for page in range(12):
            try:
                rows = list_page({**source, "href": r"/products/gao-", "title_near": True, "title_until": r"\s+(?:GAO-\d\d-|Published:)"}, f"{base}?page={page}")
            except web.urllib.error.HTTPError as exc:
                if exc.code == 404:  # the current month has no page yet
                    break
                raise
            fresh = [r for r in rows if r["id"] not in seen]
            if not fresh:
                break
            seen |= {r["id"] for r in fresh}
            for row in fresh:
                dept = next((d for d, pattern in source["match"].items() if re.search(pattern, row["title"])), None)
                if dept:
                    out.append(dict(row, dept=dept, deep=True))
    return out


def from_eric(source: dict) -> List[dict]:
    out = []
    for year in range(int(BACKFILL_FROM[:4]), date.today().year + 1):
        for publisher in source["publishers"]:
            data = web.get_json(web.query("https://api.ies.ed.gov/eric/", {
                "search": f'publisher:"{publisher}" AND publicationdateyear:{year}', "format": "json", "rows": 200,
                "fields": "id,title,description,publicationdate,publicationtype,source"}))
            for doc in data["response"]["docs"]:
                if not _allowed(source, doc["title"]) or not any(re.match("Reports|Numerical", t) for t in doc.get("publicationtype") or []):
                    continue
                when = str(doc.get("publicationdate") or year)[:10].removesuffix("-00").removesuffix("-00")
                summary = text.clean(doc.get("description") or "")
                out.append(item(source, doc["title"], f"https://eric.ed.gov/?id={doc['id']}", date=when, publisher=doc.get("source") or publisher,
                                tried=True) | ({"abstract": text.clip(summary, ABSTRACT), "abstract_source": "catalogue"} if summary else {}))
    return out


def from_usgs(source: dict) -> List[dict]:
    out = []
    for year in range(int(BACKFILL_FROM[:4]), date.today().year + 1):
        for page in range(1, 12):
            data = web.get_json(web.query(source["url"], {"year": year, "typeName": "Report", "page_size": 100, "page_number": page}))
            for doc in data.get("records") or []:
                series = ((doc.get("seriesTitle") or {}).get("text") or "")
                if not re.search(source["series_in"], series, re.I) or not _allowed(source, doc.get("title") or ""):
                    continue
                summary = text.clean(re.sub(r"<[^>]+>", " ", doc.get("docAbstract") or ""))
                out.append(item(source, re.sub(r"<[^>]+>", "", doc["title"]), f"https://pubs.usgs.gov/publication/{doc['indexId']}",
                                date=parse_date(doc.get("displayToPublicDate")) or str(year), publisher=f"지질조사국 USGS · {series}", tried=True)
                           | ({"abstract": text.clip(summary, ABSTRACT), "abstract_source": "catalogue"} if summary else {}))
            if len(data.get("records") or []) < 100:
                break
    return out


def from_fr(source: dict) -> List[dict]:
    """`agency`, or `agencies` {slug: department} when one subject is spread over several."""
    out: Dict[str, dict] = {}
    for agency, dept in (source.get("agencies") or {source["agency"]: source["dept"]}).items():
        for page in range(1, 6):
            data = web.get_json(web.query("https://www.federalregister.gov/api/v1/documents.json", [
                ("per_page", 200), ("page", page), ("order", "newest"), ("conditions[agencies][]", agency), ("conditions[type][]", "NOTICE"),
                *([("conditions[term]", source["term"])] if source.get("term") else []), ("conditions[publication_date][gte]", BACKFILL_FROM),
                *[("fields[]", f) for f in ("title", "html_url", "publication_date", "abstract")]]))
            for r in data.get("results") or []:
                if _allowed(source, r["title"]):
                    row = item(source, r["title"], r["html_url"], date=r["publication_date"], dept=dept)
                    if r.get("abstract"):
                        row.update(abstract=text.clip(r["abstract"], ABSTRACT), abstract_source="federal register")
                    out.setdefault(row["id"], row)
            if page >= (data.get("total_pages") or 1):
                break
    return list(out.values())


_SURVEY = re.compile(r"/mis-?(20\d\d)-?(?:q([1-4])|(\d\d)(?:-?(\d\d))?)(?!\d)[^/]*\.pdf$", re.I)
_CHAPTER = re.compile(r"/mcs(20\d\d)-([a-z-]+)\.pdf$", re.I)


def survey_title(url: str, mineral: str) -> Optional[str]:
    """The links only say "Jan" or "2026"; the file name carries period and mineral."""
    match = _SURVEY.search(url)
    if match:
        year, quarter, first, last = match.groups()
        if quarter:
            return f"{mineral}: Mineral Industry Survey, {year} Q{quarter}"
        months = [f"{date(2000, int(m), 1):%B}" for m in (first, last) if m and 0 < int(m) < 13]
        return f"{mineral}: Mineral Industry Survey, {'–'.join(months)} {year}" if months else None
    match = _CHAPTER.search(url)
    return f"{match.group(2).replace('-', ' ').capitalize()}: Mineral Commodity Summary {match.group(1)}" if match else None


def from_nmic(source: dict) -> List[dict]:
    """Every mineral page the USGS index links; surveys and chapters from BACKFILL_FROM on."""
    index = soup_of(web.get(source["url"]))
    suffix = "-statistics-and-information"
    pages = sorted({urljoin(source["url"], a["href"]).split("#")[0] for a in index.find_all("a", href=True)
                    if a["href"].endswith(suffix) and not re.search(r"/(?:commodity|international-minerals|state-minerals)" + suffix, a["href"])})

    def read(url: str) -> List[dict]:
        mineral = url.rsplit("/", 1)[-1].removesuffix(suffix).replace("-", " ").capitalize()
        rows, last = [], None
        try:
            soup = soup_of(web.get(url))
        except Exception as exc:  # noqa: BLE001 -- one mineral must not lose the rest
            print(f"  nmic {mineral}: {type(exc).__name__} {str(exc)[:60]}", flush=True)
            return rows
        for anchor in soup.find_all("a", href=True):
            target = urljoin(url, anchor["href"].strip())
            title = survey_title(target, mineral)
            match = _SURVEY.search(target) or _CHAPTER.search(target)
            if not title:
                continue
            row = item(source, title, target, period_dated=True, numeric=True, year=match.group(1))
            if match.group(1) >= BACKFILL_FROM[:4]:
                rows.append(row)
            elif match.re is _SURVEY:
                last = max(last or ("",), (re.sub(r"\D", "", match.group(0)).ljust(8, "0"), target, row))
        # Some surveys run a year late (copper): then the newest one there is.
        if last and last[0][:4] == str(int(BACKFILL_FROM[:4]) - 1) and not any("Industry Survey" in r["title"] for r in rows):
            rows.append(last[2])
        return rows

    out: Dict[str, dict] = {}
    with ThreadPoolExecutor(4) as pool:
        for rows in pool.map(read, pages):
            for row in rows:
                out.setdefault(row["id"], row)
    return list(out.values())


def from_embedded(source: dict) -> List[dict]:
    """TIGTA's list page shows ten reports and carries the whole list as JSON for its pager."""
    out: Dict[str, dict] = {}
    for raw in re.findall(r'\{"detailURL":[^{}]*\}', web.get(source["url"]).decode("utf-8", "replace")):
        try:
            row = json.loads(raw)
        except ValueError:
            continue
        when = row.get("sortKey") or ""
        if re.search(source["href"], row.get("detailURL") or "") and when >= BACKFILL_FROM and _allowed(source, row.get("title") or ""):
            found = item(source, row["title"], urljoin(source["url"], row["detailURL"]), date=when)
            out[found["id"]] = found
    return list(out.values())


def edition_of(body: bytes, title: str) -> Dict[str, Optional[str]]:
    found = pdf_abstract(body, 8, True) if body[:5] == b"%PDF-" else page_abstract(body, title)
    if body[:5] != b"%PDF-" and not found["date"]:
        found["date"] = month_of(soup_of(body).get_text(" "))
    return {**found, "date": found.get("made") or found["date"]}


def from_current(source: dict) -> List[dict]:
    """The address stays, the document changes: the edition's date is part of the id, so a new one is read and translated anew."""
    out, failed = [], []
    for entry in source["items"]:
        try:
            body = web.get(entry["url"], timeout=60, retries=1)
            if body[:5] == b"%PDF-" and len(body) > MAX_PDF:
                raise ValueError("PDF too large to read")
            found = edition_of(body, entry["title"])
        except Exception as exc:  # noqa: BLE001
            failed.append(f"{entry['title']}: {type(exc).__name__} {str(exc)[:50]}")
            continue
        when = found["date"]
        label = f", {datetime.strptime(when[:7], '%Y-%m'):%B %Y}" if when and len(when) >= 7 else ""
        row = item({**source, "series": [{"match": ".", "name_ko": entry["series"], "type": entry.get("type") or source["fixed_type"]}]},
                   entry["title"] + label, entry["url"], date=when, tried=True, current=True,
                   abstract=found["abstract"], abstract_source=found["abstract_source"])
        row["id"] = hashlib.sha1(f"{entry['url']}#{when if when and len(when) > 7 else found['abstract']}".encode()).hexdigest()[:14]
        out.append(row)
    if failed:
        print(f"  {source['id']}: {failed}", flush=True)
    if not out:
        raise RuntimeError(failed[0])
    return out


def from_monthly(source: dict) -> List[dict]:
    """Files named by month. A month whose file is not there (yet) is dropped when the document is read."""
    return [item(source, f"{source['name']}, {date(year, month, 1):%B %Y}", source["url"].format(yyyymm=f"{year}{month:02d}"),
                 period_dated=True, guessed=True, numeric=source.get("numeric", True)) for year, month in months_since(source["first"])[:-1]]


def expand(sources: List[dict]) -> List[dict]:
    out = []
    for source in sources:
        if "{year}" in source.get("url", ""):  # this year's page; earlier years stay in the archive
            source = {**source, "url": source["url"].replace("{year}", str(date.today().year))}
        for pub in source.get("pubs") or [None]:
            if not pub:
                out.append(source)
                continue
            base = {k: v for k, v in source.items() if k != "pubs"}
            url = source["url"].replace("{slug}", pub["slug"])
            out.append({**base, "id": f"{source['id']}-{pub['slug']}", "url": url, "name": pub["name"],
                        "series": [{"match": ".", "name_ko": pub["name_ko"], "type": source["fixed_type"]}],
                        **({"numeric": pub["numeric"]} if pub.get("numeric") else {}),
                        **({"name_date": "%B %-d, %Y"} if pub.get("weekly") else {}),
                        "pages": {"url": url + "?page={n}", "from": 0, "count": pub.get("pages", 2)}})
    return out


def collect(sources: List[dict], previous: List[dict], *, api_key: str = "", limit: int = 700,
            keep_days: int = 540) -> Dict[str, Any]:
    sources = expand(sources)
    known = {r["id"]: r for r in previous}
    rows: Dict[str, dict] = {}
    status = []

    def run(source: dict):
        try:
            if source["adapter"] == "feed":
                found = from_feed(source)
            elif source["adapter"] == "list":
                found = from_list(source, known)
            elif source["adapter"] == "pinned":
                found = from_pinned(source)
            elif source["adapter"] == "cmr":
                if not api_key:
                    raise RuntimeError("DATA_GOV_API_KEY 없음")
                found = from_cmr(source, api_key, (date.today() - timedelta(days=source.get("days", 365))).isoformat())
            elif source["adapter"] == "record":
                found = from_record(source, api_key, known)
            elif source["adapter"] == "gao":
                found = from_gao(source, known)
            elif source["adapter"] == "eric":
                found = from_eric(source)
            elif source["adapter"] == "usgs":
                found = from_usgs(source)
            elif source["adapter"] == "fr":
                found = from_fr(source)
            elif source["adapter"] == "nmic":
                found = from_nmic(source)
            elif source["adapter"] == "embedded":
                found = from_embedded(source)
            elif source["adapter"] == "monthly":
                found = from_monthly(source)
            elif source["adapter"] == "current":
                found = from_current(source)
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
            status.append({"id": source["id"], "dept": source.get("dept"), "url": source["url"].split("?")[0] if source.get("url") else None,
                           "name": source.get("label") or " · ".join(filter(None, [source.get("publisher"), source.get("name")])) or source["id"], "ok": error is None and bool(found),
                           "count": len(found), "error": error or (None if found else "항목 0건")})
            for row in found:
                old = known.get(row["id"])
                if old:  # keep what an earlier run read from the document
                    row = {**row, **{k: old[k] for k in ("date", "abstract", "abstract_source", "tried", "again", "fetch_error", "parser", "reread", "ko", "deep") if old.get(k)}}
                rows.setdefault(row["id"], row)
    # A list page only shows the newest; what has scrolled off stays in the archive.
    live = {s["id"]: s for s in sources}
    newest = {r["url"] for r in rows.values() if r.get("current")}
    for key, row in known.items():
        if row.get("current") and row["url"] in newest:  # its link now opens a later edition
            continue
        if key not in rows and row["source_id"] in live and _allowed(live[row["source_id"]], row["title"]):
            rows[key] = row

    pending = [r for r in rows.values() if (not r.get("tried") and not (r.get("abstract") and r.get("date"))) or 0 < r.get("again", 0) <= RETRIES]
    behind = [r for r in rows.values() if r.get("tried") and not r.get("again") and r.get("parser", 1) < PARSER
              and "PDF too large" not in r.get("fetch_error", "")
              and (r.get("abstract_source") in _FROM_PDF or (not r.get("abstract") and r["url"].lower().split("?")[0].endswith(".pdf")))]
    pending.sort(key=lambda r: (r["flagship"], r["origin"] in ("feed", "list"), r["date"] or ""), reverse=True)
    with ThreadPoolExecutor(12) as pool:
        deadline = time.monotonic() + ENRICH_SECONDS
        for row in pool.map(lambda r: enrich(r, deadline), (pending + behind)[:limit]):
            rows[row["id"]] = row

    cutoff = (date.today() - timedelta(days=keep_days)).isoformat()
    kept = [untitled(r) for r in rows.values() if not r.get("gone") and (r["flagship"] or (r["date"] or "9") >= cutoff)]
    kept.sort(key=lambda r: (r["date"] or "", r["id"]), reverse=True)
    print(f"  parser {PARSER}: {len(behind)} older PDFs to read again", flush=True)
    return {"rows": kept, "status": status, "pending": sum(not rows[r["id"]].get("tried") or bool(rows[r["id"]].get("again")) for r in pending if r["id"] in rows),
            "behind": sum(rows[r["id"]].get("parser", 1) < PARSER for r in behind)}
