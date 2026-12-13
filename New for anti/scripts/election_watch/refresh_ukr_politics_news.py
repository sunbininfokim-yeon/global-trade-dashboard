"""Publish Ukraine's public defence, intelligence, and senior political briefing."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urljoin, urlsplit
from xml.etree.ElementTree import ParseError
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from politics_office_terms import has_current_title, is_in_term, person_terms, reconcile_terms
from refresh_usa_politics_news import WINDOW_DAYS, body_text, clean_url, feed_entries, fetch, host, latest, utc, write_snapshot
from ukr_politics_appointments import collect_appointments

ROOT = Path(__file__).resolve().parent
SCHEMA = "ukr_politics_news_v1"
OUTPUT = ROOT.parents[1] / f"public/data/{SCHEMA}.json"
KYIV = ZoneInfo("Europe/Kyiv")
ERRORS = (OSError, ValueError, ParseError)
PARENTS = {
    "mod": ("defence",), "afu": ("defence",), "general_staff": ("defence",), "land_forces": ("defence",),
    "hur": ("intelligence",), "sbu": ("intelligence",), "committee": ("parliament",),
    "european_solidarity": ("opposition", "parliament"), "batkivshchyna": ("opposition", "parliament"),
    "holos": ("opposition", "parliament"),
}
TOPICS = {
    "domestic": ("우크라이나 국내정치", r"вибор\w*|електоральн\w*|президентськ\w* рейтинг|повноважен\w*|відстав\w*|признач\w*|парламентськ\w* фракц\w*|воєнн\w* стан|\belection\w*|(?:approval|public trust|presidential) rating|public trust poll|hypothetical vote|resign\w*|appoint\w*|martial law|parliamentary faction"),
    "finance": ("경제·재정", r"бюджет\w*|фінансуван\w*|макрофінанс\w*|funding|\bbudget\b|\bloan\b|financing"),
    "security": ("외교·안보", r"переговор\w*|гаранті\w* безпеки|припинен\w* вогню|перемир\w*|\bнато\b|військов\w* допомог\w*|оборонн\w* співпрац\w*|санкці\w*|оборонн\w* партнерств\w*|мирн\w* угод\w*|security guarantee\w*|\bnato\b|\bceasefire\b|military (?:aid|assistance)|defen[cs]e (?:cooperation|partnership)|\bpeac[e]? (?:plan|talks|deal|negotiations)\b|sanctions"),
    "defence_policy": ("국방 정책·조달", r"закупівл\w*|оборонн\w* (?:політик\w*|промислов\w*|бюджет\w*|виробництв\w*|реформ\w*)|військов\w* реформ\w*|defen[cs]e (?:budget|spending|policy|industry|reform|procurement|production)|joint production|military spending|arms procurement|defen[cs]e forces (?:reform|leadership)|national secu(?:rity|rity and defen[cs]e) strategy"),
    "intelligence": ("정보·방첩", r"розвідувал\w* (?:обмін\w*|співпрац\w*|реформ\w*)|обмін\w* розвіддан|контррозвід\w*|intelligence (?:sharing|cooperation|reform|oversight)|counterintelligence|fake websites and social media pages impersonating|agent networks across europe|intelligence and sabotage network|international intelligence cooperation"),
    "oversight": ("의회 감독·공개 검증", r"парламентськ\w* контрол\w*|демократичн\w* контрол\w*|публічн\w* звіт\w*|(?:parliamentary|democratic|civilian) oversight|public report"),
}
# High-level public policy coverage stays separate from combat summaries.
GENERAL_SOCIAL = re.compile(r"career day|job fair|coffee discount|prize laureates|ярмарок вакансій|лауреат\w* премі", re.I)
COMBAT = re.compile(
    r"координат|геолокац|бойов\w* зіткнен\w*|втрати (?:ворог|росі)|"
    r"оперативн\w* (?:зведен\w*|обстанов\w*)|ліні\w* фронту|(?:на|з) (?:\w+ському )?напрямк\w*|"
    r"атакувал\w*|вдарил\w*|уражен\w*|завдал\w* удар|(?:на|у) фронт\w*|"
    r"combat losses|battlefield (?:map|update)|frontline|the front\b|geolocat|target coordinates|"
    r"\b(?:attacks?|strikes?|hit|destroy\w*)\b(?! (?:a )?(?:deal|sanctions))|\b\d+\s*km\b",
    re.I,
)
FORMER = re.compile(r"(?:\b(?:former|retired|previous|outgoing|ex)[\s-]+(?:\w+\s+){0,3}|колишн\w* (?:\w+ ){0,3}|екс[- ])$", re.I)
APPOINTMENT = re.compile(r"признач|звільн|appoint|dismiss|taking office|swear", re.I)
MONTHS = "січень лютий березень квітень травень червень липень серпень вересень жовтень листопад грудень".split()


def local_day(moment):
    return moment.astimezone(KYIV).date().isoformat()


def parse_date(value):
    if value and (match := re.fullmatch(r"(\d{1,2}) (\w+) (20\d{2}), \w+ (\d\d):(\d\d)", " ".join(value.split()))):
        day, month, year, hour, minute = match.groups()
        if month.lower() in MONTHS:
            return datetime(int(year), MONTHS.index(month.lower()) + 1, int(day),
                            int(hour), int(minute), tzinfo=KYIV).astimezone(timezone.utc)
    return utc(value)


def english_local_date(value):
    match = re.search(r"(\d{1,2} [A-Za-z]+ 20\d\d).*?(\d\d:\d\d)", " ".join(value.split()))
    if not match:
        return None
    try:
        return datetime.strptime(" ".join(match.groups()), "%d %B %Y %H:%M").replace(tzinfo=KYIV).astimezone(timezone.utc)
    except ValueError:
        return None


def person_data(config, pid):
    entry = config["people"].get(pid)
    return (entry[0], entry[1:]) if entry else (pid, [pid])


def identity(config, name):
    for pid, (_, *aliases) in config["people"].items():
        if any(alias.casefold() == name.casefold() for alias in aliases):
            return pid
    return name


def html(raw):
    return BeautifulSoup(raw, "html.parser")


def roster_names(office, reader):
    url = office["url"]
    page = html(reader(url))
    parser = office["parser"]
    if parser == "mod":
        pairs = [(a.select("span[title]"), a["href"]) for a in page.select("main a[href]")]
        rows = [(fields[0]["title"], urljoin(url, href)) for fields, href in pairs
                if len(fields) == 2 and re.fullmatch(office["title"], fields[1]["title"])]
    elif parser == "mod_profile":
        row = page.select_one(f'a[href^="/en/about-us/"] span[title="{office["title"]}"]')
        rows = []
        if row:
            url = urljoin(url, row.parent["href"])
            heading = html(reader(url)).select_one("main h1")
            prefix = "Commander-in-Chief of the Armed Forces of Ukraine "
            if heading:
                text = heading.get_text(" ", strip=True)
                if text.startswith(prefix):
                    rows = [(text.removeprefix(prefix), url)]
                elif text == prefix.strip() and (name := heading.find_next("h2")):
                    rows = [(name.get_text(" ", strip=True), url)]
    elif parser == "heading":
        heading = page.select_one(office["selector"])
        rows = [(heading.get_text(" ", strip=True).title(), url)] if heading else []
    elif parser == "staff":
        rows = []
        heading = page.select_one("h1")
        if heading and re.search("Начальник Генерального штабу", heading.get_text(" ", strip=True), re.I):
            identity_line = heading.find_next(["h2", "h3", "strong"])
            if identity_line:
                rows = [(identity_line.get_text(" ", strip=True), url)]
    elif parser == "branch":
        heading = page.find("h1", string=re.compile(r"^Commander of the Land Forces$"))
        deputy = heading.find_next("h2") if heading else None
        rows = [(deputy.get_text(" ", strip=True), url)] if deputy else []
    elif parser == "sbu":
        rows = []
        for tag in page.find_all(string=re.compile(r"^\s*(?:Acting )?Head of the SSU\s*$", re.I)):
            card = tag.parent.parent
            name = card.find(["h2", "h3", "h4"])
            if name:
                rows.append((name.get_text(" ", strip=True), url))
    else:
        nonempty_title = any(office["title"].casefold() in heading.get_text(" ", strip=True).casefold()
                             for heading in page.select("h1, h2, h3"))
        rows = []
        if nonempty_title:
            for card in page.select("li.card"):
                role = card.select_one(".card-footer b")
                link = card.select_one(".mp-card h3 a[href]")
                if role and link and re.fullmatch(r"(?:Співголова|Голова) депутатської фракції", role.get_text(" ", strip=True)):
                    rows.append((link.get_text(" ", strip=True), urljoin(url, link["href"])))
    rows = list(dict.fromkeys((name, link) for name, link in rows
                              if 2 <= len(name.split()) <= 5 and len(name) < 75
                              and re.fullmatch(r"[^\W\d_]+(?:[\s’'\-][^\W\d_]+)+", name)))
    if len(rows) != len(office["holders"]) or any(host(link) != host(office["url"]) for _, link in rows):
        raise ValueError("Current officeholder roster missing or ambiguous")
    return rows


def build_seat(config, office, slot, pid, name, url, evidence, verified):
    label, aliases = person_data(config, pid)
    return {"office_id": slot, "person_id": pid, "name": name, "label": label,
            "names": list(dict.fromkeys([name, label, *aliases])), "role": office["role"], "group": office["group"],
            "institutions": [office["institution"]], "role_pattern": office["role_pattern"],
            "source_url": clean_url(url), "evidence_date": evidence,
            "since": office.get("since") if pid in office["holders"] else None, "verified": verified,
            "acting": office.get("acting", False)}


def roster(config, office, old, day, reader):
    evidence = config["roster_as_of"]
    baseline = []
    for index, pid in enumerate(office["holders"]):
        _, aliases = person_data(config, pid)
        slot = office["id"] if len(office["holders"]) == 1 else f'{office["id"]}-{index + 1}'
        proof = office.get("reference_urls", {}).get(pid) or office.get("appointment_url") or office["url"]
        baseline.append(build_seat(config, office, slot, pid, aliases[0], proof, evidence, False))
    if not office.get("parser"):
        return {"status": "reference", "offices": baseline, "checked_at": evidence, "complete": True}
    try:
        names = roster_names(office, reader)
    except ERRORS:
        retained = [{"acting": office.get("acting", False), **row} for row in old.get("offices", baseline)]
        return {**old, "status": "stale", "offices": retained, "checked_at": day,
                "last_verified": old.get("last_verified", evidence)}
    prior = {row["person_id"]: row["office_id"] for row in old.get("offices", baseline)}
    holders = [(identity(config, name), name, url) for name, url in names]
    remaining = iter(row["office_id"] for row in baseline if row["office_id"] not in {prior.get(pid) for pid, _, _ in holders})
    seats = [build_seat(config, office, prior[pid] if pid in prior else next(remaining), pid, name, url, day, True)
             for pid, name, url in holders]
    return {"status": "ok", "offices": seats, "checked_at": day, "last_verified": day, "complete": True}


def seed_terms(config):
    by_office = {office["id"]: office for office in config["offices"]}
    result = []
    for office in config["offices"]:
        for index, pid in enumerate(office["holders"]):
            _, aliases = person_data(config, pid)
            slot = office["id"] if len(office["holders"]) == 1 else f'{office["id"]}-{index + 1}'
            proof = office.get("reference_urls", {}).get(pid) or office.get("appointment_url") or office["url"]
            seat = build_seat(config, office, slot, pid, aliases[0], proof, config["roster_as_of"], False)
            result.append({**seat, "source": office["id"], "baseline": True, "until": None})
    for office_id, pid, until, *metadata in config["past_terms"]:
        office = by_office[office_id]
        _, aliases = person_data(config, pid)
        seat = build_seat(config, office, office_id, pid, aliases[0], office["url"], config["roster_as_of"], False)
        result.append({**seat, "source": office_id, "baseline": True, "until": until,
                       "since": metadata[0] if metadata else None})
    return result


def directory(config, terms, day):
    result = {}
    for row in terms:
        if not is_in_term(row, day):
            continue
        item = result.setdefault(row["person_id"], {"label": row["label"], "names": [], "roles": []})
        item["names"] = list(dict.fromkeys([*item["names"], *row["names"]]))
        item["roles"].append({"group": row["group"], "role": row["role"], "source_url": row["source_url"], "as_of": row["evidence_date"]})
    poll = config["poll"]
    for pid, share in poll["people"].items():
        label, names = person_data(config, pid)
        item = result.setdefault(pid, {"label": label, "names": [label, *names], "roles": []})
        item["roles"].append({"group": "presidential", "role": f"가상 대선 1차 조사 {share:g}%", "source_url": poll["url"], "as_of": poll["date"]})
    return result


def scope_ended(seat, day, former):
    if seat.get("until") and seat["until"] <= day:
        return True
    return bool(former and re.search(seat["role_pattern"], former[0], re.I))


def inferred_terms(text, index, day, watch):
    names_found = {}
    for pid, seats in index.items():
        aliases = {alias for seat in seats for alias in seat["names"]}
        hits = re.search(r"(?<!\w)(?:" + "|".join(map(re.escape, sorted(aliases, key=len, reverse=True))) + r")(?!\w)", text, re.I)
        if hits:
            names_found[pid] = hits
    for pid, aliases in watch.items():
        if pid not in names_found and (hits := re.search(r"(?<!\w)(?:" + "|".join(map(re.escape, aliases)) + r")(?!\w)", text, re.I)):
            names_found[pid] = hits
    people, scopes, expired = [], set(), set()
    for pid, hit in names_found.items():
        former = FORMER.search(text[max(0, hit.start() - 55):hit.start()])
        seats = index.get(pid, ())
        active = {scope for seat in seats if is_in_term(seat, day)
                  and not (former and re.search(seat["role_pattern"], former[0], re.I))
                  for scope in seat["institutions"]}
        expired.update(scope for seat in seats if scope_ended(seat, day, former)
                       for scope in seat["institutions"] if scope not in active)
        scopes.update(active)
        if pid in watch or active:
            people.append({"id": pid, "basis": "headline", "match": "mention", "term": hit[0]})
    if not names_found and not APPOINTMENT.search(text):
        for pid, seats in index.items():
            for seat in seats:
                office = re.compile(seat["role_pattern"], re.I)
                hit = office.search(text)
                if (hit and is_in_term(seat, day) and has_current_title(office, text)
                        and not FORMER.search(text[max(0, hit.start() - 55):hit.start()])
                        and not any(old["office_id"] != seat["office_id"] and old["role_pattern"] == seat["role_pattern"]
                                    and is_in_term(old, day) for rows in index.values() for old in rows)):
                    people.append({"id": pid, "basis": "headline", "match": "role", "term": hit[0]})
                    scopes.update(seat["institutions"])
    return people, scopes, expired - scopes


def item(record, source, config, index):
    title, url, moment = record
    if COMBAT.search(title) or GENERAL_SOCIAL.search(title):
        return None
    day = local_day(moment)
    watch = {pid: person_data(config, pid)[1] for pid in config["poll"]["people"]}
    people, scopes, expired = inferred_terms(title, index, day, watch)
    institutions = config["institutions"]
    scopes.update(key for key, (_, _, rule) in institutions.items() if rule and re.search(rule, title, re.I))
    topics = [{"topic": key, "evidence": [hit[0]]} for key, (_, pattern) in TOPICS.items() if (hit := re.search(pattern, title, re.I))]
    keys = {tag["topic"] for tag in topics}
    institution = source.get("institution")
    is_policy = source["stream"] == "policy"
    track_politics = any(row["id"] in watch for row in people) or bool(scopes.intersection(
        {"presidency", "parliament", "opposition", "european_solidarity", "batkivshchyna", "holos", "mod", "sbu", "hur", "afu", "general_staff", "land_forces", "committee"}))
    if "domestic" in keys and not (track_politics or is_policy):
        keys.remove("domestic")
        topics = [tag for tag in topics if tag["topic"] != "domestic"]
    security_scopes = {"mod", "afu", "general_staff", "land_forces", "hur", "sbu", "committee"}
    if not (keys & {"security", "defence_policy", "intelligence", "oversight", "domestic"}
            or ("finance" in keys and (track_politics or ({"parliament"} | security_scopes).intersection(scopes | {institution})))):
        return None
    if not is_policy and not (track_politics or re.search(r"україн|ukrain|\bkyiv\b|\bкиїв\w*\b", title, re.I)):
        return None
    scopes -= expired
    if institution and (is_policy or institution not in expired):
        scopes.add(institution)
    if any(row["id"] in watch for row in people) and re.search(r"вибор|електоральн|рейтинг|poll\b|hypothetical|election", title, re.I):
        scopes.add("presidential")
    scopes.update(parent for scope in list(scopes) for parent in PARENTS.get(scope, ()))
    kind = "news" if not is_policy else ("nomination" if APPOINTMENT.search(title) else "briefing")
    entry_id = sha256(url.encode()).hexdigest()[:20]
    row = {"id": entry_id, "title": title, "url": url, "published_at": moment.isoformat(),
           "publisher": source["label"], "source_ids": [source["id"]], "stream": source["stream"], "kind": kind,
           "group": source.get("group") or ("media" if not is_policy else "congress" if institution == "parliament" else "agencies"),
           "institutions": sorted(scopes), "people": people, "topics": topics}
    if not is_policy:
        row.update(press_perspective=source.get("perspective", "unrated"), publisher_domain=host(source["url"]))
    return row


def feed_request(source):
    if "index" not in source:
        return source["url"]
    ukrainian = source.get("locale") == "uk"
    params = {"q": f"{source['index']} when:{WINDOW_DAYS}d", "hl": "uk" if ukrainian else "en-US",
              "gl": "UA" if ukrainian else "US", "ceid": "UA:uk" if ukrainian else "US:en"}
    return "https://news.google.com/rss/search?" + urlencode(params)


def records(source, reader):
    request = feed_request(source)
    expected = host(source["url"])
    if source.get("format") == "hur":
        page = html(reader(request))
        for link in page.select('a[href^="/en/content/"]'):
            title, dated = link.select_one("span.title"), link.select_one("span.source")
            if not title or not dated:
                continue
            try:
                moment = datetime.strptime(dated.get_text(strip=True), "%d.%m.%Y").replace(tzinfo=KYIV).astimezone(timezone.utc)
            except ValueError:
                continue
            url = clean_url(urljoin(request, link["href"]))
            if url and host(url) == expected:
                yield title.get_text(" ", strip=True), url, moment
        return
    if source.get("format") == "rada":
        page = html(reader(request))
        for card in page.select(".timeline__conteiner"):
            title = card.select_one(".timeline-block__heading a[href]")
            clock = card.select_one("span.time")
            if not title or not clock:
                continue
            date_node = card.find_previous_sibling(class_="timeline-block__date")
            if not date_node:
                continue
            value = date_node.get_text(" ", strip=True) + " " + clock.get_text(" ", strip=True)
            moment = english_local_date(value)
            url = clean_url(urljoin(request, title["href"]))
            if moment and host(url) == expected:
                yield title.get_text(" ", strip=True), url, moment
        return
    for entry in feed_entries(reader(request)):
        link = entry.find("{*}link")
        title = body_text(entry, "title")
        moment = parse_date(entry.findtext("{*}pubDate") or entry.findtext("{*}published"))
        if link is None or not title or not moment:
            continue
        url = clean_url(urljoin(request, link.get("href") or link.text or ""))
        if not url:
            continue
        if "index" in source:
            origin = entry.find("{*}source")
            if (origin is None or host(origin.get("url", "")) != expected or host(url) != "news.google.com"
                    or not urlsplit(url).path.startswith("/rss/articles/")):
                continue
            title = title.removesuffix(" - " + (origin.text or "").strip())
        elif host(url) != expected:
            continue
        yield title, url, moment


def report_items(config):
    for scope, label, url, date, keys in config["reports"]:
        yield {"id": sha256(url.encode()).hexdigest()[:20], "title": label, "url": url, "document_date": date,
               "publisher": config["institutions"][scope][0], "published_at": date if len(date) == 10 else date + "-01-01",
               "source_ids": [], "stream": "reports", "kind": "official_report", "group": "agencies",
               "institutions": [scope, *PARENTS.get(scope, ())], "people": [],
               "topics": [{"topic": key, "evidence": []} for key in keys]}


APPOINTMENT_AUTHORITY = {"mod-confirmation": 0, "mod": 1, "army": 1, "decree": 2}


def appointment_key(row):
    return row["effective_on"], APPOINTMENT_AUTHORITY[row["source"]], row["number"], row["published_on"]


def update_appointments(config, previous, rosters, terms, events, day):
    """Apply dated transitions in order, preserving accepted evidence across retries."""
    offices = {office["id"]: office for office in config["offices"]}
    events = {(row["office"], row["url"], row["action"], row["effective_on"]): row
              for row in [*previous.get("office_appointments", []), *events] }
    changes = sorted((row for row in events.values() if row["office"] in offices), key=appointment_key)
    formal_days = {(row["office"], row["effective_on"]) for row in changes if row["source"] == "decree"}
    old_rosters = previous.get("office_rosters", {})
    for key in config.get("appointment_titles", {}):
        office = offices[key]
        observed = rosters[key]
        prior = old_rosters.get(key, {})
        current = prior.get("offices", []) if "offices" in prior else [row for row in terms
                   if row["source"] == key and is_in_term(row, day)]
        occupant = current[0] if current else None
        accepted = prior.get("appointment")
        updated = False
        last_verified = prior.get("last_verified") or (occupant or {}).get("evidence_date", "")
        for event in changes:
            if event["office"] != key or max(event["effective_on"], event["published_on"]) > day:
                continue
            if event["source"] != "decree" and (key, event["effective_on"]) in formal_days:
                continue
            if accepted and appointment_key(event) <= appointment_key(accepted):
                continue
            pid = identity(config, event["name"])
            same_holder = occupant and occupant["person_id"] == pid
            anchor = ((occupant or {}).get("since") or last_verified) if event["source"] == "decree" else last_verified
            if not same_holder and not accepted and event["published_on"] < anchor:
                continue
            if event["source"] == "mod-confirmation" and accepted and accepted["source"] == "decree":
                if same_holder or observed["status"] != "ok" or not any(row["person_id"] == pid for row in observed["offices"]):
                    continue
            if event["action"] == "dismiss" and not same_holder:
                continue
            if (same_holder and event["action"] == "acting" and not occupant.get("acting")
                    and event["effective_on"] <= (occupant.get("since") or last_verified)):
                continue
            accepted = {**event, "role": office["role"], "institution": office["institution"]}
            updated = True
            active = []
            if event["action"] != "dismiss":
                name = occupant["name"] if same_holder else event["name"]
                seat = build_seat(config, office, key, pid, name, event["url"], event["published_on"], True)
                # Official introductions can confirm a start already dated by the appointment itself.
                seat["since"] = (occupant.get("since") or event["effective_on"]) if same_holder else event["effective_on"]
                seat["acting"] = event["action"] == "acting"
                seat["evidence_kind"] = event["source"]
                active.append(seat)
            applied = {"status": "ok" if active else "ended", "offices": active, "complete": True,
                       "effective_on": event["effective_on"]}
            terms = reconcile_terms(terms, {key: applied}, day)
            occupant = active[0] if active else None
        if not accepted:
            continue
        observed_ids = {row["person_id"] for row in observed["offices"]}
        conflict = prior.get("appointment_conflict", False)
        if observed["status"] == "ok":
            conflict = observed_ids != ({occupant["person_id"]} if occupant else set())
        if updated or prior.get("appointment"):
            rosters[key] = {"status": "ok" if occupant else "ended", "offices": [occupant] if occupant else [],
                            "complete": True, "checked_at": day, "appointment": accepted,
                            "last_verified": day if observed["status"] == "ok" and not conflict else max(last_verified, accepted["published_on"]),
                            "appointment_conflict": conflict}
    return terms, changes


def refresh(config, previous, now, reader=fetch):
    day = local_day(now)
    events, appointment_sources = collect_appointments(config, previous, date.fromisoformat(day), reader)
    old_rosters = previous.get("office_rosters", {})
    with ThreadPoolExecutor(max_workers=8) as pool:
        rosters = dict(zip((office["id"] for office in config["offices"]), pool.map(
            lambda office: roster(config, office, old_rosters.get(office["id"], {}), day, reader), config["offices"])))
    seeds = seed_terms(config)
    existing = previous.get("office_terms")
    if existing is not None:
        historical = {(row["office_id"], row["person_id"], row.get("until")) for row in existing}
        existing_sources = {row["source"] for row in existing}
        seeds = [*existing, *(row for row in seeds if row["source"] not in existing_sources
                              or (row.get("until") and (row["office_id"], row["person_id"], row["until"]) not in historical))]
    terms, changes = update_appointments(config, previous, rosters, seeds, events, day)
    terms = reconcile_terms(terms, rosters, day)
    index = person_terms(terms)
    people = directory(config, terms, day)
    cutoff = now - timedelta(days=WINDOW_DAYS)
    old_status = {entry["id"]: entry for entry in previous.get("sources", [])}
    old_rows = previous.get("items", [])

    def collect(source):
        try:
            found = list(records(source, reader))
            if not found:
                raise ValueError("No usable entries")
            return found, None
        except ERRORS as error:
            return [], str(error)

    primary = [source for source in config["sources"] if source["id"] not in {src.get("fallback") for src in config["sources"]}]
    with ThreadPoolExecutor(max_workers=8) as pool:
        gathered = dict(zip((source["id"] for source in primary), pool.map(collect, primary)))
        needed = {source["fallback"] for source in primary if source.get("fallback") and gathered[source["id"]][1]}
        fallback = [source for source in config["sources"] if source["id"] in needed]
        gathered.update(zip((source["id"] for source in fallback), pool.map(collect, fallback)))

    statuses, results = [], {}
    for source in config["sources"]:
        sid = source["id"]
        found, error = gathered.get(sid, ([], None))
        kept = {url for _, url, _ in found}
        found += [(old["title"], old["url"], utc(old["published_at"]))
                  for old in old_rows if sid in old["source_ids"] and old["url"] not in kept]
        institution = source.get("institution")
        collected = [matched for record in found if record[2] and cutoff <= record[2] <= now
                     and (matched := item(record, source, config, index))]
        for row in collected:
            if row["id"] in results:
                prior = results[row["id"]]
                prior["source_ids"] = sorted(set(prior["source_ids"] + row["source_ids"]))
            else:
                results[row["id"]] = row
        status = ("stale" if collected else "unavailable") if error else "ok" if sid in gathered else "not_checked"
        if error:
            print(f"{sid}: {error}")
        statuses.append({"id": sid, "label": source["label"], "feed_url": feed_request(source),
                         "status": status, "stream": source["stream"], "optional": sid not in gathered,
                         "last_success_at": now.isoformat() if status == "ok" else old_status.get(sid, {}).get("last_success_at"),
                         "item_count": len(collected), "institutions": [institution, *PARENTS.get(institution, ())] if institution else []})
    by_source = {source["id"]: source for source in config["sources"]}
    for sid, published, title, url in config.get("verified_releases", []):
        moment = utc(published) if len(published) != 10 else datetime.fromisoformat(published).replace(tzinfo=KYIV)
        source = by_source[sid]
        if not (moment and cutoff <= moment <= now and clean_url(url) and host(url) == host(source["url"])):
            continue
        row = item((title, url, moment), source, config, index)
        if row:
            if len(published) == 10:
                row["document_date"] = published
            # The authoritative permalink wins over an indexed copy.
            duplicates = [key for key, other in results.items()
                          if other["title"].casefold() == title.casefold() and sid in other["source_ids"]]
            for key in duplicates:
                del results[key]
            results[row["id"]] = row
            statuses.append({"id": sid + "-verified", "label": source["label"].split(" · ")[0] + " · 원문",
                             "status": "verified", "stream": source["stream"], "feed_url": url,
                             "item_count": 1, "last_success_at": None, "institutions": row["institutions"]})
    policy_is_fresh = any(row["status"] == "ok" and row["stream"] == "policy" for row in statuses)
    leadership_is_fresh = (any(source["status"] in {"ok", "partial"} for source in appointment_sources.values())
                           or any(row["status"] == "ok" and not row.get("appointment") for row in rosters.values()))
    if not policy_is_fresh and not (previous.get("updated_at") and leadership_is_fresh):
        raise RuntimeError("No fresh Ukrainian institutional source could be read")
    institutions = {key: {"label": label, "official_url": url} for key, (label, url, _) in config["institutions"].items()}
    social = [{"platform": "x", "handle": handle, "institution": scope, "parent_institutions": PARENTS.get(scope, ()),
               "source_url": url} for scope, handle, url in config["social"]]
    labels = {seat["person_id"]: seat["label"] for seat in terms}
    labels.update({pid: info["label"] for pid, info in people.items()})
    return {"schema": SCHEMA, "country": "UKR", "updated_at": now.isoformat() if policy_is_fresh else previous["updated_at"],
            "leadership_checked_at": now.isoformat(), "window_days": WINDOW_DAYS,
            "topic_labels": {key: label for key, (label, _) in TOPICS.items()}, "executive_institutions": institutions,
            "person_groups": config["groups"], "person_labels": labels, "people_directory": people,
            "office_rosters": rosters, "office_terms": terms, "office_appointments": changes,
            "appointment_sources": appointment_sources, "presidential_watch": config["poll"], "social_accounts": social,
            "sources": statuses, "items": latest(results.values()), "major_reports": latest(report_items(config))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    config = json.loads((ROOT / "config/ukr_politics_sources.json").read_text())
    previous = json.loads(args.output.read_text()) if args.output.exists() else {}
    snapshot = refresh(config, previous, datetime.now(timezone.utc))
    write_snapshot(args.output, snapshot)
    print(f'{len(snapshot["items"])} briefings and articles; {len(snapshot["major_reports"])} reports')


if __name__ == "__main__":
    main()
