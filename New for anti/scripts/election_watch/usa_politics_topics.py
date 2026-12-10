"""Explainable topic rules for the U.S. politics feed."""

import re
from politics_office_terms import has_current_title

TOPICS = {
    "domestic": ("미국 국내 정치", [
        r"midterms?|elections?|electoral|redistricting|ballot|voter[s]?",
        r"congress(?:ional)? oversight|executive privilege[s]?|federal agencies|government shutdown",
        r"immigration|deport(?:ation|ations|ed)|asylum|citizenship|border enforcement",
        r"supreme court|federal courts?|judicial|justice department|capital sentences?|death penalty",
        r"affordable care act|healthcare|health care|medicare|medicaid|public health",
        r"education department|civil rights|gun control|domestic policy",
        r"nominations?|appointments?|press secretary|chief of staff|white house staffing|pardon[s]?",
        r"republican(s| party)|democrat(s|ic party)|dnc|rnc|gop",
        r"senate|lawmakers|congress|house of representatives|house votes?",
        r"historic landmarks?|geographic features|national monuments?",
    ]),
    "finance": ("경제·금융", [
        r"federal reserve|interest rates?|rate cuts?|monetary policy|treasury yields?",
        r"inflation|consumer prices|price pressures|affordability|cost of living",
        r"budget deficits?|federal budget|appropriations?|fiscal|government spending|tax(?:es| cuts?| credits?| rates?)?",
        r"treasury(?: secretary| department| bonds)?|debt ceiling|national debt",
        r"minister of finance|finance ministers?|chancellor of the exchequer|illicit finance|money laundering|financial system",
        r"economic growth|gdp|unemployment|jobs(?: report| act)?|labou?r market|payrolls",
        r"asset acquisitions?|deal to buy [^.;]{1,60} assets|equity stake[s]?|share swap[s]?",
        r"financial markets?|stock markets?|market volatility|securit(?:y|ies) and exchange commission",
        r"banking|bank regulation|cryptocurrency|digital assets|stablecoins",
        r"energy costs?|energy prices?|gas(?:oline)? prices?|oil prices?",
    ]),
    "security": ("외교·안보", [
        r"military|national security|defen[cs]e policy|department of (?:defense|war)|secretary of (?:defense|war)|pentagon|armed forces",
        r"director of national intelligence|odni|national intelligence program|intelligence authorization act|combined space operations",
        r"airstrikes?|missiles?|invasion|nuclear|counterterrorism|terrorism|military aid",
        r"war in (?:ukraine|iran|gaza)|(?:ukraine|iran|gaza) war|russia.ukraine war|cease.?fire|hostages?",
        r"peace (?:talks?|negotiations?|deals?|plan|process)|(?:ukraine|gaza|iran) (?:talks?|negotiations?)",
        r"monroe doctrine|foreign policy|foreign relations|foreign ministers?|diploma(?:cy|tic)|(?:special |u\.s\. |trump )?envoys?",
        r"nato|security guarantees|intelligence briefing|classified briefing|counterintelligence",
        r"ukrain(?:e|ian(?:s)?)|gaza|iran(?:ian)?|russia(?:n)?|kremlin|lukoil",
        r"sanctions?|arms sales|arms controls?|export controls?",
    ]),
    "religion": ("종교·신앙", [
        r"(?:religious|religion|faith)[ -](?:freedom|liberty|exercise|expression|exemption[s]?|accommodation[s]?|discrimination|persecution|rights|outreach)",
        r"freedom of (?:religion|worship)|free exercise of religion|religious liberty commission|white house faith office",
        r"(?:separation of )?church[ –-](?:and[ –-])?state|establishment clause|school prayer|ten commandments",
        r"christian nationalist[s]?|christian nationalism|christian(?:s|ity)?|evangelical[s]?|catholic[s]?|muslim[s]?|jewish|hindu[s]?|sikh[s]?|buddhist[s]?",
        r"religious (?:schools?|education|left|right|conservatives?)|faith facts|faith[ -]based (?:groups?|organizations?|polic(?:y|ies)|schools?)|(?:faith|religious) voters?|voters of faith",
        r"mosques?|synagogues?|churches|houses? of worship|clergy|bishops?|archbishops?|rabbis?|imams?",
        r"hanukkah|chanukah|ramadan|eid(?: al[ -](?:fitr|adha))?|diwali|passover|yom kippur|rosh hashanah|reformation day",
        r"(?:message|statement|greetings?|observance) (?:for|on|of) (?:christmas|easter)|christmas (?:mass|service|greetings?)|easter (?:service|greetings?)|merry christmas",
    ]),
    "trade": ("통상·산업", [
        r"tariffs?|customs duties|trade deals?|trade negotiations?|trade agreements?",
        r"section 232|section 301|usmca|wto|ustr|trade representative",
        r"import duties|export controls?|anti.?dumping|countervailing|trade barriers",
        r"supply chains?|critical minerals?|manufacturing|industrial policy|permitting reform",
        r"federal contracting|federal contractors?|procurement|industrial base",
    ]),
}
TOPIC_LABELS = {key: label for key, (label, _) in TOPICS.items()} | {"unclassified": "미분류"}
RULES = {
    key: [re.compile(rf"\b(?:{term})\b", re.I) for term in terms]
    for key, (_, terms) in TOPICS.items()
}
INSTITUTION_RULES = {
    "white_house": re.compile(
        r"\b(?:white house|oval office|trump administration|biden administration|"
        r"(?:u\.s\. |us )?president trump|executive orders?|executive office of the president|"
        r"treasury secretary|secretary of the treasury|u\.s\. treasury|secretary of state|u\.s\. department of state)\b", re.I
    ),
    "treasury": re.compile(
        r"\b(?:u\.s\. treasury|treasury department|treasury secretary|secretary of the treasury)\b", re.I
    ),
    "state_department": re.compile(
        r"\b(?:state department|u\.s\. department of state)\b",
        re.I,
    ),
    "house": re.compile(
        r"\b(?:(?:u\.s\. |us )house|house of representatives|house (?:committee|panel|judiciary|"
        r"republicans|democrats|speaker|leadership|floor|votes?|passes|passed|rejects|approves))\b", re.I
    ),
    "senate": re.compile(r"\b(?:senate|u\.s\. senators?|us senators?)\b", re.I),
    "congress": re.compile(r"\b(?:congress|congressional|capitol hill|lawmakers on capitol hill)\b", re.I),
}
NON_FEDERAL_CHAMBERS = re.compile(
    r"\b(?:(?:[A-Z][a-z]+ )?state (?:house and senate|house|senate)|"
    r"(?:Canadian|French|Brazilian|Philippine|Australian|Mexican|Italian) senate)\b", re.I
)

OTHER_TRUMP_NAMES = re.compile(
    r"\b(?:(?:Melania|Ivanka|Eric|Barron|Tiffany|Lara|Mary|Vanessa) Trump\b|Donald Trump Jr\.?)"
    r"|\bTrump (?:Organization|Tower|International|Accounts)\b",
    re.I,
)

PEOPLE = {
    "trump": ("도널드 트럼프", re.compile(r"\b(?:Donald\s+(?:J\.\s+)?Trump|(?:President\s+)?Trump)\b", re.I)),
    "witkoff": ("스티브 위트코프", re.compile(r"\b(?:(?:Steve|Steven)\s+)?Witkoff\b", re.I)),
}


def classify(title, excerpt="", kind="news", *, rules_by_topic=RULES):
    scores = {}
    for key, rules in rules_by_topic.items():
        headline = [m.group().lower() for rule in rules if (m := rule.search(title))]
        context = [m.group().lower() for rule in rules if (m := rule.search(excerpt))]
        # Headline evidence carries more weight than references in the release body.
        # An unsupported topic cannot accumulate extra points from a long excerpt.
        score = len(headline) * 4 + min(len(context), 3)
        if headline or len(context) >= 2:
            scores[key] = {
                "topic": key,
                "score": score,
                "evidence": list(dict.fromkeys(headline + context))[:4],
            }

    if kind == "congressional_record":
        return [{"topic": "domestic", "evidence": ["Congressional Record"]}]
    ranked = sorted(scores.values(), key=lambda row: (
        -row["score"], row["topic"] != "religion", row["topic"],
    ))
    if not ranked:
        return [{"topic": "unclassified", "evidence": []}]
    keep = [ranked[0], *(row for row in ranked[1:] if row["score"] >= 4
                         and row["score"] * 2 >= ranked[0]["score"])][:3]
    return [{"topic": row["topic"], "evidence": row["evidence"]} for row in keep]


def institutions_for(title, declared=()):
    headline = NON_FEDERAL_CHAMBERS.sub("", title)
    scopes = [*declared, *(key for key, rule in INSTITUTION_RULES.items() if has_current_title(rule, headline))]
    if any(key in scopes for key in ("house", "senate")):
        scopes.append("congress")
    return list(dict.fromkeys(scopes))


def people_for(title, excerpt, group, kind, signed_by_trump=False):
    people = []
    trump = PEOPLE["trump"][1]
    witkoff = PEOPLE["witkoff"][1]
    if signed_by_trump:
        people.append({"id": "trump", "match": "issuer"})
    elif trump.search(OTHER_TRUMP_NAMES.sub("", title)) or (group != "media" and re.search(
        r"\b(?:Donald (?:J\. )?Trump|President Trump)\b", OTHER_TRUMP_NAMES.sub("", excerpt), re.I
    )):
        people.append({"id": "trump", "match": "mention"})
    elif group == "white_house" and kind in {"nomination", "law_signed"} and re.search(
        r"\bthe president (?:sent|nominated|signed)\b", excerpt, re.I
    ):
        people.append({"id": "trump", "match": "issuer"})
    if witkoff.search(title) or re.search(r"\b(?:Steve|Steven) Witkoff\b", excerpt, re.I):
        people.append({"id": "witkoff", "match": "mention"})
    return people
