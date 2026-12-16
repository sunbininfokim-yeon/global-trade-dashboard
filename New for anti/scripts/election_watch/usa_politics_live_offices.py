"""Official current holders used by the US briefing and its leadership cards."""

import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date

from election_watch.extract_usa_congress_officers import flip_name, text_of
from election_watch.extract_usa_eop import (
    ADMIN_URL, CABINET_OFFICIAL_URLS, CABINET_URL, CORE_OFFICIAL_URLS,
    parse_administration_html, parse_cabinet_html,
)
from politics_office_terms import reconcile_terms
from usa_politics_deputies import deputies
from usa_politics_people import name_key, staff_office_id, white_house_staff

HOUSE_URL = "https://clerk.house.gov/Members/ViewLeadership"
SENATE_URL = "https://www.senate.gov/senators/leadership.htm"
SENATE_BOARD_TITLES = {
    "상원 임시의장": "president_pro_tempore", "다수당 원내대표": "majority_leader",
    "다수당 원내총무": "majority_whip", "소수당 원내대표 겸 의원총회 의장": "minority_leader",
    "소수당 원내총무": "minority_whip", "공화당 의원총회 의장": "conference_chair",
    "공화당 정책위원장": "republican_policy_chair", "공화당 의원총회 부의장": "conference_vice_chair",
    "공화당 상원선거위원장": "nrsc_chair", "민주당 운영·정책위원장": "minority_policy_chair",
    "민주당 전략소통위원장": "minority_communications_chair", "민주당 의원총회 부의장": "democratic_conference_vice_chair",
    "민주당 대외협력위원장": "outreach_chair", "민주당 대외협력위 부위원장": "outreach_vice_chair",
    "민주당 의원총회 서기": "minority_conference_secretary",
    "민주당 의원총회 부서기 겸 수석 원내부총무": "democratic_deputy_whip",
    "민주당 의원총회 부서기": "democratic_deputy_secretary",
}
STAFF_INSTITUTIONS = {
    "staff:nsa": "nsc", "staff:nec_director": "nec", "staff:dpc_director": "dpc",
    "staff:wh_counsel": "counsel", "staff:press_secretary": "press", "staff:communications_director": "communications",
    "staff:omb": "omb", "staff:cea": "cea", "staff:ostp": "ostp",
    "staff:ceq": "ceq", "staff:oa": "oa", "staff:ondcp": "ondcp",
}
HOUSE_TITLES = {
    "Speaker of the House": "speaker", "Majority Leader": "majority_leader", "Majority Whip": "majority_whip",
    "Republican Conference Chair": "conference_chair", "Republican Policy Committee Chair": "majority_policy_chair",
    "Minority Leader": "minority_leader", "Minority Whip": "minority_whip",
    "Democratic Caucus Chair": "caucus_chair", "Democratic Caucus Vice Chair": "caucus_vice_chair",
    "Assistant Democratic Leader": "assistant_democratic_leader",
}
SENATE_TITLES = (
    (r"President Pro Tempore", "president_pro_tempore"),
    (r"(?:Senate )?Majority Leader", "majority_leader"),
    (r"Majority Whip", "majority_whip"),
    (r"Republican Conference Chair", "conference_chair"),
    (r"Republican Policy Committee Chair", "republican_policy_chair"),
    (r"Vice Chair of the Republican Conference", "conference_vice_chair"),
    (r"Republican Senatorial Committee Chair", "nrsc_chair"),
    (r"Minority Leader", "minority_leader"),
    (r"Minority Whip", "minority_whip"),
    (r"Chair of (?:the )?(?:Democratic Policy and Communications|Steering (?:&|and) Policy) Committee", "minority_policy_chair"),
    (r"Chair of Strategic Communications Committee", "minority_communications_chair"),
    (r"Democratic Conference Secretary", "minority_conference_secretary"),
)
REP = re.compile(r"^(?:Rep\.|Representative|Hon\.)\s+", re.I)
NAME_WITH_PARTY = r"\s+([A-Z][\w'’.-]+(?: [A-Z][\w'’.-]+)?,\s*[A-Z][\w.'’ -]+?)\s+\(([RDI])-([A-Z]{2})\)"


def make_seat(key, name, title, group, scopes, url, **fields):
    return {
        "office_id": key, "person_id": name_key(name), "name": name, "role": title, "group": group,
        "institutions": scopes, "source_url": url, **fields,
    }


def cabinet_seats(html, catalog):
    portfolios = {role: key for key, agency in catalog.items() for role in agency.get("cabinet_roles", [])}
    seats = []
    for row in parse_cabinet_html(html):
        portfolio = row["portfolio_ko"].removesuffix(" (직무대행)")
        name = row["name_en"]
        scope = portfolios.get(portfolio)
        if scope and name.casefold() in {"vacant", "position vacant", "office vacant"}:
            seats.append(make_seat(f"cabinet:{scope}", "", portfolio, "cabinet", [scope, "white_house"],
                                   CABINET_URL, portfolio_ko=portfolio, status="vacant", office_en=row["office_en"]))
            continue
        if scope and len(name_key(name).split("-")) > 1 and name.casefold() not in {"to be announced", "not yet appointed"}:
            seats.append(make_seat(f"cabinet:{scope}", name, portfolio, "cabinet", [scope, "white_house"],
                                   CABINET_OFFICIAL_URLS.get(name, CABINET_URL),
                                   portfolio_ko=portfolio, status=row.get("status", ""), office_en=row["office_en"]))
    return seats


def executive_seats(html):
    parsed = parse_administration_html(html)
    return [
        make_seat(f"executive:{key}", parsed[key], title, "executive", ["white_house", "eop"],
                  CORE_OFFICIAL_URLS.get(parsed[key], ADMIN_URL), office_ko=title)
        for key, title in (("president", "대통령"), ("vice_president", "부통령")) if parsed[key]
    ]


def house_seats(html):
    seats = []
    links = re.finditer(r'<h([13])\b[^>]*>([^<]+)</h\1>\s*<p\b[^>]*class="title"[^>]*>([^<]+)</p>(.*?)</(?:li|section)>', html, re.I | re.S)
    for match in links:
        name, title = REP.sub("", text_of(match[2])), text_of(match[3])
        member = re.search(r'href="/members/([A-Z][0-9]+)"', match[4], re.I)
        if title not in HOUSE_TITLES or not member:
            continue
        key = HOUSE_TITLES[title]
        seats.append(make_seat(f"house:{key}", name, title, "house", ["house", "congress"],
                               f"https://clerk.house.gov/Members/{member[1].upper()}",
                               display_office=key, bioguide_id=member[1].upper()))
    return seats


def senate_congress_bounds(day):
    today = date.fromisoformat(day)
    starting_year = today.year - (1 - today.year % 2)
    if today < date(starting_year, 1, 3):
        starting_year -= 2
    return (starting_year - 1789) // 2 + 1, date(starting_year + 2, 1, 3).isoformat()


def senate_seats(html, day=None):
    text = text_of(html)
    congress = re.search(r"current leadership and officers for the (\d+)(?:st|nd|rd|th) Congress", text, re.I)
    if day and (not congress or int(congress[1]) != senate_congress_bounds(day)[0]):
        raise ValueError("the official roster does not confirm the current Congress")
    majority = re.search(rf"\b(?:Senate )?Majority Leader{NAME_WITH_PARTY}", text)
    titles = list(SENATE_TITLES)
    if majority and majority[2] in {"D", "R"}:
        for party, short in (("Republican", "R"), ("Democratic", "D")):
            side = "majority" if majority[2] == short else "minority"
            titles.extend(((rf"(?:Senate )?{party} Leader(?:\s+Chair of the Conference)?", f"{side}_leader"),
                           (rf"{party} Whip", f"{side}_whip")))
    seats = {}
    for label, key in titles:
        hit = re.search(rf"\b(?:{label}){NAME_WITH_PARTY}", text)
        if hit:
            title = hit[0][:hit.start(1) - hit.start()].strip()
            seats.setdefault(key, make_seat(f"senate:{key}", flip_name(hit[1]), title, "senate", ["senate", "congress"],
                                           SENATE_URL, display_office=key,
                                           party_abbr={"R": "GOP", "D": "DEM", "I": "IND"}[hit[2]], state=hit[3]))
    return list(seats.values())


def load_live_offices(previous, reader, catalog, day):
    sources = {
        "us_cabinet": (CABINET_URL, lambda html: cabinet_seats(html, catalog), 12),
        "us_executive": (ADMIN_URL, executive_seats, 2),
        "us_house": (HOUSE_URL, house_seats, 5),
        "us_senate": (SENATE_URL, lambda html: senate_seats(html, day), 4),
    }

    def read(entry):
        key, (url, parser, minimum) = entry
        try:
            seats = parser(reader(url).decode("utf-8", errors="replace"))
            if len({row["office_id"] for row in seats}) < minimum or len(seats) != len({row["office_id"] for row in seats}):
                raise ValueError("official office list is incomplete or ambiguous")
            result = {"status": "ok", "checked_at": day, "source_url": url, "offices": seats}
            if key == "us_senate":
                if not {"senate:majority_leader", "senate:minority_leader"} <= {row["office_id"] for row in seats}:
                    raise ValueError("the official roster does not confirm both floor leaders")
                result["ends_before"] = senate_congress_bounds(day)[1]
            return key, result
        except (OSError, ValueError) as error:
            print(f"{key}: {error}")
            cached = previous.get(key, {})
            return key, {**cached, "status": "stale" if cached.get("offices") else "unavailable",
                         "checked_at": cached.get("checked_at"), "source_url": url, "offices": cached.get("offices", [])}

    with ThreadPoolExecutor(max_workers=len(sources)) as workers:
        return dict(workers.map(read, sources.items()))



def senate_reference(roster, congress, day):
    current = congress.get("chambers", {}).get("senate", {}).get("current") or {}
    checked = current.get("checked_on")
    end = current.get("ends_before")
    if roster["status"] == "ok":
        return roster
    if roster["status"] == "stale" and roster["offices"] and day < (roster.get("ends_before") or end or day):
        if not checked or (roster.get("checked_at") or "") > checked:
            return roster
    if checked and end and checked <= day < end:
        offices = []
        for row in current.get("leaders", []):
            key = row.get("office") or SENATE_BOARD_TITLES.get(row["title"])
            if not key:
                continue
            key = key.removeprefix("senate_")
            offices.append(make_seat(f"senate:{key}", row["name"], row["title"], "senate", ["senate", "congress"],
                                     row.get("source_url") or SENATE_URL, display_office=key,
                                     party_abbr=row.get("party_abbr"), caucus_party_abbr=row.get("caucus_party_abbr"),
                                     bioguide_id=row.get("bioguide_id"), featured=row.get("featured", False)))
        if offices:
            return {**roster, "status": "reference", "checked_at": checked, "ends_before": end, "offices": offices}
    expiry = roster.get("ends_before") or end
    if expiry and day >= expiry:
        return {**roster, "status": "ended", "effective_on": expiry, "complete": True, "offices": []}
    return roster


def staff_reference(usa, previous, day):
    executive = usa.get("executive_live") or {}
    white_house = executive.get("white_house") or {}
    checked = executive.get("generated_at") or white_house.get("payroll_as_of")
    url = next((row["url"] for row in executive.get("sources", []) if row.get("url")), ADMIN_URL)
    offices = {}
    for row, group, role, as_of in white_house_staff(usa):
        key = staff_office_id(row)
        name = row.get("name_en")
        vacancy = (row.get("status") or "").casefold() in {"vacant", "공석"}
        if not key or (not name and not vacancy) or (row.get("since") and row["since"] > day):
            continue
        scopes = ["white_house", "eop"]
        if key in STAFF_INSTITUTIONS:
            scopes.append(STAFF_INSTITUTIONS[key])
        existing = offices.get(key)
        if existing:
            if name and not vacancy and name_key(name) == existing["person_id"] and role != existing["role"]:
                existing.setdefault("alternate_roles", []).append(role)
            continue
        offices[key] = make_seat(key, name if name and not vacancy else "", role, group, scopes,
                                 row.get("official_url") or url, since=row.get("since"), as_of=as_of,
                                 status="vacant" if vacancy else row.get("status", ""))
    if checked and checked <= day and len(offices) >= 5 and (not previous.get("checked_at") or checked >= previous["checked_at"]):
        return {"status": "reference", "checked_at": checked, "source_url": url, "offices": list(offices.values())}
    return {**previous, "status": "stale" if previous.get("offices") else "unavailable",
            "source_url": previous.get("source_url", url), "offices": previous.get("offices", [])}

def sync_usa_offices(previous, reader, catalog, day, usa, congress, config):
    directory = previous.get("people_directory", {})
    ids = {name_key(name): key for key, row in directory.items() for name in row["names"]}
    aliases = config["aliases"]
    cached = previous.get("office_rosters", {})
    rosters = load_live_offices(cached, reader, catalog, day)
    rosters.update(deputies(cached, reader, day))
    rosters["us_senate"] = senate_reference(rosters["us_senate"], congress, day)
    rosters["us_white_house_staff"] = staff_reference(usa, cached.get("us_white_house_staff", {}), day)

    def identity(seat):
        key = seat["person_id"]
        return ids.get(key, aliases.get(key, {}).get("id", key))
    for roster in rosters.values():
        roster["offices"] = [
            {**seat, "person_id": identity(seat)}
            for seat in roster["offices"]
        ]
    history = previous.get("office_terms")
    if history is None:
        portfolios = {role: key for key, agency in catalog.items() for role in agency.get("cabinet_roles", [])}
        history = [
            {"source": "us_cabinet", "office_id": f"cabinet:{portfolios[role['role']]}",
             "person_id": key, "name": row["name"], "institutions": [portfolios[role["role"]], "white_house"],
             "since": None, "baseline": True}
            for key, row in directory.items() for role in row["roles"]
            if role["group"] == "cabinet" and role["role"] in portfolios
        ]
    old_end = cached.get("us_senate", {}).get("ends_before")
    if old_end and old_end <= day and rosters["us_senate"].get("ends_before", "") > old_end:
        history = reconcile_terms(history, {"us_senate": {
            "status": "ended", "effective_on": old_end, "complete": True, "offices": [],
        }}, day)
    return rosters, reconcile_terms(history, rosters, day)
