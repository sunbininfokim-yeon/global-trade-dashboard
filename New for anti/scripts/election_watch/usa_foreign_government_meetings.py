"""Collect publicly reported foreign government meetings for the US geography view."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from unicodedata import combining, normalize as unicode_normalize
from urllib.parse import quote, urlencode, urljoin, urlsplit
from xml.etree import ElementTree as ET

from gdelt_headlines import SEARCH
from usa_politics_geography import ALIASES, GEOGRAPHY, counterpart_regions

CONFIG = Path(__file__).with_name("config") / "usa_foreign_government_meetings.json"
WINDOW_DAYS = 7
MAX_INDEX_LINKS = 10
MAX_SOURCE_LINKS = 6
SERBIAN = str.maketrans(dict(zip(
    "абвгдђежзијклљмнњопрстћуфхцчџш",
    ("a", "b", "v", "g", "d", "dj", "e", "z", "z", "i", "j", "k", "l", "lj", "m", "n", "nj", "o", "p", "r", "s", "t", "c", "u", "f", "h", "c", "c", "dz", "s"),
)))
NSC = re.compile(
    r"\b(?:(?:national )?(?:security|defen[cs]e) council|cabinet office briefing rooms?|COBR[A]?|"
    r"savet\w* za nacionalnu bezbednost|conseil de defense(?: et de securite nationale)?)\b|国家安全保障会議|국가안보회의|рада національної безпеки",
    re.I,
)
UN_COUNCIL = re.compile(r"\b(?:u[.]?n[.]?|united nations|onu)\s+security council\b", re.I)
US_OWNER = re.compile(r"(?:\bU[.]S[.]?(?=\s|['’]|$)|\bUS\b|\b(?i:united states|white house|washington|american)\b)")
CABINET = re.compile(
    r"\b(?:cabinet|cabinet ministers|government|ministers|prime minister|matignon|vlada\w*|vlade|"
    r"conseil des ministres)\b|閣議|関係閣僚会議|국무회의", re.I,
)
EMERGENCY = re.compile(
    r"\b(?:emergency|extraordinary|urgent|crisis|vanredn\w*|hitn\w*|extraordinaire|"
    r"urgence|reunion de crise)\b|緊急|비상|긴급", re.I,
)
MEETING = re.compile(
    r"\b(?:meeting|session|sitting|huddle|conven\w*|met|assembled|sednic\w*|sastan\w*|"
    r"sazv\w*|reunion|reuni\w*)\b|開催|会議|閣議|소집|회의", re.I,
)
HELD = re.compile(
    r"\b(?:held|met|convened|gathered|chaired|began|opened|following (?:a|the|its) (?:meeting|session)|"
    r"after (?:a|the|its) (?:meeting|session)|at (?:a|the|its) (?:emergency |extraordinary )?(?:meeting|session)|"
    r"nakon (?:zavrsene )?sednic\w*|posle sednic\w*|odrzan\w*|pocel\w*|sastao|"
    r"s.est reuni\w*|a reuni\w*|a l.issue)\b|開催した|開いた|열렸다|열었다|개최했다", re.I,
)
ANNOUNCED = re.compile(
    r"\b(?:calls? for|calls?|convenes|will (?:meet|hold|convene|chair)|scheduled|to (?:meet|hold|convene|chair)|"
    r"announces?|summons?|sazv\w*|odrzace|odrzati|reunira|convoque\w*)\b|開催へ|開催する|소집한다|개최할", re.I,
)
CANCELLED = re.compile(r"\b(?:cancel\w*|called off|postpon\w*|otkazan\w*|annul\w*|reporte\w*)\b|中止|延期|취소|연기", re.I)
UNCONFIRMED = re.compile(
    r"\b(?:(?:might|could|may|should) (?:meet|hold|convene|call)|reportedly considering|urged to hold|"
    r"called for (?:an?|the) (?:emergency|extraordinary))\b", re.I,
)
HISTORIC = re.compile(r"\b(?:last (?:year|month)|years ago|on this day|prosle godine|proslog meseca)\b", re.I)
CRISIS = re.compile(
    r"\b(?:following|after|in response to|in the wake of|over|povodom|zbog|nakon|apres|suite a)\b"
    r".{0,85}\b(?:explos\w*|blast\w*|attack\w*|earthquake|disaster|traged\w*|crisis|escalation|"
    r"nesrec\w*|napad\w*|detonac\w*|attentat\w*)\b|爆発を受け|地震を受け|폭발로|사고에 대응", re.I,
)
EXPLOSION = re.compile(r"\b(?:explos\w*|eksploz\w*|blast\w*|detonac\w*)\b|爆発|폭발", re.I)
CABINET_CRISIS = re.compile(
    r"(?:emergency|extraordinary|crisis|urgent)\s+(?:\w+\s+){0,2}(?:meeting|session|council)|"
    r"(?:vanredn\w*|hitn\w*)\s+sednic\w*|conseil des ministres extraordinaire|reunion de crise|緊急閣議|緊急関係閣僚会議|긴급\s*(?:국무|장관)회의", re.I,
)
RESPONSE = re.compile(
    r"\b(?:national (?:emergency|crisis) (?:management|response) (?:council|committee|headquarters)|"
    r"republick\w* stab\w* za vanredne situacije)\b|政府緊急対策本部|중앙재난안전대책본부", re.I,
)
RELATIVE_DAY = re.compile(r"\b(tomorrow|yesterday|sutra|juce|demain|hier)\b|明日|きのう|내일|어제", re.I)
RELATIVE_OFFSET = {
    "tomorrow": 1, "sutra": 1, "demain": 1, "明日": 1, "내일": 1,
    "yesterday": -1, "juce": -1, "hier": -1, "きのう": -1, "어제": -1,
}
MONTHS = {
    label: month for month, aliases in enumerate((
        "january januar", "february februar", "march mart", "april", "may maj", "june jun",
        "july jul", "august avgust", "september septembar", "october oktobar",
        "november novembar", "december decembar",
    ), 1) for label in aliases.split()
}
TEXT_DATE = re.compile(r"\b(\d{1,2})[.]?\s+(" + "|".join(MONTHS) + r")\s+(\d{4})\b")
VOID_TAGS = set("area base br col embed hr img input link meta param source track wbr".split())
PHASE_ORDER = {"announced": 0, "held": 1, "cancelled": 2}


def folded(text):
    decomposed = unicode_normalize("NFD", text.casefold().translate(SERBIAN))
    return unicode_normalize("NFC", "".join(char for char in decomposed if not combining(char))).replace("’", "'")


def clean(text):
    return " ".join(text.split())


def source_host(url):
    return (urlsplit(url).hostname or "").removeprefix("www.")


class OfficialPage(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.links = {}
        self.values = {}
        self.stack = []
        self.captures = []
        self.source = source

    def handle_starttag(self, tag, attributes):
        attributes = dict(attributes)
        if tag == "a" and attributes.get("href"):
            self.links.setdefault(attributes["href"], attributes.get("title", ""))
        if tag == "meta":
            name = attributes.get("property") or attributes.get("name")
            if name in {"og:title", "og:description", "article:published_time"} and attributes.get("content"):
                self.values.setdefault(name, clean(attributes["content"]))
        if tag in VOID_TAGS:
            return
        self.stack.append(tag)
        classes = (attributes.get("class") or "").split()
        for key, selected in (
            ("title", tag == self.source["title_tag"]),
            ("date", self.source["date_class"] in classes),
            ("lead", self.source["lead_class"] in classes),
        ):
            if selected:
                self.captures.append((len(self.stack), key, []))

    def handle_endtag(self, tag):
        if tag not in self.stack:
            return
        index = len(self.stack) - self.stack[::-1].index(tag) - 1
        for capture in self.captures[:]:
            depth, key, parts = capture
            if depth > index:
                self.values.setdefault(key, clean(" ".join(parts)))
                self.captures.remove(capture)
        del self.stack[index:]

    def handle_data(self, text):
        for _, _, parts in self.captures:
            parts.append(text)


def article_day(value):
    try:
        if match := TEXT_DATE.search(folded(value)):
            return date(int(match[3]), MONTHS[match[2]], int(match[1]))
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def meeting_claim(title, lead=""):
    """Require the government body, a meeting and affirmative status in the same passage."""
    context = folded(f"{title}. {lead}")[:1800]
    for passage in (folded(lead)[:1100], folded(title)):
        if NSC.search(UN_COUNCIL.sub("", passage)):
            kind = "security_council"
        elif RESPONSE.search(passage):
            kind = "emergency_response"
        else:
            kind = "emergency_cabinet"
        if kind == "emergency_cabinet" and (not CABINET.search(context) or not CABINET_CRISIS.search(passage)):
            continue
        if not MEETING.search(passage) or UNCONFIRMED.search(passage) or HISTORIC.search(passage):
            continue
        relative = RELATIVE_DAY.search(passage)
        offset = RELATIVE_OFFSET[relative[0].casefold()] if relative else 0
        if CANCELLED.search(passage):
            status = "cancelled"
        elif offset > 0:
            status = "announced"
        elif HELD.search(passage):
            status = "held"
        elif ANNOUNCED.search(passage):
            status = "announced"
        else:
            continue
        return kind, status, kind != "security_council" or bool(EMERGENCY.search(passage) or CRISIS.search(context)), offset
    return None


def headline_country(title):
    text = folded(title)
    match = NSC.search(text) or CABINET_CRISIS.search(text) or RESPONSE.search(text)
    if not match:
        return None
    leading = title[:match.start()]
    if US_OWNER.search(leading):
        return None
    # A country named only as the subject or location of a discussion cannot own the meeting.
    found = {ALIASES.get(m[0]) or ALIASES.get(m[0].casefold()) for m in GEOGRAPHY.finditer(leading)}
    return next(iter(found)) if len(found) == 1 else None


def meeting_record(title, lead, posted, url, publisher, stream, country, today):
    claim = meeting_claim(title, lead)
    if not title or not claim or not country or not posted or not today - timedelta(days=WINDOW_DAYS - 1) <= posted <= today:
        return None
    kind, status, urgent, offset = claim
    happens = posted + timedelta(days=offset)
    context = folded(f"{title}. {lead}")[:1800]
    incident = "explosion" if CRISIS.search(context) and EXPLOSION.search(context) else None
    return {
        "id": f"{country}:{kind}:{happens.isoformat()}",
        "country": country,
        "regions": sorted(counterpart_regions(country)),
        "kind": kind,
        "status": status,
        "urgent": urgent,
        "incident": incident,
        "date": happens.isoformat(),
        "sources": [{"title": title, "url": url, "publisher": publisher, "stream": stream,
                     "status": status, "published_date": posted.isoformat()}],
    }


def official_entries(source, reader, today):
    index = OfficialPage(source)
    index.feed(reader(source["url"]))
    targets = {}
    for href, title in index.links.items():
        candidate = urlsplit(urljoin(source["url"], href))
        if (candidate.scheme == "https" and candidate.netloc == urlsplit(source["url"]).netloc
                and re.fullmatch(source["article_path"], candidate.path)):
            url = candidate._replace(path=quote(candidate.path, safe="/%._-"), query="", fragment="").geturl()
            targets[url] = bool(NSC.search(folded(f"{title} {candidate.path.replace('_', ' ')}")))
    selected = sorted(targets, key=lambda url: not targets[url])[:MAX_INDEX_LINKS]

    def read_article(url):
        try:
            page = OfficialPage(source)
            page.feed(reader(url))
            fields = page.values
            title = fields.get("og:title") or fields.get("title", "")
            lead = fields.get("lead") or fields.get("og:description", "")
            posted = article_day(fields.get("article:published_time") or fields.get("date", ""))
            return meeting_record(title, lead, posted, url, source["label"], "official", source["country"], today)
        except (OSError, ValueError):
            return None

    with ThreadPoolExecutor(max_workers=4) as workers:
        return [record for record in workers.map(read_article, selected) if record]


def search_entries(source, reader, today, config, publishers):
    language = source["locale"].split(":")[1]
    params = {"q": f"({source['query']}) when:{WINDOW_DAYS}d", "lang": language}
    root = ET.fromstring(reader(SEARCH + urlencode(params)))
    if root.find("channel") is None:
        raise ValueError("Expected search RSS")
    official = config["official_publishers"]
    rows = []
    for item in root.findall("./channel/item"):
        origin = item.find("source")
        if origin is None:
            continue
        domain = source_host(origin.get("url", ""))
        gov = official.get(domain)
        title = clean(item.findtext("title", "")).removesuffix(" - " + (origin.text or "").strip())
        link = urlsplit(item.findtext("link", ""))
        if (not gov and domain not in publishers) or link.scheme != "https" or not f".{(link.hostname or '').removeprefix('www.')}".endswith("." + domain):
            continue
        posted_text = item.findtext("pubDate", "")
        try:
            posted = parsedate_to_datetime(posted_text).date()
        except ValueError:
            continue
        code = gov["country"] if gov else headline_country(title)
        if row := meeting_record(title, "", posted, link.geturl(), gov["label"] if gov else publishers[domain],
                                 "official" if gov else "news", code, today):
            rows.append(row)
    return rows


def official_feed(source, reader, today):
    root = ET.fromstring(reader(source["url"]))
    if root.find("{*}channel") is not None:
        entries = root.findall("./{*}channel/{*}item")
    elif root.tag.split("}")[-1] == "feed":
        entries = root.findall("{*}entry")
    else:
        raise ValueError("Expected official RSS or Atom")
    rows = []
    for entry in entries[:35]:
        link = next((node for node in entry.findall("{*}link") if node.get("rel", "alternate") == "alternate"), None)
        if link is None:
            continue
        url = urlsplit(link.get("href") or link.text or "")
        if url.scheme != "https" or source_host(url.geturl()) != source_host(source["url"]):
            continue
        timestamp = entry.findtext("{*}published") or entry.findtext("{*}pubDate") or entry.findtext("{*}updated", "")
        posted = article_day(timestamp)
        if not posted:
            try:
                posted = parsedate_to_datetime(timestamp).date()
            except ValueError:
                continue
        title = clean(entry.findtext("{*}title", ""))
        lead = entry.findtext("{*}summary") or entry.findtext("{*}description", "")
        lead = clean(re.sub(r"<[^>]*>", " ", unescape(lead)))
        if row := meeting_record(title, lead, posted, url.geturl(), source["label"], "official", source["country"], today):
            rows.append(row)
    return rows


def source_rank(source):
    return source["stream"] == "official", source["published_date"], PHASE_ORDER[source["status"]]


def merge_meetings(previous, candidates, today):
    cutoff = (today - timedelta(days=WINDOW_DAYS - 1)).isoformat()
    meetings = {}
    for row in [*previous, *candidates]:
        if row["date"] < cutoff:
            continue
        current = meetings.setdefault(row["id"], {**row, "sources": []})
        current["urgent"] |= row["urgent"]
        if not current.get("incident"):
            current["incident"] = row.get("incident")
        # Google News RSS 는 재배포를 금지하므로 예전 수집분의 링크를 이어 쓰지 않는다.
        by_url = {source["url"]: source for source in [*current["sources"], *row["sources"]]
                  if urlsplit(source["url"]).hostname != "news.google.com"}
        if not by_url:
            if not current["sources"]:
                del meetings[row["id"]]
            continue
        ranked = sorted(by_url.values(), key=source_rank, reverse=True)[:MAX_SOURCE_LINKS]
        current["sources"] = ranked
        current["status"] = ranked[0]["status"]
    return sorted(meetings.values(), key=lambda row: (row["urgent"], row["date"], row["id"]), reverse=True)


def refresh_meetings(previous, now, publishers, *, official_reader, search_reader, config=None):
    config = config or json.loads(CONFIG.read_text(encoding="utf-8"))
    today = now.astimezone(timezone.utc).date()
    publishers = {**publishers, **config["additional_publishers"]}
    official = [(source, official_entries, official_reader, ()) for source in config["official_indexes"]]
    official += [(source, official_feed, search_reader, ()) for source in config.get("official_feeds", [])]
    searches = [(source, search_entries, search_reader, (config, publishers)) for source in config["searches"]]

    def collect(job):
        source, collect_entries, reader, extra = job
        try:
            rows = collect_entries(source, reader, today, *extra)
            return rows, {"id": source["id"], "status": "ok", "count": len(rows)}
        except (OSError, ValueError, ET.ParseError) as error:
            print(f"foreign meetings {source['id']}: {error}")
            return [], {"id": source["id"], "status": "unavailable"}

    with ThreadPoolExecutor(max_workers=4) as feeds, ThreadPoolExecutor(max_workers=2) as press:
        official_results = feeds.map(collect, official)
        press_results = press.map(collect, searches)
        results = [*official_results, *press_results]
    meetings = merge_meetings(previous.get("foreign_government_meetings", []),
                              [row for rows, _ in results for row in rows], today)
    return {"foreign_government_meetings": meetings, "foreign_government_meeting_sources": [status for _, status in results]}
