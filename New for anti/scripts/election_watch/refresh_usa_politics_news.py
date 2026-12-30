"""Collect public U.S. politics RSS into the country dashboard's static snapshot."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from gzip import GzipFile
from hashlib import sha256
from html import unescape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from gdelt_headlines import SEARCH, Headlines
from politics_article_crawl import public_response
from politics_media import press_config, press_snapshot, references_fed
from politics_office_terms import expired_office_scopes, independent_reference, is_in_term, office_scopes, person_terms
from usa_foreign_government_meetings import refresh_meetings
from usa_politics_agencies import treasury_entries
from usa_politics_executive import (
    executive_matcher, federal_register_entries, load_catalog, register_sources, verified_releases,
)
from usa_politics_people import GROUP_LABELS, build_directory, build_matcher, load_roster_inputs, watch_sources
from usa_politics_geography import current_geography, policy_geography, publish_geography, topics_with_geography
from usa_politics_live_offices import sync_usa_offices
from usa_politics_topics import PEOPLE, TOPIC_LABELS, classify, institutions_for, people_for

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config/usa_politics_news_sources.json"
MEETINGS_CONFIG = ROOT / "config/usa_foreign_government_meetings.json"
REPORTS_CONFIG = ROOT / "config/usa_politics_major_reports.json"
SCHEMA = "usa_politics_news_v1"
OUTPUT = ROOT.parents[1] / f"public/data/{SCHEMA}.json"
WINDOW_DAYS = 30
FOREIGN_POLICY_WINDOW_DAYS = 60
PER_SOURCE_LIMIT = 30
PER_PUBLISHER_LIMIT = 5
MAX_BYTES = 8_000_000
OFFICIAL_ACTIONS = {
    "executive orders": "executive_order",
    "proclamations": "proclamation",
    "memoranda": "memorandum",
    "nominations & appointments": "nomination",
}
TAGS_TO_SKIP = {"script", "style", "iframe"}
US_POLITICAL_CONTEXT = re.compile(
    r"(?:\bU\.S\.(?=\s|$)|\bUS\b|(?i:\b(?:United States|Congress|White House|Trump administration|"
    r"Senate majority leader|Senate minority leader|First Amendment)\b))"
)
MEDIA_GENRES = {
    "opinion": r"^(?:opinion|editorial|commentary)\s*[:|—–-]",
    "analysis": r"^analysis\s*[:|—–-]|^(?:what to know|what we know|who is)\b|\b(?:explained|explainer)\s*[.!?]?$",
}


class FeedText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = None

    def handle_starttag(self, tag, _attrs):
        if tag in TAGS_TO_SKIP:
            self.skip = self.skip or tag
        elif tag in {"p", "br", "li", "div", "h2", "h3"} and self.skip is None:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.skip == tag:
            self.skip = None

    def handle_data(self, text):
        if self.skip is None:
            self.parts.append(text)


def plain(value):
    parser = FeedText()
    parser.feed(value)
    parser.close()
    return " ".join(unescape("".join(parser.parts)).split())


def utc(value):
    if not value:
        return None
    try:
        try:
            moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            moment = parsedate_to_datetime(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return moment.replace(tzinfo=moment.tzinfo or timezone.utc).astimezone(timezone.utc)


def host(url):
    return (urlsplit(url).hostname or "").removeprefix("www.").lower()


def clean_url(url):
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username or parts.password:
        return ""
    query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
             if not key.lower().startswith("utm_") and key.lower() not in {"fbclid", "gclid", "oc"}]
    return urlunsplit((parts.scheme, parts.netloc.lower(), parts.path, urlencode(query), ""))


def feed_url(source):
    if "url" in source:
        return source["url"]
    return SEARCH + urlencode({"q": source["query"], "lang": "en"})


def fetch(url):
    request = Request(url, headers={
        "User-Agent": "GlobalTradeDashboard/1.0 (public politics RSS reader)",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, application/json, text/html, text/xml",
    })
    with urlopen(request, timeout=20) as response:
        if response.headers.get("Content-Encoding", "").lower() == "gzip":
            with GzipFile(fileobj=response) as decompressed:
                try:
                    data = decompressed.read(MAX_BYTES + 1)
                except EOFError as error:
                    raise ValueError("Incomplete compressed feed") from error
        else:
            data = response.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Source payload too large")
    return data


def feed_entries(data):
    root = ET.fromstring(data)
    if root.tag.split("}")[-1] == "feed":  # Atom
        return root.findall("{*}entry")
    channel = root.find("{*}channel")
    if channel is None:
        raise ValueError("Expected RSS or Atom")
    return channel.findall("{*}item")


def body_text(entry, name):
    child = entry.find("{*}" + name)
    return plain("".join(child.itertext())) if child is not None else ""


def document_kind(entry, source, title):
    kind = source["kind"]
    if source.get("format") == "federal_register":
        return entry.findtext("{*}category", kind)
    if kind == "agency_release":
        category = entry.findtext("{*}category", "")
        return {"readouts": "readout", "statements-remarks": "remarks",
                "secretary-statements-remarks": "remarks"}.get(category, kind)
    if kind == "presidential_action":
        for category in entry.findall("{*}category"):
            exact = (category.text or category.get("term") or "").strip().lower()
            if exact in OFFICIAL_ACTIONS:
                return OFFICIAL_ACTIONS[exact]
    if kind == "briefing" and re.search(r"\bsigned into law\b", title, re.I):
        return "law_signed"
    if source["group"] == "media":
        categories = {(category.text or category.get("term") or "").strip().lower()
                      for category in entry.findall("{*}category")}
        if categories & {"opinion", "commentary", "editorial"}:
            return "opinion"
        if categories & {"analysis", "explainer"}:
            return "analysis"
        for genre, expression in MEDIA_GENRES.items():
            if re.search(expression, title, re.I):
                return genre
    return kind


def agency_speaker(title, excerpt, content, institutions):
    if "treasury" in institutions and re.match(
        r"^(?:remarks|statement|testimony) (?:by|from|of) (?:the )?"
        r"(?:(?:secretary of the treasury|treasury secretary|secretary) )?(?:Scott )?Bessent\b",
        title, re.I,
    ):
        return "bessent"
    if "state_department" in institutions and (
        re.match(r"^Author:\s*(?:U\.S\. )?Secretary of State Marco Rubio\b", content, re.I)
        or re.match(r"^Secretary (?:of State Marco )?Rubio(?:'s)? (?:delivers (?:a )?(?:keynote|remarks)|keynote address|remarks to the press)\b",
                    f"{title} {excerpt}", re.I)
        or re.match(r"^Secretary (?:of State )?(?:Marco )?Rubio delivers (?:a )?(?:keynote|remarks)\b", excerpt, re.I)
    ):
        return "rubio"
    return None


def truth_original(entry, archive_url):
    original = entry.findtext("{https://truthsocial.com/ns}originalUrl", "")
    post_id = entry.findtext("{https://truthsocial.com/ns}originalId", "")
    if (
        not re.fullmatch(r"https://www\.trumpstruth\.org/statuses/[0-9]+", archive_url)
        or entry.findtext("{http://purl.org/dc/elements/1.1/}creator") != "Donald J. Trump"
        or entry.findtext("{https://www.trumpstruth.org/rss-extensions}postType") != "original"
        or entry.findtext("{https://www.trumpstruth.org/rss-extensions}removed") != "false"
        or not re.fullmatch(r"[0-9]+", post_id)
        or not re.fullmatch(rf"https://truthsocial\.com/@realDonaldTrump/(?:posts/)?{post_id}", original, re.I)
    ):
        return ""
    return f"https://truthsocial.com/@realDonaldTrump/posts/{post_id}"


def normalize(entry, source, publishers, now, match_people, match_executive, affiliations=None, *, window_days=WINDOW_DAYS):
    title = body_text(entry, "title")
    link = next((node for node in entry.findall("{*}link") if node.get("rel", "alternate") == "alternate"), None)
    if not title or link is None:
        return None
    origin = feed_url(source)
    raw_url = urljoin(origin, (link.get("href") or link.text or "").strip())
    is_search = "query" in source
    if not is_search and host(raw_url) != host(origin):
        return None
    # The majority leader's official HTTPS feed still emits same-host HTTP links.
    if source["group"] != "media" and raw_url.startswith("http://"):
        raw_url = "https://" + raw_url.removeprefix("http://")
    url = clean_url(raw_url)
    if source.get("format") == "truth_archive":
        url = truth_original(entry, url)
    if not url:
        return None
    if source.get("channel_id") and (
        entry.findtext("{*}channelId") != source["channel_id"]
        or urlsplit(url).path != "/watch"
    ):
        return None

    published = utc(entry.findtext("{*}pubDate") or entry.findtext("{*}published") or entry.findtext("{*}updated"))
    if not published or published > now + timedelta(hours=1):
        return None
    group = source["group"]
    publisher_label = source["label"]
    publication_date = entry.findtext("{*}documentDate")
    domain = host(url)
    if is_search:
        publisher = entry.find("{*}source")
        domain = host(publisher.get("url", "")) if publisher is not None else ""
        if (domain not in publishers or domain not in source.get("allowed_publishers", publishers)
                or not f".{host(url)}".endswith("." + domain)):
            return None
        publisher_label = publishers[domain]
        title = re.sub(rf"\s+[-–—|]\s+{re.escape(publisher_label)}$", "", title, flags=re.I)
        excerpt = ""
        content = ""
    else:
        if group == "media":
            if domain not in publishers:
                return None
            publisher_label = publishers[domain]
        excerpt = body_text(entry, "description") or body_text(entry, "summary")
        content = body_text(entry, "encoded")
        if source.get("channel_id"):
            raw = entry.findtext("{*}group/{*}description", "")
            excerpt = plain(raw.partition("----------")[0])
    kind = document_kind(entry, source, title)

    if kind == "congressional_record":
        match = re.search(r"/CREC-(\d{4}-\d{2}-\d{2})$", urlsplit(url).path)
        if not match or not utc(match[1]):
            return None
        publication_date = match[1]
        if utc(publication_date) < now - timedelta(days=window_days):
            return None
        excerpt = ""
    if published < now - timedelta(days=window_days):
        return None

    context = (excerpt or content)[:1600]
    topics = classify(title, context, kind)
    institutions = institutions_for(title, source.get("institutions", ()))
    if group == "white_house":
        institutions = [*institutions, "eop"]
    institutions = match_executive(title, institutions, context if group in {"white_house", "agencies"} else "")
    tail = content[-520:].split("The post ", 1)[0].strip()
    is_signature = group == "white_house" and bool(re.search(r"\bDONALD J\. TRUMP$", tail))
    people_context = f"{excerpt} {content}"[:6500] if group == "agencies" else context
    if group == "social":
        people = [{"id": "trump", "match": "author"}]
    else:
        people = people_for(title, people_context, group, kind, signed_by_trump=is_signature)
        people += match_people(title, people_context)
    day = publication_date or published.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    if affiliations:
        institutions = match_executive("", [*institutions, *office_scopes(people, affiliations, day)])
    if group == "agencies":
        attributed = agency_speaker(title, excerpt, content, institutions)
        for person in people:
            if person["id"] == attributed:
                person["match"] = "issuer"
    geography = policy_geography(title, context, topics=topics, institutions=institutions)
    topics = topics_with_geography(topics, geography, institutions)
    if group == "media":
        is_fed = references_fed(f"{title} {context}")
        if is_fed and "federal_reserve" not in institutions:
            institutions.append("federal_reserve")
        if source.get("requires_fed") and not is_fed:
            return None
        if source.get("requires_us"):
            categories = {(category.text or "").strip() for category in entry.findall("{*}category")}
            if "U.S." not in categories and not US_POLITICAL_CONTEXT.search(f"{title} {context}"):
                return None
        topic_keys = {entry["topic"] for entry in topics}
        if source.get("requires_institution") and source["requires_institution"] not in institutions:
            return None
        if source.get("requires_topic") and source["requires_topic"] not in topic_keys:
            return None
        tracks = source.get("tracks")
        if tracks and not any(row["id"] in tracks for row in people):
            return None
        track = source.get("track")
        if track == "trump" and "unclassified" in topic_keys:
            return None
        if track and not any(row["id"] == track for row in people):
            if not source.get("allow_search_association") or kind not in MEDIA_GENRES or "unclassified" in topic_keys:
                return None
            people.append({"id": track, "match": "search"})
    key = url
    if group == "media":
        folded = re.sub(r"[^\w]+", " ", title.casefold()).strip()
        key = f"{domain}/{published.date()}/{folded}"
    row = {
        "id": sha256(key.encode()).hexdigest()[:20],
        "title": title[:100].rstrip() + "…" if group == "social" and len(title) > 100 else title,
        "url": url,
        "published_at": published.isoformat(),
        "source_ids": [source["id"]],
        "publisher": publisher_label,
        "group": group,
        "stream": {"media": "news", "social": "social"}.get(group, "policy"),
        "institutions": institutions,
        "kind": kind,
        "topics": topics,
        "people": people,
    }
    if group == "media":
        row["publisher_domain"] = domain
    if publication_date:
        row["document_date"] = publication_date
    if entry.get("body_state"):
        row["body_state"] = entry.get("body_state")
    if geography:
        row["foreign_policy"] = geography
    return row


def read_source(source, publishers, now, reader, match_people, match_executive, affiliations=None):
    if source.get("format") == "treasury_index":
        rows = treasury_entries(source["manifest_url"], (now - timedelta(days=WINDOW_DAYS)).date(), now.date(), reader)
    elif source.get("format") == "federal_register":
        rows = federal_register_entries(source, (now - timedelta(days=WINDOW_DAYS)).date(), now.date(), reader)
    else:
        rows = feed_entries(reader(feed_url(source)))
    if source.get("format") == "truth_archive" and rows and not any(
        row.find("{https://truthsocial.com/ns}originalId") is not None for row in rows
    ):
        raise ValueError("Truth Social archive is missing post IDs")
    items = [item for entry in rows
             if (item := normalize(entry, source, publishers, now, match_people, match_executive, affiliations))]
    if (source["group"] != "media" and source.get("format") != "federal_register"
            and not items and (not rows or not source.get("allow_empty"))):
        raise ValueError("No recent entries recognized")
    return items


def latest(items):
    return sorted(items, key=lambda row: (row.get("document_date", row["published_at"][:10]),
                                         row["published_at"], row["id"]), reverse=True)


def spread(rows, limit, per_publisher=PER_PUBLISHER_LIMIT):
    """최신순을 지키되 한 매체가 검색 결과 하나를 채우지 못하게 매체마다 상한을 둔다."""
    count, picked = {}, []
    for row in rows:
        publisher = row["publisher"]
        count[publisher] = count.get(publisher, 0) + 1
        if count[publisher] <= per_publisher:
            picked.append(row)
    return picked[:limit]


def restore_row(row, source):
    if "stream" in row and "institutions" in row:
        return {**row, "source_ids": [source["id"]]}
    topics = row["topics"]
    religion = next((entry for entry in classify(row["title"], kind=row["kind"])
                     if entry["topic"] == "religion"), None)
    if religion and not any(entry["topic"] == "religion" for entry in topics):
        if topics[0]["topic"] == "unclassified":
            topics = [religion]
        else:
            topics = [*topics[:2], religion]
    return {
        **row,
        "source_ids": [source["id"]],
        "stream": "news" if row["group"] == "media" else "policy",
        "institutions": institutions_for(row["title"], source.get("institutions", ())),
        "topics": topics,
    }


def merge_item(existing, row):
    for field in ("source_ids", "institutions"):
        existing[field] = list(dict.fromkeys(existing[field] + row[field]))
    existing["people"] = merge_people(existing["people"], row["people"])
    if "foreign_policy" in row and "foreign_policy" not in existing:
        existing["foreign_policy"] = row["foreign_policy"]


def merge_people(previous, latest):
    people = {person["id"]: person for person in previous}
    for person in latest:
        if person["id"] not in people or people[person["id"]]["match"] == "search":
            people[person["id"]] = person
    return list(people.values())



def publish_people(payload, directory):
    return {
        **payload,
        "person_labels": {**{key: value[0] for key, value in PEOPLE.items()},
                          **{key: row["label"] for key, row in directory.items()}},
        "person_groups": GROUP_LABELS,
        "people_directory": directory,
    }


def reindex_people(previous, directory):
    match_people = build_matcher(directory)
    rows = [
        {**row, "people": merge_people(row["people"], match_people(row["title"], ""))}
        if row.get("group") != "social" else row
        for row in previous["items"]
    ]
    return publish_people({**previous, "items": rows}, directory)



def matcher_with_former_holders(directory, terms):
    former = {
        row["person_id"]: {"names": [row["name"]], "mentions": [], "roles": []}
        for row in terms if row.get("until") and row["person_id"] not in directory
    }
    return build_matcher({**former, **directory})


def dated_us_scopes(row, catalog, affiliation, day, people_at_date, match):
    explicit = institutions_for(row["title"])
    scopes = match(row["title"], [*explicit, *office_scopes(people_at_date, affiliation, day)])
    ended = expired_office_scopes(row["people"], affiliation, day)
    independent = {
        key for key in ended if any(
            independent_reference(re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", re.I), row["title"])
            for term in catalog.get(key, {}).get("terms", ())
        )
    }
    if "federal_reserve" not in scopes and ("federal_reserve" in row.get("institutions", ()) or references_fed(row["title"])):
        scopes.append("federal_reserve")
    if independent_reference(re.compile(r"\b(?:White House|Trump administration|Biden administration)\b", re.I), row["title"]):
        independent.add("white_house")
    if independent_reference(re.compile(r"\b(?:U\.S\. Senate|House of Representatives|Congress)\b", re.I), row["title"]):
        independent.update({"house", "senate", "congress"} & set(explicit))
    filtered = [key for key in scopes if key not in ended or key in independent]
    return match("", filtered)


def departed_holders(directory, terms):
    return {row["person_id"] for row in terms if row.get("until") and row["person_id"] not in directory}


VERIFIED_FEEDS = {
    "verified-executive-releases": ("부처·백악관 공식 원문", "agencies"),
    "verified-foreign-press": ("대외 정책 관련 언론 원문", "media"),
}


def with_executive_index(payload, config, catalog, directory, now, releases=()):
    match = executive_matcher(catalog)
    prior = {row["id"]: row for row in payload["sources"]}
    sources = [dict(status) for status in payload["sources"] if status["id"] not in VERIFIED_FEEDS]
    lookup = {s["id"]: s for s in [*config["sources"], *register_sources(catalog)]}
    for source_id, source in lookup.items():
        if source_id not in prior:
            sources.append({
                "id": source_id, "label": source["label"], "group": source["group"],
                "feed_url": feed_url(source), "status": "not_checked", "last_success_at": None, "item_count": 0,
            })
    for status in sources:
        source = lookup.get(status["id"])
        if source and source.get("institutions"):
            status["institutions"] = source["institutions"]
        elif source and source.get("requires_institution"):
            status["institutions"] = [source["requires_institution"]]

    fed_ids = {key for key, person in directory.items()
               if any(role["group"] == "central_bank" for role in person["roles"])}
    terms = payload.get("office_terms", [])
    affiliations = person_terms(terms)
    expired_accounts = {
        (seat["person_id"], institution)
        for seat in terms if seat.get("until")
        for institution in expired_office_scopes([{"id": seat["person_id"]}], affiliations, now.date().isoformat())
    }
    accounts = [row for row in config.get("social_accounts", [])
                if (row.get("person"), row.get("institution")) not in expired_accounts]
    items = {}
    for row in payload["items"]:
        source_ids = [key for key in row["source_ids"] if key not in VERIFIED_FEEDS]
        if not source_ids:
            continue
        published = utc(row["published_at"])
        day = row.get("document_date") or (published or now).astimezone(ZoneInfo("America/New_York")).date().isoformat()
        people_at_date = [
            person for person in row["people"]
            if person["id"] not in affiliations or person["id"] in directory
            or any(is_in_term(seat, day) for seat in affiliations[person["id"]])
        ]
        media = bool(affiliations and row["group"] == "media")
        scopes = dated_us_scopes(row, catalog, affiliations, day, people_at_date, match) if media else list(row.get("institutions", ()))
        if row["group"] == "white_house":
            scopes.append("eop")
        if fed_ids.intersection(person["id"] for person in people_at_date):
            scopes.append("federal_reserve")
        if not media:
            scopes = match(row["title"], [*scopes, *office_scopes(people_at_date, affiliations, day)])
        items[row["id"]] = {**row, "source_ids": source_ids, "people": people_at_date, "institutions": scopes}

    verified_rows = {key: {} for key in VERIFIED_FEEDS}
    people = build_matcher(directory)
    for release in releases:
        scopes = [key for key in release["institutions"] if key in catalog]
        if not scopes:
            continue
        url = release["url"]
        source_id = "verified-foreign-press" if release.get("stream") == "news" else "verified-executive-releases"
        source = {
            "id": source_id, "group": VERIFIED_FEEDS[source_id][1], "url": url,
            "label": release.get("publisher") or "·".join(catalog[key]["label"] for key in scopes),
            "kind": release["kind"], "institutions": scopes,
        }
        entry = ET.Element("item")
        for key, value in {
            "title": release["title"], "link": url, "pubDate": release["date"], "documentDate": release["date"],
            "description": release.get("description") or "",
        }.items():
            ET.SubElement(entry, key).text = value
        window_days = FOREIGN_POLICY_WINDOW_DAYS if release.get("foreign_policy") else WINDOW_DAYS
        row = normalize(entry, source, config["media_publishers"], now, people, match, window_days=window_days)
        if row is None:
            continue
        if release.get("foreign_policy"):
            row["foreign_policy"] = release["foreign_policy"]
        if release.get("title_ko"):
            row["title_ko"] = release["title_ko"]
        if row["id"] in items:
            prior_item = items[row["id"]]
            merge_item(prior_item, row)
            if release.get("foreign_policy"):
                prior_item.update(url=row["url"], foreign_policy=row["foreign_policy"])
        else:
            items[row["id"]] = row
        verified_rows[source_id][row["id"]] = scopes

    for source_id, records in verified_rows.items():
        if not records:
            continue
        label, group = VERIFIED_FEEDS[source_id]
        sources.append({
            "id": source_id, "label": label, "group": group, "status": "verified",
            "feed_url": None, "last_success_at": None, "item_count": len(records),
            "institutions": sorted({scope for scopes in records.values() for scope in scopes}),
        })
    return {
        **payload, "executive_institutions": catalog, "social_accounts": accounts,
        "sources": sources, "items": latest(items.values()),
    }


def refresh(config, previous, now, reader=fetch, *, directory=None, catalog=None, releases=(), office_rosters=None, office_terms=()):
    directory = directory or {}
    catalog = catalog or {}
    departed = departed_holders(directory, office_terms)
    paused = {
        source["id"]: source["track"] for source in config["sources"]
        if source.get("track") in departed
    }
    sources = [*config["sources"], *register_sources(catalog), *watch_sources(directory, config["sources"])]
    match_people = matcher_with_former_holders(directory, office_terms)
    match_executive = executive_matcher(catalog)
    affiliations = person_terms(office_terms)
    if previous:
        previous = reindex_people(previous, directory)

    prior_status = {row["id"]: row for row in previous.get("sources", [])}
    # Google News RSS 는 재배포를 금지하므로 예전 수집분도 이어 쓰지 않는다.
    previous_items = [row for row in previous.get("items", []) if host(row["url"]) != "news.google.com"]
    current_time = now.isoformat()
    deadline = now - timedelta(days=WINDOW_DAYS)
    gathered = {}
    statuses = []

    def collect(source):
        if source["id"] in paused:
            return [], None
        try:
            return read_source(source, config["media_publishers"], now, reader, match_people, match_executive, affiliations), None
        except (OSError, ET.ParseError, ValueError) as error:
            return [], str(error)

    with ThreadPoolExecutor(max_workers=min(len(sources), 8)) as workers:
        for source, (items, error) in zip(sources, workers.map(collect, sources)):
            source_id = source["id"]
            prior = prior_status.get(source_id, {})
            former_person = paused.get(source_id)
            retained = {
                row["id"]: restore_row(row, source)
                for row in previous_items if source_id in row["source_ids"]
                and (utc(row.get("document_date") or row["published_at"]) or deadline) > deadline
                and (not former_person or any(
                    is_in_term(seat, row.get("document_date") or utc(row["published_at"]).astimezone(
                        ZoneInfo("America/New_York")).date().isoformat())
                    for seat in affiliations[former_person]
                ))
            }
            if source.get("format") == "truth_archive" and not error and not former_person:
                retained.clear()
            for row in items:
                old = retained.get(row["id"], {})
                if (row.get("body_state") == "title_only" and old.get("body_state") == "verified"
                        and row["title"] == old["title"] and row["published_at"] == old["published_at"]):
                    continue
                retained[row["id"]] = row
            limit = source.get("limit", PER_SOURCE_LIMIT)
            selected = latest(retained.values())
            selected = spread(selected, limit) if "query" in source else selected[:limit]
            status = {
                "id": source_id,
                "label": source["label"],
                "group": source["group"],
                "feed_url": feed_url(source),
                "status": "inactive" if former_person else (("stale" if selected else "unavailable") if error else "ok"),
                "last_success_at": prior.get("last_success_at") if error or former_person else current_time,
                "item_count": len(selected),
            }
            if source.get("format") == "treasury_index":
                status["title_only_count"] = sum(row.get("body_state") == "title_only" for row in selected)
            statuses.append(status)
            if error:
                print(f"{source_id}: {error}")
            for row in selected:
                if row["id"] in gathered:
                    merge_item(gathered[row["id"]], row)
                else:
                    gathered[row["id"]] = row

    if not any(source["status"] == "ok" for source in statuses):
        raise RuntimeError("All U.S. politics feeds failed. The existing snapshot was preserved.")
    payload = publish_people({
        "schema": SCHEMA,
        "country": config["country"],
        "updated_at": current_time,
        "window_days": WINDOW_DAYS,
        "topic_labels": TOPIC_LABELS,
        "sources": statuses,
        "items": latest(gathered.values()),
        "office_rosters": office_rosters or {},
        "office_terms": list(office_terms),
    }, directory)
    return with_executive_index(payload, config, catalog, directory, now, releases) if catalog else payload


def with_foreign_policy_archive(payload, previous, now, *, keep_previous_releases=False):
    current_cutoff = now - timedelta(days=WINDOW_DAYS)
    archive_cutoff = now - timedelta(days=FOREIGN_POLICY_WINDOW_DAYS)
    current_items = []
    current_ids = set()
    archived = {}

    def document_time(row):
        return utc(row.get("document_date") or row["published_at"])

    for row in payload["items"]:
        if not row.get("foreign_policy") or document_time(row) >= current_cutoff:
            current_items.append(row)
            current_ids.add(row["id"])
    retained = [row for row in [*previous.get("foreign_policy_archive", []), *previous.get("items", [])]
                if host(row.get("url", "")) != "news.google.com"
                and (keep_previous_releases or set(row["source_ids"]) - VERIFIED_FEEDS.keys())]
    for row in [*retained, *payload["items"]]:
        if (row["id"] not in current_ids and row.get("foreign_policy")
                and row.get("stream") in {"policy", "news"}
                and archive_cutoff <= document_time(row) <= now):
            archived[row["id"]] = {**row, "foreign_policy": current_geography(row["foreign_policy"])}
    return {**payload, "items": current_items, "foreign_policy_archive": latest(archived.values()),
            "foreign_policy_window_days": FOREIGN_POLICY_WINDOW_DAYS}


def with_major_reports(payload, now):
    catalog = json.loads(REPORTS_CONFIG.read_text(encoding="utf-8"))
    publishers = catalog["publishers"]
    countries = catalog["country_labels"]
    items = []
    for document in catalog["reports"]:
        published = utc(document["date"])
        url = clean_url(document["url"])
        if not published or not url:
            raise ValueError(f"Invalid report date or link: {document['id']}")
        if published.date() > now.date():
            continue
        publisher = publishers[document["publisher"]]
        topics = document["topics"]
        if set(topics) - TOPIC_LABELS.keys() or set(document["countries"]) - countries.keys():
            raise ValueError(f"Unknown report topic or country: {document['id']}")
        items.append({
            "id": document["id"], "stream": "reports", "kind": "official_report",
            "publisher": publisher["label"], "institutions": publisher["institutions"],
            "title": document["title"], "title_ko": document["title_ko"], "url": url,
            "document_date": document["date"], "published_at": published.isoformat(),
            "people": [], "countries": document["countries"],
            "topics": [{"topic": topic, "evidence": []} for topic in topics],
        })
    if len(items) != len({row["id"] for row in items}) or len(items) != len({row["url"] for row in items}):
        raise ValueError("Duplicate major report ID or source URL")
    return {
        **payload, "major_reports": latest(items), "report_publishers": publishers,
        "report_country_labels": countries,
    }


def write_snapshot(output, payload):
    output.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = None
    try:
        with NamedTemporaryFile(mode="w", dir=output.parent, encoding="utf-8", delete=False) as tmp:
            tmp_path = Path(tmp.name)
            json.dump(payload, tmp, ensure_ascii=False, indent=2)
            tmp.write("\n")
        tmp_path.chmod(0o644)
        os.replace(tmp_path, output)
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


def search_domains(config):
    meetings = json.loads(MEETINGS_CONFIG.read_text(encoding="utf-8"))
    return {*config["media_publishers"], *meetings["additional_publishers"], *meetings["official_publishers"]}


def search_reader(config, previous, now):
    """GDELT 가 멈추면 기사 검색만 실패로 두고 공식 발표 수집은 계속한다. 다음 실행이 같은 지점부터 다시 읽는다."""
    try:
        headlines = Headlines.load(search_domains(config), now, previous.get("search_through"))
        return headlines.reader(fetch), headlines.through
    except RuntimeError as error:
        message = str(error)

    def without_search(url):
        if url.startswith(SEARCH):
            raise OSError(message)
        return fetch(url)
    return without_search, previous.get("search_through")


def collect_foreign_meetings(previous, config, now, reader):
    return refresh_meetings(previous, now, config["media_publishers"],
                            official_reader=lambda url: public_response(url)[0], search_reader=reader)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--reindex-people", action="store_true",
                        help="Match existing headlines with the current public rosters without fetching feeds")
    parser.add_argument("--reindex-executive", action="store_true",
                        help="Publish institution links and verified releases without fetching feeds")
    parser.add_argument("--refresh-offices", action="store_true", help="Read live offices while reindexing an existing snapshot")
    parser.add_argument("--reindex-reports", action="store_true",
                        help="Publish curated major reports without fetching feeds")
    parser.add_argument("--refresh-meetings", action="store_true",
                        help="Refresh only the foreign government meeting section of an existing snapshot")
    args = parser.parse_args()
    config = press_config(json.loads(CONFIG.read_text(encoding="utf-8")), "USA", "media_publishers")
    previous = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else {}
    if previous and previous.get("schema") != SCHEMA:
        parser.exit(1, f"Unexpected schema in {args.output}\n")

    now = datetime.now(timezone.utc)
    if args.refresh_meetings:
        if not previous:
            parser.error("Refreshing meetings requires an existing snapshot")
        headlines = Headlines.load(search_domains(config), now, window_days=7)
        meetings = collect_foreign_meetings(previous, config, now, headlines.reader(fetch))
        write_snapshot(args.output, {**previous, **meetings})
        print(f"Published {len(meetings['foreign_government_meetings'])} foreign government meetings → {args.output}")
        return
    catalog = load_catalog()
    releases = verified_releases()
    reindex = args.reindex_people or args.reindex_executive or args.reindex_reports
    if reindex and not previous:
        parser.error("Reindexing requires an existing snapshot")
    day = now.astimezone(ZoneInfo("America/New_York")).date().isoformat()
    usa, congress, people_config = load_roster_inputs()
    if reindex and not args.refresh_offices:
        rosters, terms = previous.get("office_rosters", {}), previous.get("office_terms", [])
    else:
        rosters, terms = sync_usa_offices(previous, fetch, catalog, day, usa, congress, people_config)
    if reindex and args.refresh_offices:
        previous = {**previous, "office_rosters": rosters, "office_terms": terms}
    active_offices = [row for roster in rosters.values() for row in roster["offices"]]
    directory = build_directory(usa, congress, people_config, day, official=active_offices, catalog=catalog,
                                senate_ended=rosters.get("us_senate", {}).get("status") == "ended")
    try:
        if args.reindex_people or args.reindex_executive:
            payload = with_executive_index(reindex_people(previous, directory), config, catalog, directory, now, releases)
        elif args.reindex_reports:
            payload = previous
        else:
            reader, through = search_reader(config, previous, now)
            payload = refresh(config, previous, now, reader, directory=directory, catalog=catalog, releases=releases,
                              office_rosters=rosters, office_terms=terms)
            payload["search_through"] = through
            payload.update(collect_foreign_meetings(previous, config, now, reader))
        payload = publish_geography(with_major_reports(payload, now))
    except (RuntimeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    write_snapshot(args.output, with_foreign_policy_archive(
        press_snapshot(payload), previous, now, keep_previous_releases=args.reindex_reports))
    if args.reindex_reports:
        print(f"Published {len(payload['major_reports'])} major reports → {args.output}")
        return
    if args.reindex_people or args.reindex_executive:
        print(f"Indexed {len(directory)} people and {len(catalog)} executive institutions in {len(payload['items'])} items → {args.output}")
        return
    attempted = [source for source in payload["sources"] if source["status"] != "verified"]
    print(f"{len(payload['items'])} items from {sum(s['status'] == 'ok' for s in attempted)}"
          f"/{len(attempted)} live sources → {args.output}")


if __name__ == "__main__":
    main()
