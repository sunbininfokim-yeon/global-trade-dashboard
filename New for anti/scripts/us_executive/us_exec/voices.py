"""What the officials say: posts on X and press interviews.

Posts. A search only ever supplies the address of a post. The words, and whose account they are on, come from X's own
oEmbed service, so nothing a search index or a language model writes can reach the page.
  1. Grok (`XAI_API_KEY`): xAI's x_search tool, limited to our accounts.
  2. Without the key: the posts Google News lists for an account. Not every post is listed there.
Interviews. Google News titles that name the person and say it is an interview or a press conference.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import time
import urllib.error
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from typing import Callable, Dict, Iterable, List, Optional

from . import web

NEWS = "https://news.google.com/rss/search"
OEMBED = "https://publish.twitter.com/oembed"
XAI = "https://api.x.ai/v1/responses"
XAI_MODEL = "grok-4.7"
XAI_HANDLES = 10  # per request; the tool accepts 20
GAP = 4  # seconds between news searches; at 1.5 Google answered 429 after 45 of them
STATUS = re.compile(r"https?://(?:www\.|mobile\.)?(?:x|twitter)\.com/(\w{1,15})/status/(\d{15,20})")

SHOWS = (r"Squawk (?:Box|on the Street|Pod)|Face the Nation|Meet the Press|Fox News Sunday|Fox (?:&|and) Friends|State of the Union|Sunday Morning Futures"
         r"|Sunday Briefing|Mornings with Maria|Kudlow|Hannity|Ingraham Angle|Special Report|60 Minutes|News ?Hour|Morning Joe|Morning Edition|The Five"
         r"|Balance of Power|Surveillance|All-In|CNBC|Bloomberg|Newsmax|NewsNation|Fox Business|Fox News|CNN|NBC News|CBS News|ABC News|NPR|Politico"
         r"|Breitbart|Axios|Reuters|Semafor|Financial Times|Wall Street Journal|WSJ|New York Times|Washington Post|Punchbowl|AgriTalk|Brownfield|RFD-TV")
PRESS = re.compile(r"\b(?:press|news) (?:conference|briefing)|remarks to the press|to the press\b|\b(?:speaks?|talks?|brief[s]?|remarks) (?:to |with )?reporters|press gaggle|takes questions", re.I)
INTERVIEW = re.compile(rf"\binterview(?:s|ed)?\b|\bone-on-one\b|\bsits? down with\b|\bsit-down\b|\bQ ?(?:&|and) ?A\b|\bpodcast\b"
                       rf"|\b(?:tells?|told|speaks? (?:with|to)|talks? (?:with|to)|joins?|appears? on|on) (?:the )?[‘’“\"']?(?:{SHOWS})\b"
                       rf"|\btranscript\b.*(?:{SHOWS}|This Week)|(?:{SHOWS}|This Week).{{0,3}} transcript\b|on [‘“\"']This Week", re.I)
# Congress is not the press, and a story about somebody's interviews is not an interview.
TESTIMONY = re.compile(r"(?<!to )(?<!will )\btestif(?:y|ies|ied)\b|\btestimony\b|\bopening statement\b|\b(?:senate|house|congress\w*|committee|subcommittee)\b.*\bhearing\b", re.I)
NOT_PRESS = re.compile(r"\btestif|\btestimony\b|\bhearing\b|\bsubpoena|\bjob interview|\bintervie\w+ (?:candidates|for)\b|\b(?:after|following|over|amid|during|from|since)\b[^,:]*\binterviews?\b"
                       r"|\bcalls? on\b|\breacts?\b|\bmocks?\b|\bfact.?check|\bslams?\b|\bfallout\b|\bopinion\b|\banalysis\b", re.I)
TITLE_WORDS = set("""president secretary sec secy deputy under assistant attorney general ag ustr rep representative ambassador amb administrator commissioner director chief chair chairman
treasurer comptroller commandant adviser advisor czar boss head mr ms dr us u.s trump trump’s trump's treasury commerce agriculture interior energy labor transportation education war defense
hhs hud va dot doj fbi ice cbp fda nih cms epa faa blm usgs usda watch exclusive video transcript why how when what with and but says trade navy army press""".split())


class Refused(RuntimeError):
    """The search service asked us to slow down; the rest waits for the next run."""


# ------------------------------------------------------------------ news search

def search(query: str) -> List[dict]:
    time.sleep(GAP)
    try:
        body = web.get(web.query(NEWS, {"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"}), timeout=30, retries=0)
    except urllib.error.HTTPError as exc:
        if exc.code in (429, 503):
            raise Refused(f"Google News HTTP {exc.code}") from exc
        raise
    return parse_feed(body)


def parse_feed(body: bytes) -> List[dict]:
    rows = []
    for item in ET.fromstring(body).iter("item"):
        source = item.find("source")
        outlet = (source.text or "").strip() if source is not None else ""
        title = html.unescape(item.findtext("title") or "").strip()
        if outlet and title.endswith(f" - {outlet}"):
            title = title[: -len(outlet) - 3].strip()
        try:
            day = parsedate_to_datetime(item.findtext("pubDate") or "").date().isoformat()
        except (TypeError, ValueError):
            continue
        rows.append({"title": title, "link": item.findtext("link") or "", "date": day, "outlet": outlet,
                     "site": (source.get("url") or "") if source is not None else ""})
    return rows


# ------------------------------------------------------------------- interviews

def names_person(title: str, name: str) -> bool:
    """The surname alone counts only when no other given name stands before it (Judy Greer, Jensen Huang)."""
    words = [w for w in name.replace("Jr.", "").replace(" II", "").replace(",", "").split()]
    given, last = words[0], words[-1]
    if re.search(rf"\b{re.escape(given)}\b.{{0,6}}\b{re.escape(last)}\b", title, re.I):
        return True
    for hit in re.finditer(rf"\b{re.escape(last)}\b(?!-)", title):
        before = re.search(r"([\w.’'&-]+):?\s+$", title[: hit.start()])
        word = before.group(1) if before else ""
        if word and (word.lower().rstrip(".,") in TITLE_WORDS):
            return True
        if not word and len(last) > 4 and not re.match(r"\s+[A-Z][a-z]+\b", title[hit.end():]):
            return True
    return False


def interview_kind(title: str, name: str) -> Optional[str]:
    if not names_person(title, name):
        return None
    if TESTIMONY.search(title):
        return "testimony"
    if NOT_PRESS.search(title):
        return None
    if PRESS.search(title):
        return "press"
    return "interview" if INTERVIEW.search(title) else None


MARKERS = ('(interview OR transcript OR podcast OR "press conference" OR "press briefing" OR "news conference" OR "remarks to the press" OR reporters '
           'OR CNBC OR "Fox News" OR "Fox Business" OR Bloomberg OR "Face the Nation" OR "Meet the Press" OR "This Week" OR testifies OR testimony)')


def interview_query(names: List[str], window: str) -> str:
    who = " OR ".join(f'"{n.replace(" F.", "").replace(" Jr.", "").replace(" II", "")}"' for n in names)
    head = f'intitle:"{names[0].replace(" Jr.", "").split()[-1]}" {who}' if len(names) == 1 else f"({who})"
    return f"{head} {MARKERS} {window}"


OWN_RECORD = ("Roll Call", "C-SPAN", "The White House")  # outlets that carry the president's press sessions whole
PRESS_NAMES = re.compile(r"(?:Roll Call|C-SPAN|The White House|CNBC|NBC News|CBS News|ABC News|PBS|NPR|BBC|CNN|Fox News|Fox Business|Newsmax|NewsNation|Bloomberg|Reuters|AP News|Associated Press"
                         r"|The New York Times|The Wall Street Journal|WSJ|The Washington Post|TIME|Time Magazine|Politico|Axios|New York Post|The Atlantic|Financial Times|Semafor|Breitbart|The Daily Caller|USA Today|The Hill|Rev)\b.{0,60}", re.I)


def president_row(kind: str, title: str, outlet: str) -> bool:
    """Uploads of old clips and other people's posts carry the president's name too; only the press itself counts."""
    if re.search(r"\bTrump,? Jr|coronavirus|\b20(?:0\d|1\d|2[0-5])\b", title, re.I) or not PRESS_NAMES.fullmatch(outlet):
        return False
    return kind == "interview" or (kind == "press" and any(o in outlet for o in OWN_RECORD))


def president_queries(window: str) -> List[str]:
    """Everybody writes about the president, so his press sessions come from places that record them and his interviews need the word in the headline."""
    return [f'intitle:Trump ("press gaggle" OR "press conference" OR "news conference" OR "press briefing" OR "to reporters") (site:rollcall.com OR site:c-span.org OR site:whitehouse.gov) {window}',
            f'intitle:Trump intitle:interview (transcript OR "full interview" OR "exclusive interview" OR "interviews Donald Trump" OR site:rollcall.com) {window}']


def interviews(rows: Iterable[dict], person: dict) -> List[dict]:
    kept = []
    for row in rows:
        kind = interview_kind(row["title"], person["name"])
        if kind and person["rank"] == "president" and not president_row(kind, row["title"], row["outlet"]):
            continue
        if kind and "x.com" not in row["site"]:
            key = hashlib.sha1(f"{person['id']}|{row['title'].lower()}".encode()).hexdigest()[:12]
            kept.append({"id": f"i{key}", "person": person["id"], "kind": kind, "title": row["title"], "outlet": row["outlet"],
                         "date": row["date"], "url": row["link"], "direct": False})
    return kept


# ------------------------------------------------------------------------ posts

def posted_at(status: str) -> datetime:
    """X puts the time of posting into the number of the post."""
    return datetime.fromtimestamp(((int(status) >> 22) + 1288834974657) / 1000, timezone.utc).replace(microsecond=0)


def read_oembed(payload: dict) -> Optional[dict]:
    body = re.search(r"<p[^>]*>(.*?)</p>", payload.get("html") or "", re.S)
    owner = re.search(r"/(\w{1,15})/?$", payload.get("author_url") or "")
    if not body or not owner:
        return None
    text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", body.group(1))))
    text = re.sub(r"\s*(?:pic\.(?:twitter|x)\.com/\w+|https://t\.co/\w+)", "", text).strip()
    return {"handle": owner.group(1), "author": payload.get("author_name") or owner.group(1), "text": text}


def verify(status: str, handle: str) -> Optional[dict]:
    """The post as X itself serves it, or None when it is gone, empty or someone else's."""
    url = f"https://x.com/{handle}/status/{status}"
    try:
        found = read_oembed(web.get_json(web.query(OEMBED, {"url": url, "omit_script": 1, "dnt": 1}), timeout=30, retries=1))
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 404):
            return None
        raise
    if not found or found["handle"].lower() != handle.lower() or not found["text"]:
        return None
    return {"id": f"x{status}", "handle": handle, "author": found["author"], "text": found["text"],
            "at": posted_at(status).isoformat(), "url": url}


def statuses(text: str, handles: Iterable[str]) -> Dict[str, str]:
    """Every post address of our accounts in a text: number -> account."""
    ours = {h.lower(): h for h in handles}
    return {number: ours[h.lower()] for h, number in STATUS.findall(text.replace("\\/", "/")) if h.lower() in ours}


def ask_grok(handles: List[str], since: date, until: date, key: str, *, model: str = XAI_MODEL,
             post: Callable[..., bytes] = web.get) -> Dict[str, str]:
    body = {"model": model, "tools": [{"type": "x_search", "allowed_x_handles": handles, "from_date": since.isoformat(), "to_date": until.isoformat()}],
            "input": [{"role": "user", "content": "List every original post (no replies, no reposts) that these accounts published in the period: "
                       + ", ".join("@" + h for h in handles) + ". Search each account separately. Answer only with the post URLs, one per line, "
                       "in the form https://x.com/<account>/status/<id>."}]}
    reply = post(XAI, data=json.dumps(body).encode(), timeout=170, retries=0,
                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    found = statuses(reply.decode("utf-8"), handles)
    return {n: h for n, h in found.items() if posted_at(n).date() >= since}


# ---------------------------------------------------------------------- resolve

def resolve(links: List[str], seconds: float, pages: int = 4) -> Dict[str, str]:
    """Google News hands out its own addresses; opening one in a browser leads to the publisher's."""
    if not links:
        return {}
    try:
        import asyncio
        from playwright.async_api import async_playwright
    except ImportError:
        return {}
    found: Dict[str, str] = {}
    deadline = time.monotonic() + seconds

    async def main() -> None:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            queue = list(links)

            async def worker() -> None:
                context = await browser.new_context()
                await context.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "media", "font", "stylesheet") else r.continue_())
                while queue and time.monotonic() < deadline:
                    link = queue.pop(0)
                    page = await context.new_page()
                    try:
                        await page.goto(link, wait_until="commit", timeout=15000)
                        await page.wait_for_url(lambda u: "google.com" not in u.split("/")[2], timeout=12000, wait_until="commit")
                        found[link] = page.url
                    except Exception:  # noqa: BLE001 -- one address less, tried again next time
                        pass
                    await page.close()
            await asyncio.gather(*(worker() for _ in range(pages)))
            await browser.close()
    asyncio.run(main())
    return found
