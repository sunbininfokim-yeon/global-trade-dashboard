"""Read current government and shadow posts from UK Parliament's Members API."""

import json
import re
from zoneinfo import ZoneInfo

from election_watch.extract_usa_congress_officers import text_of

from usa_politics_people import words

NATIONAL_SECURITY_URL = "https://www.gov.uk/government/organisations/national-security/about"
NATIONAL_SECURITY_OFFICE = "national_security_adviser"
NATIONAL_SECURITY_TITLE = r"(?:uk(?: s)?|british|britain(?: s)?|united kingdom(?: s)?|downing street(?: s)?) national security advis[eo]r"
PARLIAMENT = "https://members.parliament.uk"
OFFICE_SOURCES = {
    "government": ("GovernmentPosts", f"{PARLIAMENT}/government/cabinet"),
    "shadow": ("OppositionPosts", f"{PARLIAMENT}/opposition/cabinet"),
}
MEMBER_PREFIX = re.compile(r"^(?:(?:The Rt Hon|Rt Hon|Mr|Mrs|Ms|Dr|Sir|Dame)\.?\s+)+", re.I)
UK_QUALIFIER = r"(?:uk(?: s)?|british|britain(?: s)?) "
OFFICE_PATTERNS = {
    1267: UK_QUALIFIER + "prime minister",
    34: r"(?<!shadow )chancellor of the exchequer|" + UK_QUALIFIER + "chancellor",
    1245: UK_QUALIFIER + "foreign secretary",
    74: UK_QUALIFIER + "home secretary",
    691: UK_QUALIFIER + "defen[cs]e secretary",
    12: r"shadow chancellor of the exchequer|" + UK_QUALIFIER + "shadow chancellor",
    1605: UK_QUALIFIER + "shadow foreign secretary",
    859: UK_QUALIFIER + "shadow defen[cs]e secretary",
    1171: UK_QUALIFIER + "shadow home secretary",
}
DEPARTMENTS = {
    87: "government", 5: "cabinet_office", 50: "treasury",
    1002: "foreign_office", 51: "home_office", 64: "defence",
}
CHAMBER_OFFICES = {52, 55, 105, 106}


def parse_offices(raw, scope, today):
    response = json.loads(raw)
    if not isinstance(response, list):
        raise ValueError("Invalid Members API office list")
    offices = []
    for item in response:
        post = item["value"]
        departments = {row["id"] for row in post["governmentDepartments"]}
        for holder in post["postHolders"]:
            person = holder["member"]["value"]
            start = (holder["startDate"] or "")[:10]
            end = (holder["endDate"] or "")[:10]
            membership = person["latestHouseMembership"]
            if not membership or not start or start > today or (end and end <= today):
                continue
            if not membership["membershipStatus"]["statusIsActive"]:
                continue
            chamber = {1: "commons", 2: "lords"}.get(membership["house"])
            name = MEMBER_PREFIX.sub("", person["nameDisplayAs"]).strip()
            if not name or not chamber:
                continue
            role = post["name"]
            office_id = post["id"]
            pattern = OFFICE_PATTERNS.get(office_id) or UK_QUALIFIER + re.escape(words(role))
            groups = [scope] if scope == "shadow" else ["executive" if office_id == 1267 else "cabinet"]
            if CHAMBER_OFFICES.intersection(departments):
                groups.append(chamber)
            scopes = (
                ["shadow_cabinet", chamber] if scope == "shadow"
                else [next((key for dept, key in DEPARTMENTS.items() if dept in departments), "government")]
            )
            if chamber in groups and chamber not in scopes:
                scopes.append(chamber)
            offices.append({
                "id": office_id, "member_id": person["id"], "name": name, "role": role,
                "groups": groups, "institutions": scopes, "since": start, "title_pattern": pattern,
                "source_url": f"{PARLIAMENT}/member/{person['id']}/career",
            })
    if not offices:
        raise ValueError("No current posts recognized")
    return offices


def national_security_offices(raw):
    text = text_of(raw.decode("utf-8", errors="replace"))
    match = re.search(r"\bThe current National Security Advis[eo]r is ([^,.;]+),", text, re.I)
    if not match:
        raise ValueError("GOV.UK does not explicitly name a current National Security Adviser")
    name = MEMBER_PREFIX.sub("", match[1]).strip()
    if not re.fullmatch(r"[A-Z][\w'’.-]+(?: [A-Z][\w'’.-]+){1,6}", name):
        raise ValueError("Invalid current National Security Adviser name")
    return [{
        "id": NATIONAL_SECURITY_OFFICE, "name": name, "role": "국가안보보좌관", "groups": ["advisors"],
        "institutions": ["national_security", "cabinet_office", "government"],
        "since": None, "title_pattern": NATIONAL_SECURITY_TITLE, "source_url": NATIONAL_SECURITY_URL,
    }]


def load_uk_offices(previous, now, reader):
    day = now.astimezone(ZoneInfo("Europe/London")).date().isoformat()
    result = {}
    sources = [(scope, f"https://members-api.parliament.uk/api/Posts/{endpoint}", source_url)
               for scope, (endpoint, source_url) in OFFICE_SOURCES.items()]
    sources.append(("security_adviser", NATIONAL_SECURITY_URL, NATIONAL_SECURITY_URL))
    for scope, url, source_url in sources:
        prior = previous.get(scope, {})
        try:
            raw = reader(url)
            offices = national_security_offices(raw) if scope == "security_adviser" else parse_offices(raw, scope, day)
            if scope != "security_adviser" and len({row["id"] for row in offices}) < 12:
                raise ValueError("Parliament returned a partial office roster")
            result[scope] = {"status": "ok", "checked_at": now.isoformat(), "source_url": source_url, "offices": offices}
        except (OSError, ValueError, TypeError, KeyError) as error:
            print(f"UK {scope} roster: {error}")
            result[scope] = {
                "status": "stale" if prior.get("offices") else "unavailable",
                "source_url": source_url, "checked_at": prior.get("checked_at"), "offices": prior.get("offices", []),
            }
    return result
