"""Collect Chinese politics briefings and dated official changes of office."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urljoin, urlsplit
from zoneinfo import ZoneInfo
from xml.etree.ElementTree import ParseError

from opencc import OpenCC

from politics_office_terms import is_in_term, office_scopes, person_terms, reconcile_terms
from refresh_gbr_politics_news import merge_coverage
from refresh_usa_politics_news import WINDOW_DAYS, body_text, clean_url, feed_entries, fetch, host, latest, utc, write_snapshot

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "public/data"
SCHEMA = "chn_politics_news_v1"
BEIJING = ZoneInfo("Asia/Shanghai")
SIMPLIFY = OpenCC("t2s")
DATE = re.compile(r"(20\d{2})[-/]?(\d{2})[-/]?(\d{2})")
PAN_BASIS = "대만의 범람(국민당 계열)·범록(민진당 계열) 편집 성향에 대한 매체 단위 연구"
PAN_SOURCE = "https://www.tandfonline.com/doi/full/10.1080/17512786.2022.2110928"
TOPICS = {
    "domestic": ("중국 국내 정치", r"政治局|全会|人大|国务院|反腐|纪委|任免|处分|党纪|党组|党委|politburo"),
    "finance": ("경제·재정·통화", r"财政|预算|央行|人民银行|金融|货币|利率|债务|经济|通膨|inflation|monetary|stimulus"),
    "security": ("외교·안보", r"外交|国防|军委|解放军|台海|台湾|南海|制裁|安全|taiwan|defen[cs]e|military"),
    "trade": ("통상·산업", r"贸易|关税|商务部|出口|稀土|供应链|产业|半导体|trade|tariff|semiconductor"),
}
INSTITUTIONS = {
    "ccp": ("중국공산당", r"中共中央|中共|政治局|总书记|politburo", "https://www.12371.cn/"),
    "state_council": ("국무원", r"国务院|政府工作报告|state council", "https://www.gov.cn/"),
    "npc": ("전국인민대표대회", r"全国人大|全国人民代表大会|人大常委会", "https://www.npc.gov.cn/"),
    "cmc": ("중앙군사위원회·군부", r"中央军委|中央军事委员会|解放军", "http://www.mod.gov.cn/"),
    "ccdi": ("중앙기율검사위원회", r"中央纪委|中央纪律检查委员会|中央纪委国家监委", "https://www.ccdi.gov.cn/"),
}
GROUPS = {"party": "공산당 지도부", "council": "국무원 지도부", "ministers": "국무원 부처장",
          "party_secretaries": "부처 당조·당위 서기",
          "npc": "전인대 지도부", "military": "중앙군사위원회", "bank": "인민은행 지도부"}
OFFICE_DOCUMENT = re.compile(r"^(?:中华人民共和国主席令|全国人民代表大会常务委员会(?:决定)?任免(?:名单)?|国务院任免国家工作人员)")
FORMER = re.compile(r"(?:前(?:任)?|原|卸任|时任|前中国|former\s+|ex[- ])$", re.I)
REPORT = re.compile(r"工作报告|调查报告|货币政策执行报告|金融稳定报告|白皮书|预算执行情况")
HAN = r"[\u3400-\u9fff]"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=16000)
def simplified(text):
    return SIMPLIFY.convert(text).casefold()


def article_date(text):
    match = DATE.search(text)
    if not match:
        return None
    try:
        return datetime(*(int(part) for part in match.groups()), tzinfo=BEIJING).astimezone(timezone.utc)
    except ValueError:
        return None


class SourceHTML(HTMLParser):
    """Extract only explicit links and paragraphs from public source pages."""

    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.links, self.paragraphs = [], []
        self.link = self.paragraph = None
        self.text = []
        self.feed(raw.decode("utf-8-sig", errors="replace"))

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            attrs = dict(attrs)
            self.link = (attrs.get("href") or "", attrs.get("title") or "", [])
        elif tag == "p":
            self.paragraph = []

    def handle_data(self, data):
        self.text.append(data)
        if self.link is not None:
            self.link[2].append(data)
        if self.paragraph is not None:
            self.paragraph.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.link is not None:
            url, title, parts = self.link
            self.links.append((url, " ".join((title or "".join(parts)).split())))
            self.link = None
        elif tag == "p" and self.paragraph is not None:
            self.paragraphs.append("".join(self.paragraph))
            self.paragraph = None


def official_records(source, reader):
    origin = source["url"]
    raw = reader(origin)
    if source.get("format") == "gov_json":
        payload = json.loads(raw)
        links = [(row["URL"], row["TITLE"], row["DOCRELPUBTIME"]) for row in payload]
    else:
        if source.get("format") == "gazette":
            # The current-issue pointer is a JS redirect, not the contents list.
            pointers = re.findall(rb"""location\.href\s*=\s*['"](\./20\d{2}/issue_\d+/)['"]""", raw)
            if pointers:
                origin = urljoin(origin, max(pointers).decode())
                raw = reader(origin)
        links = [(url, title, url) for url, title in SourceHTML(raw).links]
    seen = set()
    for href, title, stamp in links:
        raw_url = urljoin(origin, href)
        if host(raw_url) != host(origin):
            continue
        # NPC's public origin currently serves its document index via HTTP.
        url = clean_url(raw_url) if raw_url.startswith("https://") else raw_url
        path = urlsplit(url).path
        if not re.search(source["path"], path) or not title or url in seen:
            continue
        if source.get("titles") and not re.search(source["titles"], title):
            continue
        if source.get("format") == "gazette" and not article_date(stamp):
            article = reader(url).decode("utf-8", errors="replace")
            meta = re.search(r'<meta\s+name=["\'](?:pubtime|published|PubDate|firstpublishedtime)["\']\s+content=["\']([^"\']+)', article, re.I)
            stamp = meta[1] if meta else ""
        published = article_date(stamp)
        if published:
            seen.add(url)
            yield title, url, published, source["label"], ""


def press_plan(outlets):
    for domain, entry in outlets.items():
        if entry.get("english"):
            query, locale = 'China (Beijing OR Xi OR PBOC OR Taiwan OR "State Council")', ("en-US", "US", "US:en")
        elif entry.get("mainland"):
            query, locale = "习近平 OR 国务院 OR 全国人大 OR 政治局 OR 中国人民银行 OR 台海", ("zh-CN", "CN", "CN:zh-Hans")
        else:
            query, locale = "習近平 OR 中國國務院 OR 中共 OR 中國人民銀行 OR 台海", ("zh-TW", "TW", "TW:zh-Hant")
        hl, country, ceid = locale
        url = "https://news.google.com/rss/search?" + urlencode({
            "q": f"({query}) site:{domain} when:{WINDOW_DAYS}d", "hl": hl, "gl": country, "ceid": ceid,
        })
        yield {"id": f"press-{domain}", "label": entry["label"], "url": url, "domain": domain}
        if entry.get("english"):
            party_query = 'China (Politburo OR "Party secretary" OR "party leadership group")'
        elif entry.get("mainland"):
            party_query = '中央政治局 OR 中央组织部 OR 中共中央办公厅 OR 党组书记 OR 党组会议 OR 党委书记'
        else:
            party_query = '中共政治局 OR 中組部 OR 中共中央辦公廳 OR 黨組書記 OR 黨組會議 OR 中國黨委書記'
        party_url = "https://news.google.com/rss/search?" + urlencode({
            "q": f"({party_query}) site:{domain} when:{WINDOW_DAYS}d", "hl": hl, "gl": country, "ceid": ceid,
        })
        yield {"id": f"press-party-{domain}", "label": f"{entry['label']} · 당 지도부", "url": party_url, "domain": domain,
               "publisher": entry["label"], "require_party": True}



def press_records(source, reader):
    for entry in feed_entries(reader(source["url"])):
        title = body_text(entry, "title")
        url = clean_url(entry.findtext("{*}link") or "")
        published = utc(entry.findtext("{*}pubDate"))
        attribution = entry.find("{*}source")
        if attribution is None or host(url) != "news.google.com" or not urlsplit(url).path.startswith("/rss/articles/"):
            continue
        domain = host(attribution.get("url", ""))
        if domain != source["domain"] and not domain.endswith("." + source["domain"]):
            continue
        if title and published:
            title = title.removesuffix(" - " + (attribution.text or "").strip()).strip()
            if title not in {"详情页", "詳情頁", "首頁", "首页", "Home", ""}:
                yield title, url, published, source.get("publisher", source["label"]), domain


def seat(person, key, role, group, scope, title="", source_url=None):
    name = person.get("name_zh", "")
    if not name or person.get("status", "").startswith(("vacant", "removed", "expelled", "investigating", "fallen")):
        return None
    label = person.get("name_ko") or name
    return {"office_id": key, "person_id": simplified(name), "name": name, "label": label,
            "names": list(dict.fromkeys(filter(None, [name, label, person.get("name_en")]))),
            "role": role, "group": group, "institutions": [scope], "title_pattern": title,
            "source_url": source_url or person.get("source") or person.get("official_url"),
            "since": person.get("since")}


def party_holder(party, scope):
    value = party
    for key in scope["holder_path"].split("."):
        value = value.get(key, {})
    if "holder_role" in scope:
        return next((row for row in value if scope["holder_role"] in row.get("role_ko", "")), {})
    return value or {}


def department_party_scopes(departments):
    return {
        f"{dept['id']}-secretary": {
            "label": f"{dept['title_ko']} 당조·당위",
            "pattern": rf"{re.escape(dept['title_zh'])}(?:召开|举行)?(?:党组|党委)",
            "title": rf"{re.escape(dept['title_zh'])}(?:党组|党委)书记",
            "parent": dept["id"],
        }
        for dept in departments
        if (dept.get("party_group_secretary") or {}).get("organ") != "not_applicable"
    }


def office_reference(board, config):
    country = next(row for row in board["countries"] if row["iso3"] == "CHN")
    leaders = country["leadership"]
    party = leaders["party_state"]
    council = party["state_council"]
    party_scopes = {**config.get("party_scopes", {}), **department_party_scopes(council["constituent_departments"])}
    offices = [
        seat(party["general_secretary"], "ccp-chief", "총서기", "party", "ccp", "中共中央总书记|中共总书记"),
        seat(council["premier"], "premier", "국무원 총리", "council", "state_council", "国务院总理"),
    ]
    for person in party["politburo"]["active"]:
        offices.append(seat(person, "politburo-" + person.get("name_zh", ""), "중앙정치국 위원", "party", "ccp"))
    for key, label in (("vice_premiers", "국무원 부총리"), ("state_councilors", "국무위원")):
        for person in council[key]:
            if person.get("name_zh"):
                offices.append(seat(person, key + "-" + person.get("name_zh", ""), label, "council", "state_council"))
    for key, scope in party_scopes.items():
        if "holder_path" in scope:
            holder = party_holder(party, scope)
            offices.append(seat(holder, key, holder.get("title_ko") or scope["label"], "party", key, scope["title"]))
    for person in leaders["cmc"]["active_core"]:
        offices.append(seat(person, "cmc-" + person.get("name_zh", ""), person["title_ko"], "military", "cmc"))
    for item in config["additional_offices"]:
        offices.append(seat(item, item["id"], item["role"], item["group"], item["institution"], item.get("title", "")))
    templates = {}
    for department in council["constituent_departments"]:
        key, name = department["id"], department["title_zh"]
        minister = department.get("minister") or {}
        suffix = "行长" if key == "pbc" else "审计长" if key == "nao" else "主任" if name.endswith("委员会") else "部长"
        group = "bank" if key == "pbc" else "ministers"
        title = ("" if key == "nao" else name) + suffix
        row = seat(minister, key, department["title_ko"] + " 기관장", group, key, title)
        if row:
            offices.append(row)
        party_secretary = department.get("party_group_secretary") or {}
        party_key = f"{key}-secretary"
        if party_key in party_scopes:
            offices.append(seat(party_secretary, party_key, department["title_ko"] + " " + party_secretary.get("title_ko", "당서기"),
                                "party_secretaries", party_key, party_scopes[party_key]["title"]))
        templates[title] = {"office_id": key, "institution": key, "role": department["title_ko"] + " 기관장",
                            "group": group, "title": title}
    former = []
    for department in council["constituent_departments"]:
        previous = department.get("predecessor") or {}
        if previous.get("until") and previous.get("name_zh"):
            archived = seat({**previous, "status": "historical"}, department["id"],
                            department["title_ko"] + " 기관장", "ministers", department["id"])
            former.append({**archived, "source": "chn", "until": previous["until"]})
    return [row for row in offices if row], templates, leaders["as_of"], council["constituent_departments"], former


def appointment_events(records, templates, reader):
    titles = "|".join(re.escape(title) for title in sorted(templates, key=len, reverse=True))
    name = f"{HAN}{{2,5}}"
    patterns = {
        "remove": re.compile(rf"(?:^|[。；;、，])(?:决定)?免去(?P<name>{name})(?:同志)?的(?P<title>{titles})职务(?=[。；;、，]|$)"),
        "appoint": re.compile(rf"(?:^|[。；;、，])(?:决定)?任命(?P<name>{name}?)(?:同志)?为(?P<title>{titles})(?=[。；;、，]|$)"),
    }
    events, errors = [], []
    for title, url, published, _, _ in records:
        if not OFFICE_DOCUMENT.match(title):
            continue
        try:
            parsed = SourceHTML(reader(url))
        except (OSError, ValueError):
            errors.append(url)
            continue
        for paragraph in [*parsed.paragraphs, *parsed.text]:
            text = re.sub(r"\s+", "", paragraph)
            text = re.sub(r"^[一二三四五六七八九十]+、", "", text)
            for action, pattern in patterns.items():
                for match in pattern.finditer(text):
                    if match["name"].endswith("同志"):
                        continue
                    events.append({"action": action, "name": match["name"], "title": match["title"],
                                   "date": published.astimezone(BEIJING).date().isoformat(), "url": url})
    return events, list(dict.fromkeys(errors))


def office_history(reference, templates, as_of, events, previous=()):
    # Retain ended terms when a reviewed baseline absorbs previously published changes.
    baseline_history = []
    for term in previous:
        if term["since"] and term["since"] > as_of:
            continue
        baseline_history.append({**term, "until": term["until"] if term["until"] and term["until"] <= as_of else None})
    history = reconcile_terms(baseline_history, {"chn": {"status": "reference", "complete": True,
                              "offices": reference}}, as_of)
    identity = {row["person_id"]: row for row in reference}
    for event in sorted(events, key=lambda row: (row["date"], row["action"] != "remove", row["url"])):
        if event["date"] <= as_of or event["title"] not in templates:
            continue
        spec = templates[event["title"]]
        pid, key = simplified(event["name"]), spec["office_id"]
        active = next((row for row in history if row["office_id"] == key and not row["until"]), None)
        if event["action"] == "remove" and (not active or active["person_id"] != pid):
            continue
        if event["action"] == "appoint" and active and active["person_id"] == pid:
            continue
        known = identity.get(pid, {})
        next_row = seat({"name_zh": event["name"], "name_ko": known.get("label"), "since": event["date"]},
                        key, spec["role"], spec["group"], spec["institution"], spec["title"], event["url"])
        if known:
            next_row["names"] = known["names"]
        history = reconcile_terms(history, {"chn": {"status": "ok", "checked_offices": [key],
                                  "offices": [next_row] if event["action"] == "appoint" else []}}, event["date"])
    return history


def directory(terms):
    people = {}
    for row in terms:
        person = people.setdefault(row["person_id"], {"label": row["label"], "name": row["name"], "names": row["names"], "roles": []})
        if not row["until"]:
            person["roles"].append({"group": row["group"], "role": row["role"], "source_url": row.get("source_url"), "as_of": row["since"]})
    return people


def match_people(title, day, people, affiliations):
    text = simplified(title)
    named = {}
    for pid, person in people.items():
        for name in person["names"]:
            token = simplified(name)
            pattern = re.escape(token) if re.search(HAN, token) or not token.isascii() else rf"\b{re.escape(token)}\b"
            if re.search(pattern, text):
                named[pid] = {"id": pid, "match": "mention", "basis": "headline", "term": name}
                break
    candidates = defaultdict(set)
    for pid, terms in affiliations.items():
        for row in terms:
            if not row["title_pattern"] or not is_in_term(row, day):
                continue
            for hit in re.finditer(row["title_pattern"], text):
                if FORMER.search(text[:hit.start()]):
                    continue
                if any(old["office_id"] == row["office_id"] and not is_in_term(old, day)
                       for other in named if other != pid for old in affiliations[other]):
                    continue
                candidates[hit[0]].add(pid)
    for alias, ids in candidates.items():
        if len(ids) == 1:
            pid = next(iter(ids))
            named.setdefault(pid, {"id": pid, "match": "role", "basis": "headline", "term": alias})
    return list(named.values())


def item(record, source, people, affiliations, outlets, departments, party_scopes=None):
    title, url, published, publisher, domain = record
    text = simplified(title)
    day = published.astimezone(BEIJING).date().isoformat()
    matched = match_people(title, day, people, affiliations)
    direct = source.get("institution")
    party_scopes = party_scopes or {}
    explicit = {key for key, (_, pattern, _) in INSTITUTIONS.items()
                if any(not FORMER.search(text[:hit.start()]) for hit in re.finditer(pattern, text))}
    explicit.update(key for key, scope in party_scopes.items() if any(
        not FORMER.search(text[:hit.start()]) for hit in re.finditer(scope["pattern"], text)
    ))
    for dept in departments:
        if any(not FORMER.search(text[:hit.start()]) for hit in re.finditer(re.escape(dept["title_zh"]), text)):
            explicit.add(dept["id"])
    for person in matched:
        for office in affiliations[person["id"]]:
            if office["until"] and office["until"] <= day and not is_in_term(office, day):
                explicit.difference_update(office["institutions"])
    # A name-only match supports the person's timeline. A specific party body
    # requires wording from the headline so that concurrent offices stay distinct.
    current = set(office_scopes(matched, affiliations, day))
    scopes = current.difference(party_scopes) | explicit
    if scopes.intersection(party_scopes) or direct == "ccdi":
        scopes.add("ccp")
    if any(party_scopes.get(key, {}).get("parent") for key in scopes):
        scopes.add("ccp-party-groups")
    if direct == "ccdi":
        scopes.add("ccp-discipline")
    if direct:
        scopes.add(direct)
    if scopes.intersection(department["id"] for department in departments if department["id"] != "pbc"):
        scopes.add("state_council")
    kind = "news" if domain else source.get("kind", "agency_release")
    if not domain and OFFICE_DOCUMENT.match(title):
        kind = "nomination"
    elif direct == "ccp" and "讲话" in title:
        kind = "remarks"
    elif not domain and REPORT.search(title):
        kind = "report"
    stream = "news" if domain else "reports" if kind == "report" else "policy"
    key = f"{source['domain']}/{day}/{text}" if domain else re.sub(r"^http:", "https:", url)
    topics = [{"topic": key, "evidence": list(dict.fromkeys(re.findall(pattern, text)))}
              for key, (_, pattern) in TOPICS.items() if re.search(pattern, text)]
    result = {"id": sha256(key.encode()).hexdigest()[:20], "title": title, "url": url, "published_at": published.isoformat(),
              **({"document_date": day} if not domain else {}),
              "publisher": publisher, "group": "media" if domain else "congress" if direct == "npc" else "agencies",
              "source_ids": [source["id"]], "institutions": sorted(scopes), "topics": topics, "people": matched,
              "kind": kind, "stream": stream}
    if domain:
        perspective = outlets[source["domain"]]["perspective"]
        result.update(publisher_domain=domain, press_perspective=perspective)
        if perspective.startswith("taiwan_pan"):
            result.update(press_basis=PAN_BASIS, press_source_url=PAN_SOURCE)
    return result


def refresh(config, board, previous, now, reader=fetch, reports=()):
    reference, templates, as_of, departments, former = office_reference(board, config)
    party_scopes = {**config.get("party_scopes", {}), **department_party_scopes(departments)}
    sources = [*config["sources"], *press_plan(config["outlets"])]
    old_status = {row["id"]: row for row in previous.get("sources", [])}
    old_items = previous.get("items", []) + previous.get("major_reports", [])
    cutoff = now - timedelta(days=WINDOW_DAYS)

    def collect(source):
        try:
            records = list((press_records if "domain" in source else official_records)(source, reader))
            if not records and "domain" not in source:
                raise ValueError("No dated documents found")
            return source, [row for row in records if cutoff <= row[2] <= now], None
        except (OSError, ValueError, KeyError, TypeError, ParseError) as error:
            return source, [], str(error)

    with ThreadPoolExecutor(max_workers=6) as pool:
        collected = list(pool.map(collect, sources))
    if not any(rows for source, rows, error in collected if "domain" not in source):
        raise RuntimeError("No current official China documents collected. The previous snapshot was preserved.")
    events, errors = appointment_events(
        [row for source, rows, _ in collected if source["id"] in {"state-policy", "npc"} for row in rows
         if row[2].astimezone(BEIJING).date().isoformat() > as_of], templates, reader
    )
    all_events = {tuple(sorted(row.items())): row for row in [*previous.get("office_events", []), *events]}
    previous_terms = [
        {**row, "institutions": [row["office_id"]], "group": "party_secretaries"}
        if row["office_id"] in party_scopes and party_scopes[row["office_id"]].get("parent") else row
        for row in previous.get("office_terms", [])
    ]
    prior = {(row["office_id"], row["person_id"], row.get("since")): row
             for row in [*former, *previous_terms]}
    history = office_history(reference, templates, as_of, all_events.values(), prior.values())
    people, affiliations = directory(history), person_terms(history)
    statuses, items = [], {}
    for source, records, error in collected:
        key = source["id"]
        group = "media" if "domain" in source else "congress" if key == "npc" else "agencies"
        rows = [item(record, source, people, affiliations, config["outlets"], departments, party_scopes) for record in records]
        seen_ids = {row["id"] for row in rows}
        # Older links remain visible within the window, even if a source retracts or stops listing one.
        for old in old_items:
            if key not in old.get("source_ids", ()) or utc(old["published_at"]) < cutoff or old["id"] in seen_ids:
                continue
            record = (old["title"], old["url"], utc(old["published_at"]), old["publisher"], old.get("publisher_domain", ""))
            rows.append(item(record, source, people, affiliations, config["outlets"], departments, party_scopes))
        if source.get("require_party"):
            rows = [row for row in rows if row["institutions"] and set(row["institutions"]).intersection(party_scopes)]
        status = "stale" if error and rows else "unavailable" if error else "ok"
        statuses.append({"id": key, "label": source["label"], "feed_url": source["url"], "group": group, "status": status,
                         "last_success_at": old_status.get(key, {}).get("last_success_at") if error else now.isoformat(),
                         "item_count": len(rows), "institutions": [source["institution"]] if "institution" in source else []})
        if error:
            print(f"{key}: {error}")
        for row in rows:
            if row["id"] in items:
                merge_coverage(items[row["id"]], row)
            else:
                items[row["id"]] = row
    catalog = {key: {"label": label, "official_url": url} for key, (label, _, url) in INSTITUTIONS.items()}
    catalog.update({dept["id"]: {"label": dept["title_ko"], "official_url": (dept.get("minister") or {}).get("official_url")}
                    for dept in departments})
    catalog.update({key: {"label": scope["label"], "group": "party"} for key, scope in party_scopes.items()})
    configured = {source["id"]: source for source in config["sources"]}
    for notice in config.get("verified_notices", []):
        moment = article_date(notice["date"])
        if cutoff <= moment <= now:
            source = configured[notice["source"]]
            record = (notice["title"], notice["url"], moment, host(notice["url"]), "")
            row = item(record, source, people, affiliations, config["outlets"], departments, party_scopes)
            items.setdefault(row["id"], row)
    ordered = latest(items.values())
    major_reports = latest([*(row for row in ordered if row["stream"] == "reports"),
                            *(row for row in reports if "CHN" in row.get("countries", []))])
    office_status = "stale" if errors or not any(rows for s, rows, _ in collected if s["id"] == "npc") else "reference"
    return {"schema": SCHEMA, "country": "CHN", "updated_at": now.isoformat(), "window_days": WINDOW_DAYS,
            "topic_labels": {key: label for key, (label, _) in TOPICS.items()}, "executive_institutions": catalog,
            "sources": statuses, "items": [row for row in ordered if row["stream"] != "reports"],
            "major_reports": major_reports, "person_groups": GROUPS,
            "people_directory": people, "person_labels": {pid: row["label"] for pid, row in people.items()},
            "office_reference_as_of": as_of, "office_terms": history, "office_events": sorted(
                all_events.values(), key=lambda row: (row["date"], row["title"], row["action"], row["name"], row["url"])),
            "office_rosters": {"state_council": {"status": office_status, "checked_at": as_of,
                               "offices": [row for row in history if not row["until"]]}},
            "appointment_documents_unavailable": errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DATA / f"{SCHEMA}.json")
    args = parser.parse_args()
    try:
        previous = read_json(args.output) if args.output.exists() else {}
        payload = refresh(read_json(ROOT / "config/chn_politics_sources.json"),
                          read_json(DATA / "elections_board_v1.json"), previous, datetime.now(timezone.utc),
                          reports=read_json(DATA / "usa_politics_news_v1.json").get("major_reports", []))
        write_snapshot(args.output, payload)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(f"{len(payload['items'])} items and {len(payload['major_reports'])} reports")


if __name__ == "__main__":
    main()
