"""Publish French official releases and press coverage with dated office attribution."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import tarfile
from urllib.parse import urlencode, urljoin
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from fra_politics_roster import sync_offices
from gdelt_headlines import SEARCH, search_reader
from politics_media import press_config, press_profiles, press_snapshot, references_fed
from politics_office_terms import expired_office_scopes, independent_reference, is_in_term, office_scopes, person_terms
from refresh_gbr_politics_news import merge_coverage, merge_matches, people_matcher
from refresh_usa_politics_news import WINDOW_DAYS, body_text, clean_url, feed_entries, fetch, host, latest, utc, write_snapshot
from usa_politics_people import words
from usa_politics_topics import RULES, TOPIC_LABELS, classify

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "public/data"
SCHEMA = "fra_politics_news_v1"
PARIS = ZoneInfo("Europe/Paris")
PERSON_GROUPS = {
    "presidency": "대통령", "elysee_staff": "엘리제 수석 참모", "premiership": "총리", "matignon_staff": "마티뇽 수석 참모",
    "ministers": "장관·위임장관", "assembly": "하원 지도부", "senate": "상원 지도부", "parties": "정당 지도부",
}
TOPICS = {**TOPIC_LABELS, "domestic": "프랑스 국내 정치"}
FRENCH_TOPICS = {
    "domestic": r"elysee|matignon|assemblee nationale|senat|gouvernement|ministre|parlement|elections?|motion de censure|deputes?",
    "finance": r"budget(?:aire)?|finances(?: publiques)?|dette|deficit|fiscal\w*|impots?|inflation|economie|croissance|plfss?|securite sociale",
    "security": r"defense|armees|otan|diplomati\w*|affaires etrangeres|ukraine|cessez le feu|terroris\w*|renseignement",
    "trade": r"commerce|industrie|mercosur|douan\w*|export\w*",
    "religion": r"laicite|religion|cultes|eglise|catholi\w*|musulman\w*|antisemitisme",
}
TOPIC_RULES = {key: [*RULES.get(key, ()), re.compile(rf"\b(?:{expr})\b", re.I)] for key, expr in FRENCH_TOPICS.items()}
TOPIC_RULES["finance"].append(re.compile(r"\b(?:ministre des finances|finances publiques|loi de finances)\b", re.I))
INSTITUTION_RULES = {
    "elysee": r"elysee|presidence de la republique",
    "matignon": r"matignon|cabinet du premier ministre",
    "government": r"conseil des ministres|gouvernement francais",
    "assembly": r"assemblee nationale|palais bourbon",
    "senate": r"senat francais|palais du luxembourg|senat",
    "jorf": r"journal officiel|jorf",
    "finance": r"bercy|ministere de l economie|ministere des finances",
    "foreign": r"quai d orsay|ministere des affaires etrangeres",
    "defence": r"ministere des armees",
    "interior": r"ministere de l interieur|place beauvau",
}
PARTY_TERMS = {
    "party_rn": r"rassemblement national", "party_re": r"parti renaissance",
    "party_lfi": r"la france insoumise|LFI", "party_ps": r"parti socialiste",
    "party_lr": r"les republicains", "party_le": r"les ecologistes|europe ecologie les verts",
    "party_modem": r"mouvement democrate|MoDem", "party_hor": r"parti horizons",
    "party_pcf": r"parti communiste francais|PCF", "party_udr": r"union des droites pour la republique|UDR",
    "party_pp": r"place publique", "party_rec": r"parti reconquete|reconquete !",
}
JOURNAL_PATH = re.compile(r'href="(JORFSIMPLE_(\d{8})-\d{6}\.tar\.gz)"')
JORF_TOPIC = re.compile(r"premier ministre|composition du gouvernement|finances|budget|relati(?:f|ve) (?:a|au|aux)|portant application")
SENIOR_APPOINTMENT = re.compile(r"(?:nomination|cessation de fonctions).*(?:presidence de la republique|cabinet du premier ministre)")
FORMER_FRENCH = re.compile(r"\b(?:ancien(?:ne)?|ex|precedent(?:e)?) $", re.I)
FORMER_AFFILIATION = re.compile(
    r"\b(?:ancien(?:ne)?|ex|precedent(?:e)?) (?:\w+ ){0,4}"
    r"(?:president(?:e)?|ministre|directeur|secretaire|chef|conseill(?:er|ere)) (?:de|du|des|a)(?: l| la| le)? $", re.I,
)


def local_day(moment):
    return moment.astimezone(PARIS).date().isoformat()


def directory_from_rosters(rosters):
    directory = {}
    for roster in rosters.values():
        for office in roster["offices"]:
            row = directory.setdefault(office["person_id"], {"name": office["name"], "label": office["label"],
                                        "names": [], "roles": [], "institutions": []})
            if office["name"] not in row["names"]:
                row["names"].append(office["name"])
            row["roles"].append({"group": office["group"], "role": office["role"],
                                 "source_url": office["source_url"], "as_of": roster["checked_at"][:10]})
            row["institutions"] = list(dict.fromkeys([*row["institutions"], *office["institutions"]]))
    return directory


def feed_plan(config, directory):
    yield from config["sources"]
    people = list(directory.values())
    for prefix, label, size, members in (
        ("french-people", "프랑스 현직자 보도", 8, people),
        ("french-floor", "프랑스 양원 지도부 보도", 5,
         [row for row in people if any(role["group"] in {"assembly", "senate"} for role in row["roles"])]),
    ):
        for offset in range(0, len(members), size):
            names = dict.fromkeys(name for person in members[offset:offset + size] for name in person["names"])
            words_query = " OR ".join(f'"{name}"' for name in names)
            yield {"id": f"{prefix}-{offset // size + 1}", "label": label,
                   "query": f"({words_query}) when:30d", "require_people": True}


# Outlets without a perspective entry, under the names already shown on the page.
PUBLISHER_NAMES = {
    "bfmtv.com": "BFM", "ouest-france.fr": "Ouest-France", "lcp.fr": "LCP-Assemblée nationale", "france24.com": "France 24",
    "publicsenat.fr": "Public Sénat", "rfi.fr": "RFI", "la-croix.com": "La Croix", "apnews.com": "AP", "politico.eu": "Politico Europe",
}


def publisher_names():
    return {**PUBLISHER_NAMES, **{domain: row["label"] for domain, row in press_profiles()["FRA"]["outlets"].items()}}


def search_url(query):
    return SEARCH + urlencode({"q": query, "lang": "fr"})


def official_gazette(reader, url, now):
    index = reader(url).decode("utf-8", errors="replace")
    packages = [(name, stamp) for name, stamp in JOURNAL_PATH.findall(index)
                if stamp <= local_day(now).replace("-", "")]
    if not packages:
        raise ValueError("No current DILA gazette archives found")
    records = {}
    last_error = None
    read_archives = 0
    for filename, _ in sorted(set(packages), reverse=True)[:5]:
        try:
            entries = parse_gazette_archive(reader(urljoin(url, filename)), now)
        except (OSError, ValueError, ET.ParseError, tarfile.TarError) as error:
            last_error = error
            print(f"DILA archive {filename}: {error}")
            continue
        read_archives += 1
        records.update(entries)
    if not read_archives:
        raise ValueError(f"No DILA increment could be read: {last_error}")
    return list(records.values())


def parse_gazette_archive(raw, now):
    records = {}
    with tarfile.open(fileobj=BytesIO(raw), mode="r|gz") as batch:
        for entry in batch:
            if not entry.isfile() or not re.search(r"(?:^|/)JORFTEXT\d+\.xml$", entry.name) or entry.size > 2_000_000:
                continue
            with batch.extractfile(entry) as handle:
                root = ET.parse(handle).getroot()
            key = root.findtext(".//ID")
            title = root.findtext(".//TITREFULL") or root.findtext(".//TITRE")
            published = utc(root.findtext(".//DATE_PUBLI"))
            nature = root.findtext(".//NATURE")
            if (not key or not re.fullmatch(r"JORFTEXT\d+", key) or not title or not published
                    or not now - timedelta(days=WINDOW_DAYS) <= published <= now):
                continue
            normalized = words(title)
            senior_appointment = SENIOR_APPOINTMENT.search(normalized)
            if nature not in {"LOI", "ORDONNANCE"} and not (
                nature == "DECRET" and JORF_TOPIC.search(normalized) or nature == "ARRETE" and senior_appointment
            ):
                continue
            kind = "nomination" if "nomination" in normalized else "presidential_action"
            excerpt = [root.findtext("MINISTERE", ""), " ".join(root.find("NOTICE").itertext()) if root.find("NOTICE") is not None else ""]
            structure = root.find("STRUCT")
            if senior_appointment and structure is not None:
                excerpt.append(" ".join(structure.itertext())[:2400])
            records[key] = (title, f"https://www.legifrance.gouv.fr/jorf/id/{key}", published, " ".join(excerpt), None, kind)
    return records


def feed_records(reader, source, url, now, publishers):
    names = publisher_names()
    for entry in feed_entries(reader(url)):
        title = body_text(entry, "title")
        link = entry.find("{*}link")
        published = utc(entry.findtext("{*}pubDate") or entry.findtext("{*}published") or entry.findtext("{*}updated"))
        if not title or link is None or not published or not now - timedelta(days=WINDOW_DAYS) <= published <= now + timedelta(hours=1):
            continue
        raw_url = urljoin(url, link.get("href") or link.text or "")
        if not source.get("query") and host(raw_url) == host(url) and raw_url.startswith("http://"):
            raw_url = "https://" + raw_url.removeprefix("http://")
        article_url = clean_url(raw_url)
        if not article_url or (not source.get("query") and host(article_url) != host(url)):
            continue
        domain = host(article_url)
        publisher, excerpt = source["label"], body_text(entry, "description") or body_text(entry, "summary")
        if source.get("query"):
            attribution = entry.find("{*}source")
            domain = host(attribution.get("url", "")) if attribution is not None else ""
            if (domain not in publishers or domain not in source.get("allowed_publishers", publishers)
                    or not f".{host(article_url)}".endswith("." + domain)):
                continue
            publisher = names.get(domain, domain)
            # "… | LCP - Assemblée nationale" is the same name as "LCP-Assemblée nationale".
            label = re.escape(publisher).replace(r"\-", r"\s*-\s*")
            title = re.sub(rf"\s+[-–—|]\s+{label}(?:\.fr)?$", "", title, flags=re.I)
            excerpt = ""
        kind = source.get("kind", "statement" if not source.get("query") else "news")
        if source.get("query") and re.match(r"^(?:[«“]\s*)?(?:tribune|éditorial|chronique|opinion)\b", title, re.I):
            kind = "opinion"
        yield title, article_url, published, excerpt, publisher, kind, domain


def normalize(record, source, match, affiliations, previous=None):
    title, url, published, excerpt, publisher, kind, *origin = record
    is_fed = references_fed(f"{title} {excerpt}")
    if source.get("requires_fed") and not is_fed:
        return None
    day = local_day(published)
    found = merge_matches((previous or {}).get("people", ()), match(title, excerpt, published.isoformat()))
    day_people = [person for person in found if person["id"] not in affiliations
                  or any(is_in_term(term, day) for term in affiliations[person["id"]])]
    scopes = [source["institution"]] if source.get("institution") else []
    finished = expired_office_scopes(found, affiliations, day)
    normalized = words(title)
    for key, terms in {**INSTITUTION_RULES, **PARTY_TERMS}.items():
        rule = re.compile(rf"\b(?:{terms})\b", re.I)
        mentions = [hit for hit in rule.finditer(normalized)
                    if not FORMER_AFFILIATION.search(normalized[:hit.start()])]
        if mentions and (key not in finished or independent_reference(rule, normalized)):
            scopes.append(key)
    scopes.extend(office_scopes(day_people, affiliations, day))
    if is_fed:
        scopes.append("federal_reserve")
    if source.get("require_people") and not day_people:
        return None
    if source.get("query") and not (day_people or scopes):
        return None
    if {"assembly", "senate"}.intersection(scopes):
        scopes.append("parliament")
    if {"elysee", "matignon", "finance", "foreign", "defence", "interior"}.intersection(scopes):
        scopes.append("government")
    if any(key.startswith("party_") for key in scopes):
        scopes.append("party_leadership")
    stream = source.get("stream", "news" if source.get("query") else "policy")
    identifier = f"{words(title)}/{publisher}/{day}" if stream == "news" else url
    return {
        "id": sha256(identifier.encode()).hexdigest()[:20], "title": title, "url": url,
        "published_at": published.isoformat(), "publisher": publisher or source["label"], "source_ids": [source["id"]],
        "stream": stream, "kind": kind, "group": "media" if stream == "news" else (
            "congress" if source.get("institution") in {"assembly", "senate"} else "agencies"),
        "institutions": list(dict.fromkeys(scopes)), "topics": previous["topics"] if previous else
        classify(normalized, words(excerpt), rules_by_topic=TOPIC_RULES),
        "people": day_people,
        **({"publisher_domain": origin[0]} if stream == "news" and origin else {}),
    }


def refresh(config, personnel, previous, now, reader=fetch, *, reference=None):
    rosters, terms = sync_offices(personnel, previous, local_day(now), reader)
    directory = directory_from_rosters(rosters)
    affiliations = person_terms(terms)
    former = {row["person_id"]: {"names": [row["name"]]} for row in terms if row.get("until") and row["person_id"] not in directory}
    match = people_matcher({**former, **directory}, terms, local_timezone=PARIS, former_role=FORMER_FRENCH)
    sources = list(feed_plan(config, directory))
    publishers = set(config["publishers"])
    cutoff = now - timedelta(days=WINDOW_DAYS)
    old_sources = {row["id"]: row for row in previous.get("sources", [])}

    def collect(source):
        request_url = search_url(source["query"]) if source.get("query") else source["url"]
        try:
            rows = (official_gazette(reader, request_url, now) if source.get("format") == "jorf"
                    else feed_records(reader, source, request_url, now, publishers))
            return request_url, [item for record in rows if (item := normalize(record, source, match, affiliations))], None
        except (OSError, ValueError, ET.ParseError, tarfile.TarError) as error:
            print(f"{source['id']}: {error}")
            return request_url, [], str(error)

    statuses = []
    gathered = {}
    with ThreadPoolExecutor(max_workers=6) as executor:
        for source, (url, items, error) in zip(sources, executor.map(collect, sources)):
            key = source["id"]
            retained = {}
            for old in previous.get("items", []) + previous.get("major_reports", []):
                if key in old["source_ids"] and (published := utc(old["published_at"])) and published >= cutoff:
                    # Tag saved rows again so a departure also corrects previously gathered headlines.
                    record = (old["title"], old["url"], published, "", old["publisher"], old["kind"], old.get("publisher_domain"))
                    if updated := normalize(record, source, match, affiliations, old):
                        retained[updated["id"]] = updated
            for row in items:
                retained[row["id"]] = row
            selected = latest(retained.values())[:45]
            statuses.append({"id": key, "label": source["label"], "feed_url": url, "group": "media" if source.get("query") else "agencies",
                             "status": "ok" if not error else "stale" if selected else "unavailable",
                             "item_count": len(selected), "last_success_at": now.isoformat() if not error else
                             old_sources.get(key, {}).get("last_success_at"), "institutions": [
                                 source.get("institution") or source["requires_institution"]
                             ] if source.get("institution") or source.get("requires_institution") else []})
            for row in selected:
                if row["id"] in gathered:
                    merge_coverage(gathered[row["id"]], row)
                else:
                    gathered[row["id"]] = row
    if not any(status["status"] == "ok" for status in statuses):
        raise RuntimeError("All France sources failed. The previous snapshot was preserved.")
    verified_source = {"id": "matignon-verified", "label": "마티뇽 · 정부 공식 원문", "institution": "matignon"}
    verified_count = 0
    for item in config.get("verified_official", []):
        published = utc(item["date"])
        if not published or not cutoff <= published <= now:
            continue
        entry = (item["title"], item["url"], published, item["evidence"], verified_source["label"], "briefing")
        row = normalize(entry, verified_source, match, affiliations)
        if row["id"] in gathered:
            merge_coverage(gathered[row["id"]], row)
        else:
            gathered[row["id"]] = row
        verified_count += 1
    if verified_count:
        statuses.append({**verified_source, "group": "agencies", "status": "verified",
                         "feed_url": None, "item_count": verified_count, "institutions": ["matignon"]})
    institutions = dict(config["institutions"])
    older_input = personnel["as_of"] < previous.get("personnel_input", {}).get("as_of", "")
    if older_input:
        institutions.update(previous.get("executive_institutions", {}))
    for key, entry in (() if older_input else personnel["orientation"].items()):
        if isinstance(entry, dict) and "people" in entry:
            code = re.search(r"\(([A-Za-z]+)\)", key)
            party = f"party_{code[1].lower() if code else '-'.join(words(entry['party']).split())}"
            institutions[party] = {"label": key.split(" · ")[0], "official_url": entry.get("source_url")}
    # A Google row saved earlier gives way to the same headline from the publisher's own address.
    direct = {(words(row["title"]), row.get("publisher_domain")) for row in gathered.values() if host(row["url"]) != "news.google.com"}
    rows = latest(row for row in gathered.values() if host(row["url"]) != "news.google.com"
                  or (words(row["title"]), row.get("publisher_domain")) not in direct)
    provenance = previous.get("personnel_input", {})
    if reference or personnel["as_of"] > provenance.get("as_of", ""):
        provenance = {"as_of": personnel["as_of"], "ref": reference}
    return {
        "schema": SCHEMA, "country": "FRA", "updated_at": now.isoformat(), "window_days": WINDOW_DAYS,
        "sources": statuses, "items": [row for row in rows if row["stream"] != "reports"],
        "major_reports": [row for row in rows if row["stream"] == "reports"],
        "topic_labels": TOPICS, "executive_institutions": institutions,
        "person_groups": PERSON_GROUPS, "people_directory": directory,
        "person_labels": {**{row["person_id"]: row["label"] for row in terms},
                          **{key: row["label"] for key, row in directory.items()}},
        "office_rosters": rosters, "office_terms": terms, "personnel_input": provenance,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--personnel", type=Path, default=DATA / "personnel/FRA.json")
    parser.add_argument("--personnel-ref")
    parser.add_argument("--output", type=Path, default=DATA / f"{SCHEMA}.json")
    args = parser.parse_args()
    config = press_config(json.loads((ROOT / "config/fra_politics_sources.json").read_text(encoding="utf-8")),
                          "FRA", "publishers")
    personnel = json.loads(args.personnel.read_text(encoding="utf-8"))
    previous = json.loads(args.output.read_text(encoding="utf-8")) if args.output.exists() else {}
    if personnel.get("schema") != "fra_personnel_v1" or personnel.get("country") != "FRA":
        parser.error("Unexpected France personnel schema")
    if "government" not in personnel and not previous.get("office_rosters"):
        parser.error("France briefing requires the expanded personnel file from PR #1269 for its first run")
    try:
        now = datetime.now(timezone.utc)
        reader, through = search_reader(set(config["publishers"]), previous, now, fetch, window_days=7)
        data = refresh(config, personnel, previous, now, reader, reference=args.personnel_ref)
        data["search_through"] = through
    except RuntimeError as error:
        parser.exit(1, f"{error}\n")
    write_snapshot(args.output, press_snapshot(data))
    print(f"France: {len(data['items'])} items, {len(data['major_reports'])} reports, {len(data['people_directory'])} people")


if __name__ == "__main__":
    main()
