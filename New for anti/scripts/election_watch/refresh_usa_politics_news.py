"""Collect public U.S. politics RSS into the country dashboard's static snapshot."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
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

from usa_politics_agencies import treasury_entries
from usa_politics_executive import (
    executive_matcher, federal_register_entries, load_catalog, register_sources, verified_releases,
)
from usa_politics_people import GROUP_LABELS, build_matcher, load_directory, watch_sources
from usa_politics_topics import PEOPLE, TOPIC_LABELS, classify, institutions_for, people_for

ROOT = Path(__file__).resolve().parent
CONFIG = ROOT / "config/usa_politics_news_sources.json"
REPORTS_CONFIG = ROOT / "config/usa_politics_major_reports.json"
SCHEMA = "usa_politics_news_v1"
OUTPUT = ROOT.parents[1] / f"public/data/{SCHEMA}.json"
WINDOW_DAYS = 30
PER_SOURCE_LIMIT = 30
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
    params = {"q": source["query"], "hl": "en-US", "gl": "US", "ceid": "US:en"}
    return "https://news.google.com/rss/search?" + urlencode(params)


def fetch(url):
    request = Request(url, headers={
        "User-Agent": "GlobalTradeDashboard/1.0 (public politics RSS reader)",
        "Accept": "application/rss+xml, application/atom+xml, application/xml, application/json, text/html, text/xml",
    })
    with urlopen(request, timeout=20) as response:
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


def normalize(entry, source, publishers, now, match_people, match_executive):
    title = body_text(entry, "title")
    link = next((node for node in entry.findall("{*}link") if node.get("rel", "alternate") == "alternate"), None)
    if not title or link is None:
        return None
    origin = feed_url(source)
    raw_url = urljoin(origin, (link.get("href") or link.text or "").strip())
    if host(raw_url) != host(origin):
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
    is_search = "query" in source
    domain = host(url)
    if is_search:
        publisher = entry.find("{*}source")
        domain = host(publisher.get("url", "")) if publisher is not None else ""
        if domain not in publishers or not urlsplit(url).path.startswith("/rss/articles/"):
            return None
        publisher_name = (publisher.text or "").strip()
        title = title.removesuffix(" - " + publisher_name).strip()
        publisher_label = publishers[domain]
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
        if utc(publication_date) < now - timedelta(days=WINDOW_DAYS):
            return None
        excerpt = ""
    if published < now - timedelta(days=WINDOW_DAYS):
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
    if group == "agencies":
        attributed = agency_speaker(title, excerpt, content, institutions)
        for person in people:
            if person["id"] == attributed:
                person["match"] = "issuer"
    if group == "media":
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
    if publication_date:
        row["document_date"] = publication_date
    if entry.get("body_state"):
        row["body_state"] = entry.get("body_state")
    return row


def read_source(source, publishers, now, reader, match_people, match_executive):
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
    items = [item for entry in rows if (item := normalize(entry, source, publishers, now, match_people, match_executive))]
    if (source["group"] != "media" and source.get("format") != "federal_register"
            and not items and (not rows or not source.get("allow_empty"))):
        raise ValueError("No recent entries recognized")
    return items


def latest(items):
    return sorted(items, key=lambda row: (row.get("document_date", row["published_at"][:10]),
                                         row["published_at"], row["id"]), reverse=True)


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



def with_executive_index(payload, config, catalog, directory, now, releases=()):
    match = executive_matcher(catalog)
    prior = {row["id"]: row for row in payload["sources"]}
    sources = [dict(status) for status in payload["sources"] if status["id"] != "verified-executive-releases"]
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

    items = {}
    for row in payload["items"]:
        source_ids = [key for key in row["source_ids"] if key != "verified-executive-releases"]
        if not source_ids:
            continue
        scopes = [*row.get("institutions", ())]
        if row["group"] == "white_house":
            scopes.append("eop")
        items[row["id"]] = {**row, "source_ids": source_ids, "institutions": match(row["title"], scopes)}

    release_matches = set()
    verified_scopes = set()
    people = build_matcher(directory)
    for release in releases:
        scopes = [key for key in release["institutions"] if key in catalog]
        if not scopes:
            continue
        url = release["url"]
        source = {
            "id": "verified-executive-releases", "group": "agencies", "url": url,
            "label": "·".join(catalog[key]["label"] for key in scopes),
            "kind": release["kind"], "institutions": scopes,
        }
        entry = ET.Element("item")
        for key, value in {
            "title": release["title"], "link": url, "pubDate": release["date"], "documentDate": release["date"],
            "description": release.get("description") or "",
        }.items():
            ET.SubElement(entry, key).text = value
        row = normalize(entry, source, config["media_publishers"], now, people, match)
        if row is None:
            continue
        if row["id"] in items:
            merge_item(items[row["id"]], row)
        else:
            items[row["id"]] = row
        release_matches.add(row["id"])
        verified_scopes.update(scopes)

    if release_matches:
        sources.append({
            "id": "verified-executive-releases", "label": "부처·백악관 공식 원문",
            "group": "agencies", "status": "verified", "feed_url": None, "last_success_at": None,
            "item_count": len(release_matches), "institutions": sorted(verified_scopes),
        })
    return {
        **payload, "executive_institutions": catalog, "social_accounts": config.get("social_accounts", []),
        "sources": sources, "items": latest(items.values()),
    }


def refresh(config, previous, now, reader=fetch, *, directory=None, catalog=None, releases=()):
    directory = directory or {}
    catalog = catalog or {}
    sources = [*config["sources"], *register_sources(catalog), *watch_sources(directory, config["sources"])]
    match_people = build_matcher(directory)
    match_executive = executive_matcher(catalog)
    if previous:
        previous = reindex_people(previous, directory)

    prior_status = {row["id"]: row for row in previous.get("sources", [])}
    previous_items = previous.get("items", [])
    current_time = now.isoformat()
    deadline = now - timedelta(days=WINDOW_DAYS)
    gathered = {}
    statuses = []

    def collect(source):
        try:
            return read_source(source, config["media_publishers"], now, reader, match_people, match_executive), None
        except (OSError, ET.ParseError, ValueError) as error:
            return [], str(error)

    with ThreadPoolExecutor(max_workers=min(len(sources), 8)) as workers:
        for source, (items, error) in zip(sources, workers.map(collect, sources)):
            source_id = source["id"]
            prior = prior_status.get(source_id, {})
            retained = {
                row["id"]: restore_row(row, source)
                for row in previous_items if source_id in row["source_ids"]
                and (utc(row.get("document_date") or row["published_at"]) or deadline) > deadline
            }
            if source.get("format") == "truth_archive" and not error:
                retained.clear()
            for row in items:
                old = retained.get(row["id"], {})
                if (row.get("body_state") == "title_only" and old.get("body_state") == "verified"
                        and row["title"] == old["title"] and row["published_at"] == old["published_at"]):
                    continue
                retained[row["id"]] = row
            selected = latest(retained.values())[:source.get("limit", PER_SOURCE_LIMIT)]
            status = {
                "id": source_id,
                "label": source["label"],
                "group": source["group"],
                "feed_url": feed_url(source),
                "status": ("stale" if selected else "unavailable") if error else "ok",
                "last_success_at": prior.get("last_success_at") if error else current_time,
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
    }, directory)
    return with_executive_index(payload, config, catalog, directory, now, releases) if catalog else payload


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--reindex-people", action="store_true",
                        help="Match existing headlines with the current public rosters without fetching feeds")
    parser.add_argument("--reindex-executive", action="store_true",
                        help="Publish institution links and verified releases without fetching feeds")
    parser.add_argument("--reindex-reports", action="store_true",
                        help="Publish curated major reports without fetching feeds")
    args = parser.parse_args()
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    previous = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else {}
    if previous and previous.get("schema") != SCHEMA:
        parser.exit(1, f"Unexpected schema in {args.output}\n")

    now = datetime.now(timezone.utc)
    directory = load_directory(now.date().isoformat())
    catalog = load_catalog()
    releases = verified_releases()
    reindex = args.reindex_people or args.reindex_executive or args.reindex_reports
    if reindex and not previous:
        parser.error("Reindexing requires an existing snapshot")
    try:
        if args.reindex_people or args.reindex_executive:
            payload = with_executive_index(reindex_people(previous, directory), config, catalog, directory, now, releases)
        elif args.reindex_reports:
            payload = previous
        else:
            payload = refresh(config, previous, now, directory=directory, catalog=catalog, releases=releases)
        payload = with_major_reports(payload, now)
    except (RuntimeError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    write_snapshot(args.output, payload)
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
