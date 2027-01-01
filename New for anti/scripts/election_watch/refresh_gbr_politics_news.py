"""Build the UK political briefing from public government, Parliament, and press sources."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from gbr_politics_roster import NATIONAL_SECURITY_OFFICE, load_uk_offices
from gdelt_headlines import SEARCH, search_reader
from politics_article_crawl import ArticleCrawler
from politics_media import press_config, press_snapshot, references_fed
from politics_office_terms import expired_office_scopes, has_current_title, independent_reference, is_in_term, office_scopes, person_terms, reconcile_terms
from refresh_usa_politics_news import (
    WINDOW_DAYS, body_text, clean_url, document_kind, feed_entries,
    fetch, host, latest, merge_item, utc, write_snapshot,
)
from usa_politics_people import name_key, words
from usa_politics_topics import RULES, TOPIC_LABELS, classify

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "public/data"
SCHEMA = "gbr_politics_news_v1"
OUTPUT = DATA / f"{SCHEMA}.json"
CONFIG = ROOT / "config/gbr_politics_sources.json"
GROUPS = {
    "executive": "총리실", "cabinet": "장관·내각급", "advisors": "수석·안보보좌진",
    "commons": "하원 지도부", "lords": "상원 지도부", "parties": "주요 정당 당직자",
    "shadow": "공식 야당 그림자 내각",
    "central_bank": "영란은행·MPC",
}
TOPICS = {**TOPIC_LABELS, "domestic": "영국 국내 정치"}
UK_RULES = {
    **RULES,
    "domestic": [re.compile(
        r"\b(?:downing street|westminster|house of commons|house of lords|commons speaker|"
        r"general election|by.?election|labour party|conservatives|shadow cabinet|"
        r"home office|parliament|devolution|immigration|nhs|public services?|housing|"
        r"public inquiry|planning reform)\b", re.I
    )],
    "security": [*RULES["security"], re.compile(r"\b(?:mediat\w*|peace talks|de-?escalation|defence)\b", re.I)],
    "finance": [*RULES["finance"], re.compile(r"\b(?:bank of england|chancellor|public finances|obr|budget)\b", re.I)],
}
INSTITUTION_TERMS = {
    "government": r"No\.?\s*10|Downing Street|UK prime minister|British prime minister",
    "cabinet_office": r"Cabinet Office",
    "national_security": r"(?:UK(?:['’]s)?|British|Britain(?:['’]s)?) national security advis[eo]r",
    "treasury": r"HM Treasury|Chancellor of the Exchequer",
    "foreign_office": r"Foreign Office|FCDO|British foreign secretary|UK foreign secretary",
    "defence": r"Ministry of Defence|British defence secretary|UK defence secretary",
    "home_office": r"Home Office|British home secretary|UK home secretary",
    "commons": r"House of Commons|Commons speaker",
    "lords": r"House of Lords|Lord Speaker",
    "parliament": r"UK Parliament|British Parliament",
    "obr": r"Office for Budget Responsibility|OBR",
    "bank_of_england": r"Bank of England",
    "shadow_cabinet": r"Shadow Cabinet",
}
INSTITUTION_RULES = {key: re.compile(rf"\b(?:{terms})\b", re.I) for key, terms in INSTITUTION_TERMS.items()}
GOVERNMENT = {"cabinet_office", "national_security", "treasury", "foreign_office", "defence", "home_office"}
FORMER_ROLE = re.compile(r"\b(?:former|previous|then|retired|ex) $")
AMBIGUOUS_NAMES = {
    "alan-taylor": re.compile(r"\b(?:bank of england|mpc|monetary policy committee|rate setter)\b"),
    "angela-smith": re.compile(r"\b(?:lords|baroness|basildon)\b"),
}
EVIDENCE_RANK = {"verified": 0, "rss": 1, "article": 2, "headline": 3}


def match_rank(person):
    return person["match"] == "mention", EVIDENCE_RANK.get(person.get("basis"), -1)


def merge_matches(*groups):
    results = {}
    for group in groups:
        for person in group:
            current = results.get(person["id"])
            if current is None or match_rank(person) > match_rank(current):
                results[person["id"]] = person
    return list(results.values())


def merge_coverage(existing, row):
    matches = merge_matches(existing["people"], row["people"])
    merge_item(existing, row)
    existing["people"] = matches
    if host(existing["url"]) == "news.google.com" and host(row["url"]) != "news.google.com":
        existing["url"] = row["url"]


def institution_scopes(scopes):
    merged = list(dict.fromkeys(scopes))
    if GOVERNMENT.intersection(merged) and "government" not in merged:
        merged.append("government")
    if {"commons", "lords"}.intersection(merged) and "parliament" not in merged:
        merged.append("parliament")
    return merged


def uk_office_terms(previous, rosters, directory, today, fallback_people=()):
    ids = {name_key(name): key for key, person in directory.items() for name in person["names"]}
    observed = {
        f"uk_{group}": {**roster, "complete": True, "offices": [
            {**seat, "office_id": str(seat["id"]), "person_id": ids.get(name_key(seat["name"]), name_key(seat["name"]))}
            for seat in roster["offices"]
        ]}
        for group, roster in rosters.items()
    }
    history = list(previous)
    if not any(row["office_id"] == NATIONAL_SECURITY_OFFICE for row in history):
        for person in fallback_people:
            if person.get("office_id") == NATIONAL_SECURITY_OFFICE:
                history.append({
                    "source": "uk_security_adviser", "office_id": NATIONAL_SECURITY_OFFICE,
                    "person_id": name_key(person["name"]), "name": person["name"], "since": person.get("since"),
                    "institutions": ["national_security", "cabinet_office", "government"], "baseline": True,
                    "title_pattern": person.get("title_pattern"),
                })
    return reconcile_terms(history, observed, today)


def apply_uk_offices(row, directory, affiliations):
    if row["stream"] != "news" or not affiliations:
        return row
    day = utc(row["published_at"]).astimezone(ZoneInfo("Europe/London")).date().isoformat()
    people = [
        person for person in row["people"]
        if person["id"] not in affiliations or person["id"] in directory
        or any(is_in_term(seat, day) for seat in affiliations[person["id"]])
    ]
    ended = expired_office_scopes(row["people"], affiliations, day)
    scopes = [
        key for key, rule in INSTITUTION_RULES.items() if has_current_title(rule, row["title"])
        and (key not in ended or independent_reference(rule, row["title"]))
    ]
    scopes.extend(office_scopes(people, affiliations, day))
    if "federal_reserve" in row.get("institutions", ()) or references_fed(row["title"]):
        scopes.append("federal_reserve")
    for person in people:
        key = person["id"]
        official_scopes = {scope for seat in affiliations.get(key, ()) for scope in seat["institutions"]}
        scopes.extend(scope for scope in directory.get(key, {}).get("institutions", ()) if scope not in official_scopes)
    return {**row, "people": people, "institutions": institution_scopes(scopes)}


def build_directory(country, config, office_rosters=None):
    office_rosters = office_rosters or {}
    executive = country["executive_live"]
    institutions = config["institutions"]
    portfolios = {role: key for key, row in institutions.items() for role in row.get("cabinet_roles", [])}
    directory = {}
    fallback_fields = [] if office_rosters.get("government", {}).get("offices") else (
        ("core", "executive"), ("cabinet", "cabinet"),
    )
    for field, group in fallback_fields:
        for row in executive[field]:
            role = row.get("portfolio_ko") or row["office_ko"]
            name = row["name_en"]
            directory[name_key(name)] = {
                "name": name, "names": [name], "label": row.get("name_ko") or name,
                "institutions": [portfolios.get(role, "government")],
                "roles": [{"group": group if role == "총리" else "cabinet", "role": role,
                           "source_url": row.get("official_url")}],
            }
    central_bank = config["central_bank"]
    bank_members = [{
        "name": name, "role": role, "group": "central_bank", "institution": "bank_of_england",
        "source_url": central_bank["source_url"], "as_of": central_bank["as_of"],
        **({"title_pattern": "(?:bank of england governor|governor of the bank of england)", "since": "2020-03-16"}
           if name == "Andrew Bailey" else {}),
    } for name, role in central_bank["members"]]
    covered = {office["id"] for roster in office_rosters.values() for office in roster["offices"]}
    for entry in [*config["people"], *bank_members]:
        name = entry["name"]
        key = name_key(name)
        row = directory.setdefault(key, {"name": name, "label": name, "roles": [], "institutions": []})
        row["names"] = list(dict.fromkeys([*row.get("names", []), name, *entry.get("aliases", [])]))
        row["label"] = entry.get("label", row["label"])
        if entry.get("office_id") in covered:
            continue
        if entry.get("title_pattern") and (fallback_fields or entry.get("group") in {"advisors", "central_bank"}):
            row["title_rules"] = [(entry["title_pattern"], entry.get("since"))]
        if "role" in entry:
            row["roles"].append({k: entry.get(k) for k in ("group", "role", "source_url", "as_of")})
            row["institutions"] = list(dict.fromkeys([*row["institutions"], entry["institution"]]))
            if entry["group"] == "parties" and "party_leadership" not in row["institutions"]:
                row["institutions"].append("party_leadership")

    aliases = {name_key(name): key for key, person in directory.items() for name in person["names"]}
    for roster in office_rosters.values():
        for office in roster["offices"]:
            name = office["name"]
            key = aliases.get(name_key(name), name_key(name))
            person = directory.setdefault(key, {"name": name, "label": name, "names": [], "roles": [], "institutions": []})
            person["names"] = list(dict.fromkeys([*person["names"], name]))
            person["institutions"] = list(dict.fromkeys([*person["institutions"], *office["institutions"]]))
            person["roles"].extend({
                "group": group, "role": office["role"], "source_url": office["source_url"],
                "as_of": roster["checked_at"][:10],
            } for group in office["groups"])
            person.setdefault("title_rules", []).append((office["title_pattern"], office["since"]))
    return {key: person for key, person in directory.items() if person["roles"]}


def people_matcher(directory, office_terms=(), *, local_timezone=ZoneInfo("Europe/London"), former_role=FORMER_ROLE):
    timed_roles = defaultdict(list)
    for seat in office_terms:
        pattern = seat.get("title_pattern")
        if pattern:
            timed_roles[seat["person_id"]].append((pattern, seat.get("since"), seat.get("until")))

    def rules_for(key, row):
        dated = timed_roles[key]
        tracked = {pattern for pattern, _, _ in dated}
        undated = [(pattern, since, None) for pattern, since in row.get("title_rules", []) if pattern not in tracked]
        return [(re.compile(r"\b(?:" + pattern + r")\b"), since, until) for pattern, since, until in [*dated, *undated]]

    patterns = [
        (key, re.compile(r"\b(?:" + "|".join(sorted(
             {re.escape(words(name)) for name in row["names"]} |
             {re.escape(name_key(name).replace("-", " ")) for name in row["names"]}
         )) + r")\b"), rules_for(key, row))
        for key, row in directory.items()
    ]

    def match(title, excerpt, published, *, paragraphs=(), basis="rss"):
        texts = [("headline", words(title)), (basis, words(excerpt))]
        texts.extend(("article", words(paragraph)) for paragraph in paragraphs)
        names_found = {}
        roles_found = defaultdict(dict)
        expired_titles = defaultdict(set)
        day = utc(published).astimezone(local_timezone).date().isoformat()
        for key, names, roles in patterns:
            scope = AMBIGUOUS_NAMES.get(key)
            for channel, text in texts:
                named = names.search(text)
                if named and (not scope or scope.search(text)):
                    names_found[key] = {"id": key, "match": "mention", "basis": channel, "term": named[0]}
                    break
            for role, since, until in roles:
                if until and day >= until:
                    expired_titles[role.pattern].add(key)
                    continue
                if since and day < since:
                    continue
                for channel, text in texts:
                    for hit in role.finditer(text):
                        if not former_role.search(text[:hit.start()]):
                            roles_found[hit[0]].setdefault(
                                (key, role.pattern), {"id": key, "match": "role", "basis": channel, "term": hit[0]},
                            )
        unambiguous = []
        for candidates in roles_found.values():
            plausible = {key: record for (key, pattern), record in candidates.items()
                         if not expired_titles[pattern].intersection(names_found)}
            if len(plausible) == 1:
                unambiguous.extend(plausible.values())
        return merge_matches(names_found.values(), unambiguous)

    return match


def source_plan(config, directory):
    for source in config["sources"]:
        groups = source.get("watch_groups")
        if not groups:
            yield {
                **source, "request_url": search_url(source["query"]) if "query" in source else source["url"],
            }
            continue
        people = [row for row in directory.values() if any(role["group"] in groups for role in row["roles"])]
        for offset in range(0, len(people), 6):
            names = dict.fromkeys(name for row in people[offset:offset + 6] for name in row["names"])
            query = " OR ".join(f'"{name}"' for name in names)
            yield {**source, "id": f"{source['id']}-{offset // 6 + 1}",
                   "request_url": search_url(f"({query}) when:30d"), "search": True}


def search_url(query):
    return SEARCH + urlencode({"q": query, "lang": "en"})


def make_row(title, url, published, source, directory, match, excerpt="", publisher=None, kind=None, *, basis="rss"):
    people = match(title, excerpt, published.isoformat(), basis=basis)
    institution = source.get("institution")
    scopes = [institution] if institution else []
    scopes.extend(key for key, rule in INSTITUTION_RULES.items() if rule.search(title))
    scopes.extend(key for person in people for key in directory.get(person["id"], {}).get("institutions", ()))
    stream = "news" if source.get("media") else "policy"
    kind = kind or source.get("kind", "news" if stream == "news" else "agency_release")
    publisher = publisher or source["label"]
    key = f"{publisher}/{published.date()}/{words(title)}" if stream == "news" else url
    return {
        "id": sha256(key.encode()).hexdigest()[:20], "title": title, "url": url,
        "published_at": published.isoformat(), "publisher": publisher, "source_ids": [source["id"]],
        "stream": stream, "kind": kind, "group": "media" if stream == "news" else (
            "congress" if institution in {"parliament", "commons", "lords"} else "agencies"
        ),
        "institutions": institution_scopes(scopes), "topics": classify(title, excerpt, rules_by_topic=UK_RULES),
        "people": people,
    }


def parse_source(source, reader, now, publishers, directory, match, crawler=None):
    origin = source["request_url"]
    entries = feed_entries(reader(origin))
    deadline = now - timedelta(days=WINDOW_DAYS)
    items = []
    for entry in entries:
        title = body_text(entry, "title")
        link = next((link for link in entry.findall("{*}link") if link.get("rel", "alternate") == "alternate"), None)
        moment = utc(entry.findtext("{*}published") or entry.findtext("{*}pubDate") or entry.findtext("{*}updated"))
        if not title or link is None or not moment or not deadline <= moment <= now + timedelta(hours=1):
            continue
        url = clean_url((link.get("href") or link.text or "").strip())
        if not url:
            continue
        publisher = None
        domain = host(url)
        excerpt = body_text(entry, "description") or body_text(entry, "summary")
        is_search = source.get("search") or "query" in source
        if is_search:
            origin_label = entry.find("{*}source")
            domain = host(origin_label.get("url", "")) if origin_label is not None else ""
            publisher = publishers.get(domain)
            if (not publisher or domain not in source.get("allowed_publishers", publishers)
                    or not f".{host(url)}".endswith("." + domain)):
                continue
            title = re.sub(rf"\s+[-–—|]\s+(?:The )?{re.escape(publisher.removeprefix('The '))}$", "", title, flags=re.I)
            excerpt = ""
        elif host(url) not in source.get("hosts", [host(origin)]):
            continue
        if source.get("institution") == "bank_of_england":
            excerpt = f"Bank of England. {excerpt}"
        is_fed = references_fed(f"{title} {excerpt}")
        if source.get("requires_fed") and not is_fed:
            continue
        kind = document_kind(entry, {"group": "media", "kind": "news"}, title) if source.get("media") else None
        item = make_row(title, url, moment, source, directory, match, excerpt, publisher, kind)
        if source.get("media"):
            item["publisher_domain"] = domain
            if is_fed and "federal_reserve" not in item["institutions"]:
                item["institutions"].append("federal_reserve")
        if not source.get("require_match") or item["people"] or (crawler and not is_search and crawler.eligible(url)):
            items.append(item)
    return items


def verified_news(config, now, directory, match):
    for document in config["verified_news"]:
        published = utc(document["date"])
        url = clean_url(document["url"])
        if not url or not published or not now - timedelta(days=WINDOW_DAYS) <= published <= now:
            continue
        source = {"id": "uk-verified-news", "label": document["publisher"], "media": True, "require_match": True}
        item = make_row(document["title"], url, published, source, directory, match, document["evidence"], basis="verified")
        if item["people"]:
            item["document_date"] = document["date"][:10]
            yield item


def connect_articles(rows, crawler, match, directory):
    by_url = defaultdict(list)
    for row in rows:
        if crawler.eligible(row["url"]):
            by_url[row["url"]].append(row)
    batches = sorted(by_url.items(), key=lambda pair: (
        any("uk-verified-news" in row["source_ids"] for row in pair[1]),
        max(row["published_at"] for row in pair[1]),
    ), reverse=True)
    for url, copies in batches:
        paragraphs = crawler.read(url)
        if not paragraphs:
            continue
        for row in copies:
            found = match(row["title"], "", row["published_at"], paragraphs=paragraphs)
            row["people"] = merge_matches(row["people"], found)
            row["institutions"] = institution_scopes([
                *row["institutions"], *(key for person in row["people"]
                                        for key in directory.get(person["id"], {}).get("institutions", ())),
            ])
            if row["topics"][0]["topic"] == "unclassified":
                row["topics"] = classify(row["title"], " ".join(paragraphs[:4]), rules_by_topic=UK_RULES)


def major_reports(config, now):
    for doc in config["reports"]:
        if doc["date"] > now.date().isoformat():
            continue
        yield {
            **{k: doc[k] for k in ("id", "title", "title_ko", "publisher", "url")},
            "stream": "reports", "kind": "official_report",
            "published_at": doc["date"], "document_date": doc["date"],
            "institutions": institution_scopes([doc["institution"]]),
            "topics": [{"topic": doc["topic"], "evidence": []}], "people": [],
        }


def refresh(config, directory, previous, now, reader=fetch, *, office_rosters=None, crawler=None, office_terms=()):
    planned = list(source_plan(config, directory))
    former_holders = {seat["person_id"]: {"names": [seat["name"]]} for seat in office_terms
                      if seat.get("until") and seat["person_id"] not in directory}
    match = people_matcher({**former_holders, **directory}, office_terms)
    old_sources = {row["id"]: row for row in previous.get("sources", [])}
    affiliations = person_terms(office_terms)
    old_items = previous.get("items", [])
    gathered = {}
    statuses = []
    cutoff = now - timedelta(days=WINDOW_DAYS)

    def collect(source):
        try:
            return parse_source(source, reader, now, config["publisher_hosts"], directory, match, crawler), None
        except (OSError, ValueError, ET.ParseError) as error:
            return [], str(error)

    with ThreadPoolExecutor(max_workers=6) as executor:
        results = list(executor.map(collect, planned))
    if not any(error is None for _, error in results):
        raise RuntimeError("All UK politics feeds failed. The existing snapshot was preserved.")
    verified = list(verified_news(config, now, directory, match))
    if crawler:
        connect_articles([*verified, *(row for rows, _ in results for row in rows)], crawler, match, directory)
    for source, (items, error) in zip(planned, results):
        source_id = source["id"]
        retained = {
            row["id"]: {**row, "source_ids": [source_id]}
            for row in old_items if source_id in row["source_ids"] and (utc(row["published_at"]) or cutoff) > cutoff
        }
        for row in items:
            previous_row = retained.get(row["id"])
            if previous_row:
                merge_coverage(row, previous_row)
            retained[row["id"]] = row
        selected = latest(row for row in retained.values() if row["people"] or not source.get("require_match"))[:30]
        statuses.append({
            "id": source_id, "label": source["label"], "stream": "news" if source.get("media") else "policy",
            "feed_url": source["request_url"], "item_count": len(selected),
            "institutions": institution_scopes([source.get("institution") or source["requires_institution"]])
            if source.get("institution") or source.get("requires_institution") else [],
            "status": ("stale" if selected else "unavailable") if error else "ok",
            "last_success_at": old_sources.get(source_id, {}).get("last_success_at") if error else now.isoformat(),
        })
        if error:
            print(f"{source_id}: {error}")
        for row in selected:
            if row["id"] in gathered:
                merge_coverage(gathered[row["id"]], row)
            else:
                gathered[row["id"]] = row
    if verified:
        verified_ids = {row["id"] for row in verified}
        prior_verified = {row["id"]: row for row in old_items if row["id"] in verified_ids}
        statuses.append({
            "id": "uk-verified-news", "label": "원문 확인 보도", "stream": "news",
            "status": "verified", "item_count": len(verified), "last_success_at": None,
        })
        for row in verified:
            prior = prior_verified.get(row["id"])
            if prior and prior["url"] == row["url"]:
                merge_coverage(row, prior)
            if row["id"] in gathered:
                merge_coverage(row, gathered[row["id"]])
            gathered[row["id"]] = row
    return {
        "schema": SCHEMA, "country": "GBR", "window_days": WINDOW_DAYS, "updated_at": now.isoformat(),
        "sources": statuses, "items": latest(apply_uk_offices(row, directory, affiliations) for row in gathered.values()),
        "major_reports": latest(major_reports(config, now)),
        "topic_labels": TOPICS, "executive_institutions": config["institutions"],
        "person_labels": {key: row["label"] for key, row in directory.items()},
        "person_groups": GROUPS, "people_directory": directory,
        "office_rosters": office_rosters or {},
        "office_terms": list(office_terms),
        "article_crawl": dict(crawler.stats) if crawler else {},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    config = press_config(json.loads(CONFIG.read_text(encoding="utf-8")), "GBR", "publisher_hosts")
    countries = json.loads((DATA / "elections_board_v1.json").read_text(encoding="utf-8"))["countries"]
    previous = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else {}
    if previous and previous.get("schema") != SCHEMA:
        parser.error("Unexpected UK briefing snapshot schema")
    now = datetime.now(timezone.utc)
    office_rosters = load_uk_offices(previous.get("office_rosters", {}), now, fetch)
    directory = build_directory(next(row for row in countries if row["iso3"] == "GBR"), config, office_rosters)
    terms = uk_office_terms(previous.get("office_terms", []), office_rosters, directory,
                            now.astimezone(ZoneInfo("Europe/London")).date().isoformat(), config["people"])
    try:
        crawler = ArticleCrawler(config["article_crawl_hosts"])
        # The first run reads a week, enough to swap Google links for the publishers' own.
        reader, through = search_reader(set(config["publisher_hosts"]), previous, now, fetch, window_days=7)
        payload = refresh(config, directory, previous, now, reader, office_rosters=office_rosters,
                          crawler=crawler, office_terms=terms)
        payload["search_through"] = through
    except RuntimeError as error:
        parser.exit(1, f"{error}\n")
    write_snapshot(args.output, press_snapshot(payload))
    print(f"{len(payload['items'])} recent items and {len(payload['major_reports'])} reports → {args.output}")


if __name__ == "__main__":
    main()
