"""Read public Ukrainian military leadership appointments from official publishers."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import re
from urllib.parse import urlencode, urljoin, urlsplit
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from refresh_usa_politics_news import clean_url, host, utc

PRESIDENT = "https://www.president.gov.ua"
MOD = "https://mod.gov.ua"
ARMY = "https://armyinform.com.ua"
ARMY_SEARCH = f"{ARMY}/en/?s=appoints"
ARMY_PATH = r"/en/20\d{2}/\d{2}/\d{2}/[^/]+/?"
DECREE_PATH = re.compile(r"/documents/(\d+)(20\d{2})-\d+/?$")
MONTHS = "січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня".split()
UK_DATE = rf"(\d{{1,2}})\s+({'|'.join(MONTHS)})\s+(20\d{{2}})\s*року"
UK_NAME = r"[А-ЯІЇЄҐ][а-яіїєґ’'ʼ\-]+(?:\s+[А-ЯІЇЄҐ][а-яіїєґ’'ʼ\-]+){1,2}"
RANK = r"(?:(?:Major|Lieutenant|Brigadier) General|General|Vice Admiral|Rear Admiral|Admiral|Colonel)\s+"
EN_NAME = r"[A-Z][a-z’'\-]+(?:\s+[A-Z][a-z’'\-]+){1,3}"
MOD_SLUG = re.compile(
    r"(?!.*(?:deputy-minister|advisor-to-the-minister))(?:appoint|present|introduc|dismiss).*(?:commander-in-chief|chief-of-the-general-staff|"
    r"minister-of-defence|commander-of-the-ground-forces)|"
    r"(?:commander-in-chief|chief-of-the-general-staff|commander-of-the-ground-forces).*(?:appoint|present|introduc|dismiss)"
)
ERRORS = (OSError, ValueError, ET.ParseError)
KYIV = ZoneInfo("Europe/Kyiv")


def valid_url(url, authority, path_pattern):
    return bool(clean_url(url) and host(url) == host(authority) and re.fullmatch(path_pattern, urlsplit(url).path))


def numeric_date(match):
    day, month, year = match.groups()
    return date(int(year), MONTHS.index(month.lower()) + 1, int(day)).isoformat()


def decree_events(raw, url, rules):
    path = DECREE_PATH.fullmatch(urlsplit(url).path)
    if not path or host(url) != host(PRESIDENT):
        return []
    page = BeautifulSoup(raw, "html.parser")
    heading = next((tag for tag in page.select("h1") if "УКАЗ ПРЕЗИДЕНТА УКРАЇНИ" in tag.get_text(" ", strip=True).upper()), None)
    if not heading:
        raise ValueError("Missing presidential decree heading")
    for container in [heading.find_parent("article"), *list(heading.parents)[:4]]:
        if not container:
            continue
        lines = [tag.get_text(" ", strip=True) for tag in container.find_all("p")]
        dates = [m for line in lines if (m := re.fullmatch(UK_DATE, line.strip(" ."), re.I))]
        if len(dates) == 1 and dates[0][3] == path[2] and any(re.search(r"Призначити|Покласти|Звільнити", line) for line in lines):
            break
    else:
        raise ValueError("Missing decree date or operative clause")
    signed = numeric_date(dates[0])
    events = []
    for line in lines:
        line = re.sub(r"^\d+\.\s*", "", line).rstrip(".")
        ending = re.search(rf"(?:\s+з\s+{UK_DATE})$", line, re.I)
        effective = numeric_date(ending) if ending else signed
        if ending:
            line = line[:ending.start()]
        for office, titles in rules.items():
            title = titles["decree"]
            acting_title = titles.get("acting", title)
            patterns = [
                ("appoint", rf"Призначити (?P<name>{UK_NAME}) (?:на посаду )?(?:{title})"),
                ("acting", rf"Покласти (?:тимчасове )?виконання обов'язків (?:{acting_title}) на (?P<name>{UK_NAME})"),
                ("acting", rf"Покласти на (?P<name>{UK_NAME}) (?:тимчасове )?виконання обов'язків (?:{acting_title})"),
                ("dismiss", rf"Звільнити (?P<name>{UK_NAME}) з посади (?:{titles.get('serving', title)})"),
            ]
            for action, pattern in patterns:
                normalized = line.replace("’", "'").replace("ʼ", "'")
                if match := re.fullmatch(pattern, normalized, re.I):
                    name = match["name"]
                    if name.split()[0].isupper():
                        name = " ".join(name.split()[1:] + [name.split()[0].title()])
                    events.append({"office": office, "name": name, "action": action, "effective_on": effective,
                                   "published_on": signed, "number": int(path[1]), "url": clean_url(url),
                                   "source": "decree"})
    return events


def decree_candidates(reader, rules, today, since):
    """Read newest official register pages until the last verified date is covered."""
    found = {}
    for page_no in range(1, 13):
        query = urlencode({"date-from": since.strftime("%d-%m-%Y"), "date-to": today.strftime("%d-%m-%Y"), "page": page_no})
        url = f"{PRESIDENT}/documents/decrees?{query}"
        page = BeautifulSoup(reader(url), "html.parser")
        listed = {}
        for link in page.select('a[href*="/documents/"]'):
            href = urljoin(url, link["href"])
            if valid_url(href, PRESIDENT, DECREE_PATH):
                text = link.get_text(" ", strip=True)
                nearby = link.parent.get_text(" ", strip=True)
                # Some register layouts put the action subtitle beside the decree link.
                listed[href] = nearby if len(nearby) < 300 else text
        if not listed:
            if page_no == 1:
                raise ValueError("No records in the decree register")
            break
        new = listed.keys() - found.keys()
        if not new:
            break
        found.update(listed)
        if not page.select_one(f'a[href*="page={page_no + 1}"]'):
            break
    else:
        raise ValueError("Decree register page limit reached")
    return sorted(url for url, title in found.items()
                  if re.search(r"призначенн|звільненн|виконання обов['’ʼ]язків", title, re.I)
                  and any(re.search(rule.get("register", rule["decree"]), title, re.I) for rule in rules.values()))


def mod_events(raw, url, rules):
    page = BeautifulSoup(raw, "html.parser")
    army = host(url) == host(ARMY)
    article = page.select_one("main article.article-page-content" if army else "main article")
    if not article:
        return []
    timestamp = page.select_one('meta[property="article:published_time"][content]') or article.select_one("header time[datetime]")
    if not timestamp or not (moment := utc(timestamp.get("content") or timestamp.get("datetime"))):
        return []
    published = moment.astimezone(KYIV).date().isoformat()
    number = 0
    if army:
        proof = re.search(r"Decree\s+No\.?\s+(\d+)/(20\d{2})\b", article.get_text(" ", strip=True), re.I)
        if not proof or proof[2] != published[:4]:
            return []
        number = int(proof[1])
    results = {}
    for p in article.find_all("p"):
        line = p.get_text(" ", strip=True)
        if not re.match(r"^[A-Z]", line):
            continue
        for office, rule in rules.items():
            title = rule.get("mod")
            if not title:
                continue
            appointment = rf"\bappoint(?:ed|s) (?:{RANK})?(?P<name>{EN_NAME}) as (?:the )?(?P<acting>Acting )?(?:{title})(?=[.,;]|$)"
            presentation = (rf"\b(?:presented|introduced) (?:the )?new (?:{title}),? (?:{RANK})?(?P<name>{EN_NAME})(?=[.,;]| (?:and|to|during)\b|$)"
                            rf"|\band the new (?:{title}),? (?:{RANK})?(?P<second>{EN_NAME})(?=[.,;]| (?:and|to|during)\b|$)")
            event = re.search(appointment, line)
            introduced = rf"\b(?:presented|introduced) (?:{RANK})?(?P<name>{EN_NAME}) as (?:the )?(?:new )?(?:{title})(?=[.,;]|$)"
            presented = (re.search(presentation, line) or re.search(introduced, line)) if not event else None
            if not (event or presented) or (army and not event):
                continue
            name = event["name"] if event else presented["name"] or presented.groupdict().get("second")
            results[office] = {"office": office, "name": name, "action": "acting" if event and event["acting"] else "appoint",
                               "effective_on": published, "published_on": published, "number": number,
                               "url": clean_url(url), "source": "army" if army else "mod" if event else "mod-confirmation"}
    return list(results.values())


def mod_candidates(reader):
    root = ET.fromstring(reader(f"{MOD}/sitemap.xml"))
    urls = {tag.text for tag in root.iter() if tag.tag.endswith("}loc") and tag.text
            and valid_url(tag.text, MOD, r"/en/news/[^/]+/?") and MOD_SLUG.search(urlsplit(tag.text).path)}
    if not urls or len(urls) > 36:
        raise ValueError("Missing or oversized set of defence appointment announcements")
    return sorted(urls)


def army_candidates(reader):
    page = BeautifulSoup(reader(ARMY_SEARCH), "html.parser")
    if not page.select_one("main"):
        raise ValueError("Missing ArmyInform search results")
    return sorted({link["href"] for link in page.select("main a[href]")
                   if valid_url(link["href"], ARMY, ARMY_PATH)
                   and re.search(r"appoint.*(?:ground-forces|chief-of-the-general-staff|commander-in-chief)", link["href"], re.I)})[:12]


def source_events(find_urls, parse, reader, name, url, today, prior=None):
    try:
        candidates = find_urls()
        events = []
        failures = 0
        with ThreadPoolExecutor(max_workers=5) as pool:
            def read_document(link):
                try:
                    found = parse(reader(link), link)
                    return found, name == "decrees" and not found
                except ERRORS:
                    return [], True
            for found, failed in pool.map(read_document, candidates):
                events.extend(found)
                failures += failed
        state = "ok" if not failures else "unavailable" if failures == len(candidates) else "partial"
    except ERRORS as error:
        print(f"ukr military appointments {name}: {error}")
        events, state, candidates = [], "unavailable", []
    return events, {"status": state, "url": url, "checked_on": today.isoformat(),
                    "last_success_on": today.isoformat() if state == "ok" else (prior or {}).get("last_success_on"),
                    "documents_checked": len(candidates), "event_count": len(events)}


def collect_appointments(config, previous, today, reader):
    rules = config.get("appointment_titles", {})
    if not rules:
        return [], {}
    old_status = previous.get("appointment_sources", {})
    try:
        previous_day = date.fromisoformat(old_status.get("decrees", {}).get("last_success_on") or "")
    except ValueError:
        previous_day = today - timedelta(days=28)
    since = min(previous_day - timedelta(days=2), today - timedelta(days=2))
    sources = {
        "decrees": (lambda: decree_candidates(reader, rules, today, since), decree_events, f"{PRESIDENT}/documents/decrees"),
        "mod": (lambda: mod_candidates(reader), mod_events, f"{MOD}/en/news"),
        "army": (lambda: army_candidates(reader), mod_events, ARMY_SEARCH),
    }
    events = []
    statuses = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending = {name: pool.submit(source_events, discover, lambda raw, link, parser=parser: parser(raw, link, rules),
                                     reader, name, url, today, old_status.get(name))
                   for name, (discover, parser, url) in sources.items()}
        for name, result in pending.items():
            rows, statuses[name] = result.result()
            events.extend(rows)
    return events, statuses
