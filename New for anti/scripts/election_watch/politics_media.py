"""Shared press disclosure and Federal Reserve search for country briefings."""

import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

CONFIG = Path(__file__).with_name("config") / "politics_press.json"
FED_INSTITUTION = {"label": "미 연방준비제도(Fed)", "group": "independent",
                   "official_url": "https://www.federalreserve.gov/feeds/feeds.htm"}
FED_NAME = re.compile(r"\b(?:federal reserve(?: system)?|fomc|réserve fédérale(?: américaine)?)\b", re.I)
FED_SHORT = re.compile(r"\b(?:Fed|FED)\b")
FED_FALSE_POSITIVE = re.compile(r"\bFed up\b")


@lru_cache(maxsize=1)
def press_profiles():
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def references_fed(text):
    return bool(FED_NAME.search(text) or FED_SHORT.search(FED_FALSE_POSITIVE.sub("", text)))


def press_config(config, country, publishers_key):
    profile = press_profiles()[country]
    outlets = profile["outlets"]
    names = {domain: entry["label"] for domain, entry in outlets.items()}
    publishers = config[publishers_key]
    publishers = {**publishers, **names} if isinstance(publishers, dict) else list(dict.fromkeys([*publishers, *names]))
    sources = list(config["sources"])
    sides = ({"left", "center_left"}, {"right", "center_right"}, {"center", "public", "business", "wire"})
    groups = [(suffix, label, [domain for domain, entry in outlets.items() if entry["perspective"] in perspectives])
              for suffix, label, perspectives in zip(("left", "right", "reference"), ("진보권", "보수권", "종합·전문"), sides)]
    # 성향 근거가 없는 매체는 성향을 추측하지 않고 매체 종류로 묶어 찾는다. 화면에는 근거 미등록으로 남는다.
    groups += [(row["id"], row["label"], row["domains"]) for row in profile.get("media_types", ())]
    for suffix, label, domains in groups:
        if not domains:
            continue
        sites = " OR ".join(f"site:{domain}" for domain in domains)
        for subject, query in (("politics", profile["politics"]), ("fed", profile["fed"])):
            fed = subject == "fed"
            sources.append({
                "id": f"press-{subject}-{suffix}", "label": f"{'미 연준' if fed else '정치'} · {label} 보도",
                "query": f"({query}) ({sites}) when:30d", "media": True, "group": "media", "kind": "news",
                "allowed_publishers": domains,
                **({"requires_fed": True, "requires_institution": "federal_reserve"} if fed else {}),
            })
    if country != "USA":
        sources.extend({
            "id": key, "label": label, "kind": kind, "url": f"https://www.federalreserve.gov/feeds/{filename}",
            "institution": "federal_reserve",
        } for key, label, kind, filename in (
            ("fed-monetary", "미 연준 통화정책 발표", "agency_release", "press_monetary.xml"),
            ("fed-speeches", "미 연준 연설·의회 증언", "remarks", "speeches_and_testimony.xml"),
        ))
    return {**config, publishers_key: publishers, "sources": sources}


def press_snapshot(payload):
    outlets = press_profiles()[payload["country"]]["outlets"]
    institutions = payload.get("executive_institutions", {})
    items = []
    labels = {entry["label"].casefold(): domain for domain, entry in outlets.items()}
    for row in payload["items"]:
        if row.get("stream") != "news" and row.get("group") != "media":
            items.append(row)
            continue
        domain = (row.get("publisher_domain") or
                  (urlsplit(row.get("url", "")).hostname or "").removeprefix("www."))
        if domain in {"", "news.google.com"}:
            domain = labels.get(row["publisher"].casefold(), "")
        entry = outlets.get(domain, {})
        if row.get("kind") == "opinion":
            entry = entry.get("opinion") or ({} if entry.get("news_only") else entry)
        scopes = row.get("institutions", [])
        if references_fed(row["title"]) and "federal_reserve" not in scopes:
            scopes = [*scopes, "federal_reserve"]
        items.append({**row, "institutions": scopes, "publisher_domain": domain,
                      "press_perspective": entry.get("perspective", "unrated"),
                      "press_basis": entry.get("basis"), "press_source_url": entry.get("url")})
    return {**payload, "items": items,
            "executive_institutions": {"federal_reserve": FED_INSTITUTION, **institutions}}
