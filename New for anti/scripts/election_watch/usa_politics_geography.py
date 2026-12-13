"""Country and policy-region labels for US foreign affairs coverage."""

import json
import re
from pathlib import Path

CATALOG = json.loads((Path(__file__).parent / "config/usa_politics_foreign_geography.json").read_text(encoding="utf-8"))
COUNTRIES = CATALOG["countries"]
REGIONS = CATALOG["regions"]
TOPICS = {"security", "trade", "sanctions"}
MATCH_RANK = {"mentioned": 0, "route_or_market": 1, "counterpart": 2}
FOREIGN_OFFICES = {"state_department", "defense", "ustr", "treasury", "commerce", "nsc", "dni", "cia"}
LOWER_POLICY = re.compile(r"defen[cs]e|foreign|diploma|tariff|sanction|trade|export|energy|delegation|ambassador|military|bilateral|geopoliti", re.I)
DIRECT_BEFORE = re.compile(
    r"\b(?:met|meet(?:s|ing)?|speak(?:s|ing)?|spoke|talks|negotiat\w+|consult\w+|cooperat\w+|partnership|"
    r"agreement|deal|relations|coordinat\w+)\s+with\s+(?:(?:the|top|senior|acting)\s+){0,2}$|"
    r"\b(?:visit(?:ed|s|ing)?|travel(?:s|led|ed|ing)?\s+to|trip\s+to|visit\s+to|host(?:s|ed|ing)?|"
    r"address(?:ed|es)?\s+(?:the\s+)?future\s+of|warn(?:s|ed)?|tell(?:s)?|told|urge(?:s|d)?|sanction(?:s|ed)?|tariffs?\s+(?:on|against)(?:\s+imports?\s+from)?|section (?:232|301) action (?:against|regarding))\s+(?:the\s+)?$", re.I
)
DIRECT_AFTER = re.compile(
    r"^(?:['’]s)?\s+(?:foreign minister|trade minister|defen[cs]e minister|foreign ministry|"
    r"delegation|counterpart|officials?|government|president|prime minister|ambassador)\b", re.I
)
ROUTE = re.compile(
    r"\b(?:exports?|shipments?|gas|oil|pipelines?|energy|routes?|ship|deliver)(?:\s+[\w-]+){0,4}\s+"
    r"(?:to|via|through|across|into|toward)\s+(?:the\s+)?$", re.I
)
BILATERAL = re.compile(
    r"\b(?:u\.s\.|us|united states|washington)\s*(?:[-–—]|and|with)\s*(?:the\s+)?$", re.I
)
DIPLOMATIC_VERB = re.compile(r"\b(?:hold|sign|reach|agrees?|agree|launch|announce|meet|meetings?|deal|agreement|relations|trade|defen[cs]e|negotiat\w+)\b", re.I)
PRESIDENTIAL_TARGET = re.compile(r"\bTrump\b.{0,48}\b(?:tells?|told|urges?|warns?)\b", re.I)
REGIONAL_CONTEXT = re.compile(r"policy|strategy|initiative|affairs|dialogue|summit|cooperation|ministerial|diploma|security|partnership", re.I)


def alias_index(rows):
    result = {}
    for key, (_, _, aliases) in rows.items():
        for alias in aliases:
            if len(alias) >= 3 or alias in {"EU", "UK"}:
                result.setdefault(alias if alias.isupper() else alias.casefold(), set()).add(key)
    return {alias: next(iter(keys)) for alias, keys in result.items() if len(keys) == 1}


ALIASES = alias_index(COUNTRIES)
SENSITIVE = {alias for alias in ALIASES if alias.isupper()}
GEOGRAPHY = re.compile(
    r"(?<!\w)(?:" + "|".join(
        rf"(?-i:{re.escape(alias)})" if alias in SENSITIVE else re.escape(alias)
        for alias in sorted(ALIASES, key=len, reverse=True)
    ) + r")(?!\w)", re.I,
)
REGION_RULE = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(x) for x in sorted(REGIONS, key=len, reverse=True)) + r"|C5\+1)(?!\w)", re.I)
REGION_BY_CASEFOLD = {key.casefold(): key for key in REGIONS}
REGION_BY_CASEFOLD["c5+1"] = "Central Asia"


def parents(region):
    while region:
        yield region
        region = CATALOG["parents"].get(region)


def policy_geography(title, excerpt="", *, topics=(), institutions=()):
    if not ({tag["topic"] for tag in topics} & TOPICS or set(institutions) & FOREIGN_OFFICES
            or LOWER_POLICY.search(title) or PRESIDENTIAL_TARGET.search(title)):
        return None
    evidence = {}
    other_regions = {}
    policy_regions = set()
    for field, text in (("headline", title), ("source_summary", excerpt[:1600])):
        for match in GEOGRAPHY.finditer(text):
            value = match[0]
            code = ALIASES.get(value) or ALIASES.get(value.casefold())
            before = text[max(0, match.start() - 105):match.start()]
            after = text[match.end():match.end() + 65]
            role = "mentioned"
            if ROUTE.search(before):
                role = "route_or_market"
            elif (DIRECT_BEFORE.search(before)
                  or (BILATERAL.search(before) and DIPLOMATIC_VERB.search(after))
                  or (DIRECT_AFTER.match(after) and DIPLOMATIC_VERB.search(before))):
                role = "counterpart"
            candidate = {"code": code, "role": role, "basis": field, "term": value}
            if code not in evidence or MATCH_RANK[role] > MATCH_RANK[evidence[code]["role"]]:
                evidence[code] = candidate
        for match in REGION_RULE.finditer(text):
            key = REGION_BY_CASEFOLD[match[0].casefold()]
            context = text[max(0, match.start() - 25):match.end() + 28]
            before = text[max(0, match.start() - 105):match.start()]
            if ROUTE.search(before):
                other_regions[key] = {"region": key, "role": "route_or_market", "basis": field, "term": match[0]}
            elif match[0] == "C5+1" or REGIONAL_CONTEXT.search(context):
                policy_regions.update(parents(key))
    for code, match in evidence.items():
        if match["role"] == "counterpart":
            policy_regions.update(parents(COUNTRIES[code][1]))
            policy_regions.update(region for region, members in CATALOG["policy_regions"].items() if code in members)
    if not evidence and not policy_regions and not other_regions:
        return None
    return {"countries": list(evidence.values()), "policy_regions": sorted(policy_regions), "related_regions": list(other_regions.values())}


def topics_with_geography(topics, geography, institutions):
    if not geography or any(topic["topic"] != "unclassified" for topic in topics):
        return topics
    targets = [country["term"] for country in geography["countries"] if country["role"] == "counterpart"]
    if not targets:
        return topics
    topic = "trade" if {"ustr", "commerce"} & set(institutions) else "security"
    return [{"topic": topic, "evidence": targets[:3]}]


def report_geography(row):
    targets = [code for code in row.get("countries", []) if code in COUNTRIES]
    if not targets:
        return None
    return {
        "countries": [{"code": code, "role": "counterpart", "basis": "report_catalog",
                       "term": COUNTRIES[code][0]} for code in targets],
        "policy_regions": sorted({parent for code in targets for parent in parents(COUNTRIES[code][1])}
                                 | {region for region, members in CATALOG["policy_regions"].items()
                                    if any(code in members for code in targets)}),
        "related_regions": [],
    }


def publish_geography(payload):
    items = []
    for row in payload["items"]:
        if not row.get("foreign_policy"):
            geography = policy_geography(row["title"], topics=row["topics"], institutions=row["institutions"])
            if geography:
                row = {**row, "foreign_policy": geography,
                       "topics": topics_with_geography(row["topics"], geography, row["institutions"])}
        items.append(row)
    reports = [{**row, "foreign_policy": geography} if (geography := report_geography(row)) else row
               for row in payload.get("major_reports", [])]
    return {**payload, "items": items, "major_reports": reports, "foreign_policy_labels": {
        "countries": {code: values[0] for code, values in COUNTRIES.items()}, "regions": REGIONS,
        "parents": CATALOG["parents"],
    }}
