"""Build Russian political briefings from dated public offices and documents."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlencode, urljoin, urlsplit
from xml.etree.ElementTree import ParseError
from zoneinfo import ZoneInfo
from html.parser import HTMLParser

from politics_media import FED_INSTITUTION, references_fed
from politics_office_terms import is_in_term, person_terms, reconcile_terms
from refresh_gbr_politics_news import merge_coverage
from refresh_usa_politics_news import WINDOW_DAYS, body_text, clean_url, feed_entries, fetch, host, latest, utc, write_snapshot

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "public/data"
SCHEMA = "rus_politics_news_v1"
MOSCOW = ZoneInfo("Europe/Moscow")
ERRORS = (OSError, ValueError, KeyError, TypeError, ParseError)
GROUPS = {"executive": "대통령실·보좌진", "cabinet": "총리·부처", "duma": "국가두마",
          "council": "연방평의회", "parties": "주요 정당·원내 지도부",
          "military": "국방부·군 지휘부", "intelligence": "안전보장회의·정보기관", "bank": "중앙은행"}
TOPICS = {
    "domestic": ("러시아 국내 정치", r"госдум|совет федерации|выбор|кремл|губернатор|парламент|парти[яи]|duma"),
    "finance": ("경제·재정·통화", r"бюджет|инфляц|ключев.{0,4} ставк|рубл|экономик|налог|budget|inflation|rouble|ruble"),
    "security": ("외교·안보", r"дипломат|безопасност|оборон|санкци|переговор|nato|defen[cs]e|sanction|ceasefire"),
    "trade": ("통상·산업", r"экспорт|импорт|торговл|промышлен|нефт|торгов.{0,5} соглашен|trade|tariff|exports"),
    "defence_budget": ("국방예산·방산", r"оборон.{0,12} бюджет|национальн.{0,3} оборон|гособоронзаказ|военн.{0,8} расход|military spending|defen[cs]e budget|defen[cs]e spending"),
    "military_offices": ("군부 인사·조직", r"генеральн.{0,4} штаб|генштаб|назнач.{0,30}(?:министр|генерал|команд)|реформ.{0,12} армии|chief of the general staff"),
    "doctrine": ("안보전략·군사교리", r"военн.{0,8} доктрин|стратеги.{0,3} национальн.{0,4} безопас|military doctrine|national security strategy"),
    "intelligence": ("정보기관·안전보장회의", r"\b(?:свр|фсб|гру|совбез|fsb|svr|gru)\b|совет.{0,3} безопасности|внешн.{0,4} разведк|security council|foreign intelligence"),
}
INSTITUTIONS = {
    "kremlin": ("크렘린 대통령실", r"кремл|kremlin", "https://en.kremlin.ru/"),
    "government": ("러시아 정부", r"правительство россии|russian government", "https://government.ru/"),
    "duma": ("국가두마", r"госдум|государственн.{0,4} дум|state duma", "https://duma.gov.ru/"),
    "federation_council": ("연방평의회", r"совет.{0,3} федерации|federation council", "https://council.gov.ru/"),
    "party_ur": ("통합러시아", r"един(?:ая|ой) росси|united russia party", "https://er.ru/"),
    "party_kprf": ("러시아연방 공산당", r"\bкпрф\b", "https://kprf.ru/"),
    "party_ldpr": ("러시아 자유민주당", r"\bлдпр\b", "https://ldpr.ru/"),
    "party_sr": ("정의 러시아", r"справедлив.{0,3} росси", "https://spravedlivo.ru/"),
    "party_nl": ("새로운 사람들", r"новые люди", "https://newpeople.ru/"),
    "mod": ("국방부", r"минобороны|министерств.{0,3} обороны|russian defen[cs]e ministry", "https://mil.ru/"),
    "general_staff": ("총참모부", r"генштаб|генеральн.{0,4} штаб|general staff", None),
    "scrf": ("안전보장회의", r"совбез|совет.{0,3} безопасности|russian security council", "https://www.scrf.gov.ru/"),
    "fsb": ("연방보안국(FSB)", r"\b(?:фсб|fsb)\b|федеральн.{0,4} служб.{0,3} безопасности", "https://www.fsb.ru/"),
    "svr": ("대외정보국(SVR)", r"\b(?:свр|svr)\b|служб.{0,3} внешн.{0,4} разведки", "https://svr.gov.ru/"),
    "mil_intel": ("군 정보총국", r"\b(?:гру|gru)\b|главн.{0,4} разведывательн.{0,4} управлен", None),
    "gazette": ("러시아 전자관보", r"указ.{0,4} президента|официальн.{0,5} опубликован", "https://publication.pravo.gov.ru/"),
    "minfin": ("재무부", r"минфин|министерств.{0,3} финансов|russian finance ministry", "https://minfin.gov.ru/"),
    "mfa": ("외무부", r"\bмид\b|russian foreign ministry", "https://mid.ru/"),
    "cbr": ("러시아 중앙은행", r"банк.{0,3} россии|\bцб рф\b|russian central bank|bank of russia", "https://www.cbr.ru/"),
}
MILITARY = {"mod", "general_staff", "scrf", "fsb", "svr", "mil_intel"}
FORMER = re.compile(r"(?:бывш\w*|экс|ex|former|retired)[\s-]+(?:глава\s+|начальник\s+|министр\s+)?$", re.I)
EXPLICIT_APPOINTMENT = re.compile(r"\b(?:назначить|освободить)\s+", re.I)
OPERATIONS = re.compile(r"координат|геолокаци|в реальном времени|штабн.{0,4} карт|live (?:map|positions)|geolocat|target coordinates|real.time troop|точн.{0,4} (?:местоположен|позици)", re.I)
COMBAT_ONLY = re.compile(r"поразил|поражен|сообщил[оаи]?.{0,18}(?:удар|потер|уничтожен|перехват|атак)|заявил[оаи]?.{0,14}удар|зон[ае] действий|сводка|ходе специальной военной операции|за сутки|потери противника|оперативная обстановка|нанесен удар|перехвачено|battlefield update|frontline map", re.I)
PARTIES = {"единая россия": "party_ur", "кпрф": "party_kprf", "лдпр": "party_ldpr",
           "справедливая россия": "party_sr", "новые люди": "party_nl"}
MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def normalized(text):
    return " ".join(re.findall(r"[^\W_]+", text.casefold().replace("ё", "е")))


def holder_id(name):
    return "-".join(sorted(normalized(name).split()[:2]))


def local_day(moment):
    return moment.astimezone(MOSCOW).date().isoformat()


def as_date(value):
    iso = re.search(r"\b(20\d\d)-(\d\d)-(\d\d)\b", value)
    ru = re.search(r"\b(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(20\d\d)\b", value.casefold())
    numeric = re.search(r"\b(\d\d)\.(\d\d)\.(20\d\d)\b", value)
    try:
        if iso:
            day = datetime(*map(int, iso.groups()), tzinfo=MOSCOW)
        elif ru:
            day = datetime(int(ru[3]), MONTHS.index(ru[2]) + 1, int(ru[1]), tzinfo=MOSCOW)
        elif numeric:
            day = datetime(int(numeric[3]), int(numeric[2]), int(numeric[1]), tzinfo=MOSCOW)
        else:
            return None
        return day.astimezone(timezone.utc)
    except ValueError:
        return None


class Listings(HTMLParser):
    def __init__(self, raw):
        super().__init__(convert_charrefs=True)
        self.anchors = []
        self.visible = []
        self.text = []
        self.anchor = None
        self.feed(raw.decode("utf-8-sig", errors="replace"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "a":
            self.anchor = (attrs.get("href", ""), len(self.visible), [])
        elif tag == "time":
            self.visible.append(attrs.get("datetime", ""))

    def handle_data(self, data):
        value = " ".join(data.split())
        if value:
            self.visible.append(value)
            self.text.append(value)
            if self.anchor:
                self.anchor[2].append(value)

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor:
            self.anchors.append(self.anchor)
            self.anchor = None


def rss_records(source, reader):
    for entry in feed_entries(reader(source["url"])):
        link = entry.find("{*}link")
        published = utc(entry.findtext("{*}pubDate") or entry.findtext("{*}date") or entry.findtext("{*}published"))
        title = body_text(entry, "title")
        if link is None or not published or not title:
            continue
        url = urljoin(source["url"], link.get("href") or link.text or "")
        if "domain" in source:
            ref = entry.find("{*}source")
            domain = host(ref.get("url", "")) if ref is not None else ""
            if host(url) != "news.google.com" or not urlsplit(url).path.startswith("/rss/articles/"):
                continue
            allowed = source["domain"]
            if domain != allowed and not domain.endswith("." + allowed):
                continue
            title = title.removesuffix(" - " + (ref.text or "").strip())
            if source.get("fed") and not (references_fed(title) or re.search(r"ФРС|Федрезерв", title, re.I)):
                continue
        else:
            if host(url) != host(source["url"]):
                continue
            url = url.replace("http://", "https://", 1) if url.startswith("http://") else url
        if clean_url(url):
            yield title, clean_url(url), published


def html_records(source, reader):
    page = Listings(reader(source["url"]))
    matched = {}
    for href, position, parts in page.anchors:
        title = " ".join(parts)
        url = clean_url(urljoin(source["url"], href))
        if not url or host(url) != host(source["url"]) or not re.search(source["path"], urlsplit(url).path):
            continue
        if len(title) < 15 or url in matched:
            continue
        # Dated lists usually keep the publication stamp beside the link.
        nearby = page.visible[max(0, position - 2):position + len(parts) + 3]
        date = as_date(title) or as_date(url) or as_date(" ".join(nearby))
        if date:
            matched[url] = title, url, date
    if not matched:
        raise ValueError("No dated documents on this public listing")
    return matched.values()


def press_plan(outlets):
    broad = "Кремль OR Госдума OR правительство России OR Банк России OR Путин OR Совет Федерации"
    security = "Минобороны России OR Генштаб РФ OR Шойгу OR Белоусов OR Нарышкин OR Бортников OR Совбез РФ OR военный бюджет России"
    for domain, (label, rating) in outlets.items():
        is_english = domain in {"reuters.com", "apnews.com"}
        signals = ("Russia (Putin OR parliament OR central bank OR budget)", "Russia (defense ministry OR security council OR military budget OR Gerasimov)") if is_english else (broad, security)
        for category, query in zip(("politics", "security"), signals):
            params = {"q": f"({query}) site:{domain} when:{WINDOW_DAYS}d", "hl": "en-US" if is_english else "ru",
                      "gl": "US" if is_english else "RU", "ceid": "US:en" if is_english else "RU:ru"}
            yield {"id": f"press-{category}-{domain}", "label": label, "rating": rating, "domain": domain, "format": "rss",
                   "url": "https://news.google.com/rss/search?" + urlencode(params)}


def seat(office, role, institution, group, name, label, english, url, as_of=None):
    return {"office_id": office, "role": role, "institutions": [institution], "group": group,
            "name": name, "label": label or name, "names": list(filter(None, [name, english, label])),
            "person_id": holder_id(name), "source_url": url.replace("http://", "https://", 1) if url else None,
            "evidence_date": as_of}


def known_reference(config, personnel):
    ref = [seat(*entry) for entry in config["reference"]]
    duma = personnel["state_duma"]
    for row in personnel["presidential_administration"]["people"]:
        if not re.search(r"руководител|помощник|советник|пресс-секретарь", row["role"], re.I):
            continue
        if holder_id(row["name"]) not in {seat["person_id"] for seat in ref if seat["group"] == "executive"}:
            ref.append(seat("presidential-staff-" + holder_id(row["name"]), row["role"], "kremlin", "executive",
                            row["name"], None, None, personnel["presidential_administration"]["source_url"],
                            personnel["presidential_administration"]["source_as_of"]))
    for field, label in (("first_deputies", "국가두마 제1부의장"), ("deputies", "국가두마 부의장")):
        for row in duma["officers"][field]:
            ref.append(seat(field + "-" + holder_id(row["name"]), label, "duma", "duma", row["name"], None, None,
                            duma["officers"]["source_url"], duma["officers"]["elected"]))
    for row in duma["factions"]:
        party = PARTIES.get(normalized(row["name"]))
        name = row.get("leader")
        if party and name:
            ref.append(seat(party + "-floor", "국가두마 원내대표", party, "parties", name, None, None, duma["factions_url"]))
    for row in duma["committee_chairs"]["people"]:
        name = row.get("name_on_deputy_list") or row["name"]
        ref.append(seat("duma-committee-" + normalized(row["committee"]).replace(" ", "-"),
                        row["committee"], "duma", "duma", name, None, None, duma["committee_chairs"]["source_url"],
                        duma["committee_chairs"]["elected"]))
    council = personnel["federation_council"]
    for row in council["officers"]:
        name = row["name"]
        if not normalized(row["role"]).startswith("председатель"):
            ref.append(seat("council-" + holder_id(name), row["role"], "federation_council", "council", name,
                            None, None, council["source_url"], personnel["as_of"]))
    return ref


def name_patterns(row):
    for name in row["names"]:
        words = normalized(name).split()
        if len(words) < 2:
            continue
        for parts in (words[:2], list(reversed(words[:2]))):
            if any(len(part) < 3 for part in parts):
                continue
            yield rf"\b{re.escape(parts[0])}\s+{re.escape(parts[1])}\b"
        if re.search("[а-я]", name, re.I) and all(len(word) >= 4 for word in words[:2]):
            a, b = words[:2]
            stem = lambda word: word[:-1] if word[-1] in "аяйь" else word
            suffix = r"(?:а|у|ой|ым|ом|е|я|ю|ем|ы|и)?"
            yield rf"\b{re.escape(stem(a))}{suffix}\s+{re.escape(stem(b))}{suffix}\b"
            yield rf"\b{re.escape(stem(b))}{suffix}\s+{re.escape(stem(a))}{suffix}\b"


def people_index(history):
    result = {}
    for row in history:
        person = result.setdefault(row["person_id"], {"name": row["name"], "label": row["label"], "names": [], "roles": []})
        person["names"] = list(dict.fromkeys([*person["names"], *row["names"]]))
        if not row.get("until"):
            person["roles"].append({"role": row["role"], "group": row["group"], "source_url": row["source_url"],
                                    "as_of": row.get("evidence_date") or row.get("since")})
    return result


def normalize_news(title, date, source, patterns, terms, roles):
    text = normalized(title)
    found = {}
    for pid, pattern in patterns.items():
        if pattern and (hit := pattern.search(text)):
            found[pid] = {"id":pid,"match":"mention","basis":"headline","term":hit[0]}
    active = {row["office_id"]: row for rows in terms.values() for row in rows if is_in_term(row, date)}
    for office, pattern in roles.items():
        row = active.get(office)
        if not row:
            continue
        for hit in re.finditer(pattern, text, re.I):
            if FORMER.search(text[:hit.start()]):
                continue
            if any(old["office_id"] == office and old.get("until") and old["until"] <= date
                   for pid in found if pid != row["person_id"] for old in terms[pid]):
                continue
            found.setdefault(row["person_id"], {"id":row["person_id"],"match":"role","basis":"headline","term":hit[0]})
    direct = source.get("institution")
    scopes = {key for key, (_, pattern, _) in INSTITUTIONS.items()
              if any(not FORMER.search(text[:hit.start()]) for hit in re.finditer(pattern, text))}
    # A former title cannot keep attributing a named person to their prior institution.
    current_scopes = {institution for pid in found for row in terms[pid] if is_in_term(row, date)
                      for institution in row["institutions"]}
    for pid in found:
        scopes.difference_update(
            institution for row in terms[pid] if row.get("until") and row["until"] <= date for institution in row["institutions"]
        )
    scopes.update(current_scopes)
    if direct:
        scopes.add(direct)
    if scopes & MILITARY:
        scopes.add("military_security")
    if scopes & {"government", "mfa", "minfin", "mod", "kremlin"}:
        scopes.add("government")
    if scopes & {"duma", "federation_council"}:
        scopes.add("parliament")
    if any(value.startswith("party_") for value in scopes):
        scopes.add("party_leadership")
    if references_fed(title) or re.search(r"фрс|федрезерв", text):
        scopes.add("federal_reserve")
    return found, scopes


def accepted(title):
    if OPERATIONS.search(title):
        return False
    return not COMBAT_ONLY.search(title)


def make_item(title, url, published, source, patterns, terms, roles):
    people, scopes = normalize_news(title, local_day(published), source, patterns, terms, roles)
    press = "domain" in source
    if press and not scopes and not re.search(r"росси|путин|kremlin|russia", title, re.I):
        return None
    topics = [{"topic": topic, "evidence": list(dict.fromkeys(re.findall(pattern, normalized(title))))}
              for topic, (_, pattern) in TOPICS.items() if re.search(pattern, normalized(title))]
    if not topics and not scopes and press:
        return None
    dedup = f"{source['domain']}/{normalized(title)}" if press else url
    group = "media" if press else "congress" if source.get("institution") in {"duma", "federation_council"} else "agencies"
    kind = "news" if press else source.get("kind", "agency_release")
    row = {"id": sha256(dedup.encode()).hexdigest()[:20], "title":title,"url":url,"published_at":published.isoformat(),
           "kind":kind,"stream":"news" if press else "policy","group":group,"publisher":source["label"],
           "source_ids":[source["id"]],"institutions":sorted(scopes),"people":list(people.values()),"topics":topics}
    if press:
        row.update(publisher_domain=source["domain"], press_perspective=source["rating"])
    return row


APPOINTMENT_ROLES = {
    "defence-minister": r"министр(?:ом|а) обороны российской федерации",
    "foreign-minister": r"министр(?:ом|а) иностранных дел российской федерации",
    "finance-minister": r"министр(?:ом|а) финансов российской федерации",
    "chief-general-staff": r"начальник(?:ом|а) генерального штаба вооруженных сил российской федерации",
    "fsb-director": r"директор(?:ом|а) федеральной службы безопасности российской федерации",
    "svr-director": r"директор(?:ом|а) службы внешней разведки российской федерации",
}


def extract_appointments(title, url, date, text, people):
    if not re.match(r"(?:указ президента|о назначении|об освобождении|о министре|о директоре|о начальнике)", title, re.I):
        return []
    if host(url) not in {"publication.pravo.gov.ru", "kremlin.ru", "en.kremlin.ru"}:
        return []
    events = []
    for clause in re.split(r"[.;\n]", text.casefold().replace("ё", "е")):
        directive = EXPLICIT_APPOINTMENT.search(clause)
        if not directive:
            continue
        for office, condition in APPOINTMENT_ROLES.items():
            position = re.search(condition, clause)
            if not position or position.start() <= directive.end():
                continue
            name = normalized(clause[directive.end():position.start()])
            if not re.fullmatch(r"[а-я-]+ [а-я-]+(?: [а-я-]+)?", name):
                continue
            candidates = [pid for pid, person in people.items() if any(re.search(p, name) for p in name_patterns(person))]
            op = "remove" if directive[0].strip() == "освободить" else "appoint"
            events.append({"office_id":office,"date":date,"action":op,"name_as_printed":name,
                           "person_id":candidates[0] if len(candidates) == 1 else None,"source_url":url})
    return events


def apply_events(history, events, lookup, today):
    for event in sorted(events, key=lambda e: (e["date"], e["action"] != "remove", e["source_url"])):
        # A reference/source showing a review date after this notice already supersedes it.
        key = event["office_id"]
        active = next((row for row in history if row["office_id"] == key and not row.get("until")), None)
        if not event.get("person_id") or event["date"] > today:
            continue
        if active and ((active.get("since") or "") > event["date"] or (active.get("evidence_date") or "") > event["date"]):
            continue
        if event["action"] == "remove":
            if not active or active["person_id"] != event["person_id"]:
                continue
            offices = []
        else:
            if active and active["person_id"] == event["person_id"]:
                continue
            spec = active or next((row for row in history if row["office_id"] == key), None)
            if not spec:
                continue
            holder = lookup[event["person_id"]]
            offices = [{**spec, **{field: holder[field] for field in ("name","label","names")},
                        "person_id":event["person_id"],"source_url":event["source_url"],"since":event["date"],
                        "evidence_date":event["date"]}]
        history = reconcile_terms(history, {"public": {"status":"ok","offices":offices,"checked_offices":[key],
                                                      "effective_on":event["date"]}}, event["date"])
    return history


def refresh(config, personnel, previous, now, reader=fetch):
    today = local_day(now)
    cutoff = now - timedelta(days=WINDOW_DAYS)
    reference = known_reference(config, personnel)
    if not previous.get("office_terms"):
        former = seat("defence-minister", "국방장관", "mod", "military", "Сергей Шойгу", "세르게이 쇼이구",
                      "Sergei Shoigu", "https://www.interfax.ru/russia/1134099")
        previous_terms = [{**former, "source":"public", "since":"2012-11-06", "until":"2024-05-14"}]
        history = reconcile_terms(previous_terms, {"public":{"status":"reference","offices":reference}}, personnel["as_of"])
    else:
        prior = previous["office_terms"]
        history = reconcile_terms(prior, {"public":{"status":"reference","offices":[
            row for row in reference if not any(old["office_id"] == row["office_id"] and
                    max(old.get("evidence_date") or "", old.get("until") or "") > (row.get("evidence_date") or personnel["as_of"])
                    for old in prior)
        ]}}, personnel["as_of"])
    lookup = people_index(history)
    sources = [*config["sources"],*press_plan(config["outlets"])]

    def collect(source):
        try:
            handler = rss_records if source["format"] == "rss" else html_records
            return source, [(title,url,dt) for title,url,dt in handler(source,reader)
                            if cutoff <= dt <= now and accepted(title)], None
        except ERRORS as exc:
            return source, [], str(exc)

    with ThreadPoolExecutor(max_workers=8) as pool:
        gathered = list(pool.map(collect,sources))
    if not any(rows for source, rows, _ in gathered if "domain" not in source and source.get("institution") != "federal_reserve"):
        raise RuntimeError("No current Russian official documents collected; existing snapshot preserved")
    old_history = previous.get("office_events", [])
    candidates = [row for source, rows, _ in gathered if source.get("institution") in {"kremlin", "gazette"}
                  for row in rows if re.search(r"назначени|освобождени|о министре|о директоре|о начальнике", row[0], re.I)]
    errors = []
    for title,url,dt in candidates:
        try:
            old_history = [*old_history,*extract_appointments(title,url,local_day(dt)," ".join(Listings(reader(url)).text),lookup)]
        except ERRORS:
            errors.append(url)
    events = list({(e["source_url"],e["office_id"],e["action"],e["name_as_printed"]):e for e in old_history}.values())
    history = apply_events(history, events, lookup, today)
    lookup = people_index(history)
    patterns = {}
    for pid, person in lookup.items():
        values = set(name_patterns(person))
        patterns[pid] = re.compile("|".join(sorted(values))) if values else None
    terms = person_terms(history)
    old_sources = {row["id"]:row for row in previous.get("sources",[])}
    old_items = previous.get("items",[])
    results, statuses = {}, []
    seeded = defaultdict(list)
    for sid,title,url,date in config.get("verified_official", []):
        dt = as_date(date)
        if cutoff <= dt <= now:
            seeded[sid].append((title,url,dt))
    for source, records, error in gathered:
        slug = source["id"]
        seen = {url for _,url,_ in records}
        saved = [(r["title"],r["url"],utc(r["published_at"])) for r in old_items
                 if slug in r["source_ids"] and r["url"] not in seen and utc(r["published_at"]) >= cutoff
                 and accepted(r["title"])]
        rows = []
        for title,url,dt in [*records,*seeded[slug],*saved]:
            row = make_item(title,url,dt,source,patterns,terms,config["role_patterns"])
            if not row:
                continue
            rows.append(row["id"])
            if row["id"] in results:
                merge_coverage(results[row["id"]],row)
            else:
                results[row["id"]] = row
        inst = [source["institution"]] if source.get("institution") else []
        statuses.append({"id":slug,"label":source["label"],"feed_url":source["url"],"institutions":inst,
                         "group":"media" if "domain" in source else "congress" if inst and inst[0] in {"duma","federation_council"} else "agencies",
                         "status":"stale" if error and rows else "unavailable" if error else "ok",
                         "last_success_at":old_sources.get(slug,{}).get("last_success_at") if error else now.isoformat(),
                         "item_count":len(set(rows))})
        if error:
            print(f"{slug}: {error}")
    for domain, title, url, date in config.get("verified_press", []):
        dt = as_date(date)
        if cutoff <= dt <= now and accepted(title):
            label, rating = config["outlets"][domain]
            row = make_item(title, url, dt, {"id":"press-verified","label":label,"rating":rating,"domain":domain},
                            patterns, terms, config["role_patterns"])
            if row:
                results.setdefault(row["id"],row)
    catalog = {key:{"label":label,"official_url":url} for key,(label,_,url) in INSTITUTIONS.items()}
    catalog.update({key:{"label":label} for key,label in [("military_security","군부·안보"),("party_leadership","정당 지도부"),("parliament","러시아 연방의회")]})
    catalog["federal_reserve"] = FED_INSTITUTION
    reports = []
    for rev,date,title_ko,title,url,label,scopes,topics in config["reports"]:
        if date > today:
            continue
        if set(scopes) & MILITARY or set(topics) & {"defence_budget","doctrine"}:
            scopes = [*scopes,"military_security"]
        if scopes and set(scopes) & {"duma","federation_council"}:
            scopes = [*scopes,"parliament"]
        reports.append({"id":rev,"title":title,"title_ko":title_ko,"url":url,"publisher":label,"group":"agencies",
                        "kind":"report","stream":"reports","published_at":as_date(date).isoformat(),"document_date":date,
                        "institutions":scopes,"people":[],"topics":[{"topic":topic,"evidence":[]} for topic in topics]})
    return {"schema":SCHEMA,"country":"RUS","updated_at":now.isoformat(),"window_days":WINDOW_DAYS,
            "sources":statuses,"items":latest(results.values()),"major_reports":latest(reports),
            "topic_labels":{key:value[0] for key,value in TOPICS.items()},"executive_institutions":catalog,
            "person_groups":GROUPS,"people_directory":lookup,"person_labels":{key:value["label"] for key,value in lookup.items()},
            "office_terms":history,"office_events":events,"appointment_documents_unavailable":errors,
            "office_rosters":{"public":{"status":"reference","checked_at":personnel["as_of"],
                                        "offices":[row for row in history if not row.get("until")]}}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DATA / f"{SCHEMA}.json")
    args = parser.parse_args()
    try:
        previous = load_json(args.output) if args.output.exists() else {}
        data = refresh(load_json(ROOT / "config/rus_politics_sources.json"), load_json(DATA / "personnel/RUS.json"),
                       previous, datetime.now(timezone.utc))
        write_snapshot(args.output,data)
    except ERRORS + (RuntimeError,) as exc:
        parser.exit(1,f"{exc}\n")
    print(f"{len(data['items'])} items and {len(data['major_reports'])} reports")


if __name__ == "__main__":
    main()
