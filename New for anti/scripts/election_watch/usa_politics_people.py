"""Build the U.S. political news watchlist from the dashboard's leadership rosters."""

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROSTER_DIR = ROOT.parents[1] / "public/data"
CONFIG = ROOT / "config/usa_politics_people.json"
GROUP_LABELS = {
    "executive": "백악관 지도부",
    "cabinet": "장관·내각급",
    "deputies": "부장관·부대표",
    "advisors": "수석·특별 보좌진",
    "envoys": "미국 특사",
    "senate": "상원 원내지도부",
    "house": "하원 원내지도부",
    "party": "정당 전국위원회",
    "counterparts": "해외 협상 상대",
    "central_bank": "연준·FOMC",
}
TOPICAL_RANKS = {
    "assistant_to_the_president", "deputy_assistant", "special_assistant",
    "senior_advisor", "special_advisor", "special_role", "executive_director",
}
HOUSE_OFFICES = {
    "speaker": "하원의장",
    "majority_leader": "다수당 원내대표",
    "minority_leader": "소수당 원내대표",
    "majority_whip": "다수당 원내총무",
    "minority_whip": "소수당 원내총무",
    "caucus_chair": "민주당 의원총회 의장",
    "conference_chair": "공화당 의원총회 의장",
    "assistant_democratic_leader": "민주당 원내 보좌역",
}
PREFIX = re.compile(r"^(?:Rep|Sen)\.\s+", re.I)
SUFFIXES = {"jr", "sr", "ii", "iii", "iv"}
FED_CONTEXT = re.compile(r"\b(?:fed|federal reserve|fomc|central bank|monetary policy)\b")


def words(value):
    decomposed = unicodedata.normalize("NFKD", value).casefold()
    folded = "".join(character for character in decomposed if not unicodedata.combining(character))
    return " ".join(re.findall(r"[a-z0-9]+", folded))


def name_key(name):
    tokens = words(PREFIX.sub("", name)).split()
    if len(tokens) >= 3 and len(tokens[0]) == len(tokens[1]) == 1:
        tokens = [tokens[0] + tokens[1], *tokens[2:]]
    if len(tokens) >= 3 and tokens[-1] in SUFFIXES:
        tokens.pop()
    if len(tokens) > 2:
        tokens = [tokens[0], *(part for part in tokens[1:-1] if len(part) > 1), tokens[-1]]
    return "-".join(tokens)


def office(row):
    return row.get("portfolio_ko") or row.get("office_ko") or row.get("office_en", "")


def white_house_staff(usa):
    executive = usa.get("executive_live") or {}
    white_house = executive.get("white_house") or {}
    for row in executive.get("core", []):
        if office(row) in {"백악관 비서실장", "부통령 비서실장"}:
            yield row, "executive", office(row), executive.get("generated_at")
    for field in ("assistants_to_the_president", "eop_office_heads", "deputy_chiefs_of_staff",
                  "other_assistants_to_the_president"):
        for row in white_house.get(field, []):
            title = office(row)
            group = "envoys" if "envoy" in title.lower() or "특사" in title else "advisors"
            yield row, group, title, row.get("since") if row.get("payroll") else white_house.get("payroll_as_of")
    topical = white_house.get("topical_advisors") or {}
    for row in [*topical.get("members", []), *topical.get("unscoped_senior_advisors", [])]:
        raw_title = row.get("office_en") or ""
        is_envoy = "envoy" in raw_title.lower()
        if is_envoy or row.get("rank") in TOPICAL_RANKS:
            yield row, "envoys" if is_envoy else "advisors", row.get("domain_ko") or raw_title, topical.get("payroll_as_of")


def staff_office_id(row):
    title = words(row.get("office_en") or office(row))
    title = title.removeprefix("assistant to the president and ")
    if title in {"senior advisor", "deputy assistant to the president and advisor"}:
        return None
    known = {
        "national security advisor": "nsa",
        "assistant to the president for economic policy and director of the national economic council": "nec_director",
        "deputy chief of staff for policy and homeland security advisor": "homeland_security_advisor",
        "정책부비서실장 국토안보보좌관": "homeland_security_advisor",
        "homeland security advisor": "homeland_security_advisor",
    }
    # Topical payroll IDs include the person's name. The payroll title identifies the position.
    source_id = row.get("id") if not row.get("rank") else None
    key = source_id or known.get(title) or title.replace(" ", "-") or office(row)
    return f"staff:{key}" if key else None


def build_directory(usa, congress, config, today, *, official=(), catalog=None, senate_ended=False):
    result = {}

    def register(name, group, role, source_url=None, as_of=None, details=None):
        name = PREFIX.sub("", name or "").strip()
        if not name or not role:
            return
        key = name_key(name)
        props = {**config["aliases"].get(key, {}), **(details or {})}
        person_id = props.get("id", key)
        person = result.setdefault(person_id, {
            "name": name,
            "label": props.get("label", name),
            "names": [],
            "mentions": props.get("mentions", []),
            "roles": [],
        })
        person["names"] = list(dict.fromkeys([*person["names"], name, *props.get("names", [])]))
        if not any(item["group"] == group and item["role"] == role for item in person["roles"]):
            person["roles"].append({
                "group": group, "role": role, "source_url": source_url, "as_of": as_of,
            })

    executive = usa.get("executive_live") or {}
    official_cabinet = "https://www.whitehouse.gov/administration/cabinet/"
    covered = {row["office_id"] for row in official}
    portfolios = {title: key for key, row in (catalog or {}).items() for title in row.get("cabinet_roles", [])}
    core_keys = {"대통령": "president", "부통령": "vice_president"}
    for field, group in (("core", "executive"), ("cabinet", "cabinet")):
        for row in executive.get(field, []):
            title = office(row)
            key = (core_keys if group == "executive" else portfolios).get(title.removesuffix(" (직무대행)"))
            if f"{group}:{key}" in covered or title in {"백악관 비서실장", "부통령 비서실장"}:
                continue
            register(row.get("name_en"), group, office(row),
                     row.get("official_url") or official_cabinet, executive.get("generated_at"))

    for row, group, title, as_of in white_house_staff(usa):
        if staff_office_id(row) not in covered:
            register(row.get("name_en"), group, title, row.get("official_url"), as_of)

    congress_summary = usa.get("ui_ready", {}).get("congress", {})
    senate = congress.get("chambers", {}).get("senate", {}).get("current") or {}
    use_current = senate.get("checked_on", "9999") <= today < senate.get("ends_before", "")
    for row in congress_summary.get("floor_leadership", []):
        chamber = row.get("chamber")
        if chamber not in {"house", "senate"} or (chamber == "senate" and (use_current or senate_ended)):
            continue
        if f"{chamber}:{row.get('office', '').removeprefix('senate_').removeprefix('house_')}" in covered:
            continue
        source = ("https://clerk.house.gov/Members/ViewLeadership" if chamber == "house"
                  else "https://www.senate.gov/senators/leadership.htm")
        role = HOUSE_OFFICES.get(row.get("office", "").removeprefix("senate_")) or row.get("title")
        register(row.get("name"), chamber, role, source)
    if use_current:
        for row in senate.get("leaders", []):
            matching_seat = any(
                seat["group"] == "senate" and (
                    seat.get("bioguide_id") == row.get("bioguide_id") and seat.get("bioguide_id")
                    or seat["role"] == row["title"]
                ) for seat in official
            )
            if matching_seat:
                continue
            register(row.get("name"), "senate", row.get("title"),
                     row.get("source_url") or senate.get("leadership_url"), senate["checked_on"])

    for row in official:
        for role in [row["role"], *row.get("alternate_roles", [])]:
            register(row["name"], row["group"], role, row["source_url"], row.get("as_of") or row.get("since"),
                     {"id": row["person_id"]})

    for row in config.get("supplemental", []):
        for name, role in row.get("officers", []):
            register(name, row["group"], role, row["source_url"], row["as_of"])
        if row.get("name"):
            register(row["name"], row["group"], row["role"], row["source_url"], row["as_of"], row)

    return result


def load_roster_inputs(data_dir=ROSTER_DIR):
    board = json.loads((data_dir / "elections_board_v1.json").read_text(encoding="utf-8"))
    usa = next(row for row in board["countries"] if row["iso3"] == "USA")
    congress = json.loads((data_dir / "usa_congress_dashboard_v1.json").read_text(encoding="utf-8"))
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    return usa, congress, config


def build_matcher(directory):
    rules = {}
    for person_id, person in directory.items():
        if person_id in {"trump", "witkoff"}:
            continue
        person_names = {words(name) for name in person["names"]}
        if any(role["group"] == "central_bank" for role in person["roles"]):
            person_names.update(words(name_key(name)) for name in person["names"])
        variants = person_names | {words(alias) for alias in person["mentions"]}
        for name in person_names:
            parts = name.split()
            if len(parts) == 2 and len(parts[0]) > 1:
                variants.add(re.escape(parts[0]) + r" (?:[a-z] )?" + re.escape(parts[1]))
        if variants:
            rules[person_id] = re.compile(r"\b(?:" + "|".join(sorted(variants)) + r")\b")

    def match(title, excerpt):
        content = words(f"{title} {excerpt}")
        return [
            {"id": person_id, "match": "mention"}
            for person_id, rule in rules.items() if rule.search(content)
            and (person_id != "john-williams" or "john c williams" in content or FED_CONTEXT.search(content))
        ]

    return match


def watch_sources(directory, sources):
    pinned = {source.get("track") for source in sources}
    pinned.update(person for source in sources for person in source.get("tracks", []))
    grouped = {}
    for key, row in directory.items():
        if key in pinned or not row["roles"]:
            continue
        grouped.setdefault(row["roles"][0]["group"], []).append(key)
    for group, keys in grouped.items():
        batch_size = 5
        for offset in range(0, len(keys), batch_size):
            selected = keys[offset:offset + batch_size]
            terms = []
            for key in selected:
                row = directory[key]
                terms.extend(name_key(name).replace("-", " ") for name in row["names"])
                terms.extend(alias for alias in row["mentions"] if " " in alias)
            query = " OR ".join(f'"{name}"' for name in dict.fromkeys(terms))
            yield {
                "id": f"people-{group}-{offset // batch_size + 1}",
                "label": f"{GROUP_LABELS[group]} 인물 보도 {offset // batch_size + 1}",
                "group": "media",
                "kind": "news",
                "tracks": selected,
                "query": f"{query} when:30d",
            }
