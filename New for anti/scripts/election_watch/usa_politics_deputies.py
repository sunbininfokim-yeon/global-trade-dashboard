"""Current deputy-level national security, diplomatic, and trade leadership."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import re
from urllib.parse import urljoin, urlsplit

from election_watch.extract_usa_congress_officers import table_rows, text_of
from usa_politics_people import name_key

STATE = "https://history.state.gov/departmenthistory/people/principalofficers/deputy-secretary"
TREASURY = "https://home.treasury.gov/about/general-information/officials"
DEFENSE = "https://www.war.gov/About/Deputy-Secretary-of-War/"
COMMERCE = "https://www.commerce.gov/about/leadership"
USTR = "https://ustr.gov/about/leadership/senior-leadership"
PERSON = r"[A-Z][A-Za-z'’.\-]+(?: [A-Z][A-Za-z'’.\-]+){1,4}"


def seat(scope, label, name, url, **fields):
    person = re.sub(r"^(?:The Honorable|Hon\.|Ambassador|Acting)\s+", "", name).strip()
    if person and not re.fullmatch(PERSON, person):
        raise ValueError(f"Unexpected official name in {scope}")
    return {"office_id": f"deputy:{scope}", "person_id": name_key(person), "name": person, "role": label,
            "group": "deputies", "institutions": [scope.split(":")[0], "white_house"], "source_url": url, **fields}


def state_seats(html, reader, day):
    if "Deputy Secretaries of State" not in html:
        raise ValueError("Missing State Department historic office roster")
    rows = re.findall(r'<li>\s*<a href="(/departmenthistory/people/[a-z0-9-]+)">([^<]+)</a>\s*\(\d{4}(?:[–-]\d{4})?\)', html)
    if not rows:
        raise ValueError("No State Department officeholder entries")
    path, name = rows[-1]
    url = urljoin(STATE, path)
    profile = text_of(reader(url).decode("utf-8", errors="replace"))
    role = re.search(r"\bDeputy Secretary of State\b(?! for Management and Resources)(.*?)(?=\b(?:Top|Department History|Education|Additional Resources)\b|$)", profile)
    if not role or not (started := re.search(r"Entry on Duty\s*:\s*([A-Za-z]+ \d{1,2}, \d{4})", role[1])):
        raise ValueError("Missing official entrance date for State Department deputy")
    since = datetime.strptime(started[1], "%B %d, %Y").date().isoformat()
    if since > day:
        raise ValueError("State Department deputy has yet to enter office")
    end = re.search(r"Termination of Appointment\s*:\s*([A-Za-z]+ \d{1,2}, \d{4})", role[1])
    if end:
        until = datetime.strptime(end[1], "%B %d, %Y").date().isoformat()
        if until <= day:
            return [seat("state_department", "국무부 부장관", "", url, status="ended")], until
    return [seat("state_department", "국무부 부장관", text_of(name), url, since=since)], None


def treasury_seats(html):
    names = [row[1] for row in table_rows(html) if len(row) == 2 and row[0] == "Deputy Secretary of the Treasury"]
    if len(names) != 1:
        raise ValueError("Ambiguous Treasury deputy")
    name = "" if names[0].casefold() == "vacant" else names[0]
    return [seat("treasury", "재무부 부장관", name, TREASURY, status="vacant" if not name else "current")]


def public_leader(html, scope, label, title, url):
    headings = [text_of(x) for x in re.findall(r"<h[123][^>]*>(.*?)</h[123]>", html, re.I | re.S)]
    candidates = set()
    for match in re.finditer(r"<h[123][^>]*>(.*?)</h[123]>\s*(?:<[^>]+>\s*){0,6}([^<]{3,140})", html, re.I | re.S):
        name, adjacent = text_of(match[1]), text_of(match[2])
        if re.fullmatch(PERSON, name) and re.fullmatch(title, adjacent, re.I):
            candidates.add(name)
    for heading in headings:
        name = re.fullmatch(rf"(?P<name>{PERSON})[ ,–|]+(?:{title})", heading)
        if name:
            candidates.add(name["name"])
    if len(candidates) != 1:
        raise ValueError("Ambiguous department deputy")
    return [seat(scope, label, next(iter(candidates)), url)]


def ustr_seats(html):
    entries = re.findall(r'<h3[^>]*>\s*<a href="([^"]+)"[^>]*>(.*?)</a>\s*</h3>(.*?)(?=<h3\b|$)', html, re.I | re.S)
    rows = []
    for path, name, description in entries:
        url = urljoin(USTR, path)
        if urlsplit(url).hostname not in {"ustr.gov", "www.ustr.gov"}:
            continue
        lead = text_of(description).split(". ")[0]
        if not re.search(r"Deputy (?:United States Trade Representative|USTR)", lead):
            continue
        if re.search(r"World Trade Organization|Permanent Mission", lead):
            office, ko = "wto", "미국무역대표부 부대표 · WTO"
        elif re.search(r"Western Hemisphere|Europe|Middle East|Africa", lead):
            office, ko = "western", "미국무역대표부 부대표 · 유럽·미주 등"
        else:
            office, ko = "other", "미국무역대표부 부대표"
        rows.append(seat(f"ustr:{office}", ko, text_of(name), url))
    if len(rows) != 3 or len({row["office_id"] for row in rows}) != 3:
        raise ValueError("USTR deputy portfolios missing or ambiguous")
    return rows


def deputies(previous, reader, day):
    sources = {
        "us_deputy_state": (STATE, lambda data: state_seats(data, reader, day)),
        "us_deputy_treasury": (TREASURY, lambda data: (treasury_seats(data), None)),
        "us_deputy_defense": (DEFENSE, lambda data: (public_leader(data, "defense", "국방부 부장관", r"(?:Acting )?Deputy Secretary of (?:Defense|War)", DEFENSE), None)),
        "us_deputy_commerce": (COMMERCE, lambda data: (public_leader(data, "commerce", "상무부 부장관", r"(?:Acting )?Deputy Secretary of Commerce", COMMERCE), None)),
        "us_deputy_ustr": (USTR, lambda data: (ustr_seats(data), None)),
    }

    def read(item):
        key, (url, parser) = item
        prior = previous.get(key, {})
        try:
            seats, end = parser(reader(url).decode("utf-8", errors="replace"))
            result = {"status": "ok", "source_url": url, "checked_at": day, "offices": seats, "complete": True}
            if end:
                result["effective_on"] = end
            return key, result
        except (OSError, ValueError) as error:
            print(f"{key}: {error}")
            return key, {**prior, "status": "stale" if prior.get("offices") else "unavailable",
                         "source_url": url, "offices": prior.get("offices", [])}

    with ThreadPoolExecutor(max_workers=len(sources)) as executor:
        return dict(executor.map(read, sources.items()))
