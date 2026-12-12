"""Refresh Japan's briefing and dated office holders from public sources."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode, urljoin, urlsplit
from xml.etree.ElementTree import ParseError
from zoneinfo import ZoneInfo

from bs4 import BeautifulSoup

from politics_media import FED_INSTITUTION, references_fed
from politics_office_terms import is_in_term, person_terms, reconcile_terms
from refresh_gbr_politics_news import merge_coverage
from refresh_usa_politics_news import WINDOW_DAYS, body_text, clean_url, feed_entries, fetch, host, latest, utc, write_snapshot

ROOT = Path(__file__).resolve().parent
DATA = ROOT.parents[1] / "public/data"
SCHEMA = "jpn_politics_news_v1"
TOKYO = ZoneInfo("Asia/Tokyo")
HOME = "https://www.kantei.go.jp/"
CAS = "https://www.cas.go.jp/jp/gaiyou/kanbu/index.html"
LOWER = "https://www.shugiin.go.jp/internet/itdb_annai.nsf/html/statics/syu/"
LOWER_OFFICERS = "https://www.shugiin.go.jp/Internet/itdb_annai.nsf/html/statics/shiryo/officer.htm"
UPPER = "https://www.sangiin.go.jp/japanese/joho1/kousei/giin/"
BOJ = "https://www.boj.or.jp/about/organization/policyboard/index.htm"
CHAMBERS = {"衆議院": "shugiin", "参議院": "sangiin"}
CHAMBER_KEYS = {"shugiin": "house_of_representatives", "sangiin": "house_of_councillors"}
GROUPS = {"cabinet": "내각", "advisers": "관방·총리 보좌진", "shugiin": "중의원 지도부",
          "sangiin": "참의원 지도부", "members": "자민당 회파 의원", "parties": "정당 지도부", "boj": "일본은행 정책위원회"}
CAUCUSES = {"自民": "LDP", "維新": "Ishin", "国民": "DPP", "中道": "Chudo", "立憲": "CDP",
            "公明": "Komeito", "共産": "JCP", "参政": "Sanseito", "無": "IND", "無所属": "IND"}
TOPICS = {
    "domestic": ("일본 국내 정치", r"政権|国会|衆院|参院|内閣|自民党|立憲|閣議|選挙|改造|派閥"),
    "finance": ("경제·재정·통화", r"財政|予算|金利|日銀|日本銀行|物価|税制|景気|円相場|インフレ"),
    "security": ("외교·안보", r"外務|外交|防衛|安全保障|会談|首脳|自衛隊|日米同盟"),
    "trade": ("통상·산업", r"通商|輸出|貿易|関税|半導体|経済産業|供給網|サプライチェーン"),
}
D = (OSError, ValueError, KeyError, TypeError, ParseError)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def key(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).casefold().translate(str.maketrans("﨑澤邊邉眞", "崎沢辺辺真"))


def html(raw):
    # The lower chamber still declares Shift_JIS on both of its roster pages.
    return BeautifulSoup(raw.decode("cp932", errors="replace") if b"charset=Shift_JIS" in raw else raw, "html.parser")


def local_day(moment):
    return moment.astimezone(TOKYO).date().isoformat()


def stamp(text):
    text = unicodedata.normalize("NFKC", text)
    match = re.search(r"(20\d\d|令和\s*\d+)[年./_-]\s*(\d{1,2})[月./_-]\s*(\d{1,2})", text)
    if match:
        year = int(match[1].removeprefix("令和")) + (2018 if match[1].startswith("令和") else 0)
    else:
        match = re.search(r"/(20\d\d)/([01]\d)([0-3]\d)", text)
        if not match:
            return None
        year = int(match[1])
    try:
        return datetime(year, int(match[2]), int(match[3]), tzinfo=TOKYO).astimezone(timezone.utc)
    except ValueError:
        return None


def seat(name, role, office, group, institution, url, **extra):
    return {"office_id": office, "person_id": key(name), "name": name, "label": name, "role": role,
            "group": group, "institutions": [institution], "source_url": url, **extra}


def cabinet_url(homepage):
    candidates = [a["href"] for a in homepage.select("a[href]") if a.get_text(strip=True) == "閣僚等名簿"]
    matches = [path for path in candidates if re.fullmatch(r"/jp/\d+/meibo/index\.html", path)]
    if not matches:
        raise ValueError("Current cabinet link missing")
    return urljoin(HOME, matches[0])


def parse_cabinet(page, url, portfolios):
    seats = {}
    for li in page.select("ul.list-profile li"):
        role, who = li.select_one(".list-profile__title"), li.select_one(".list-profile__name")
        link = li.select_one("a.list-profile__link[href]")
        if not role or not who or not link:
            continue  # The closed terms section has plain, unlinked rows.
        title = role.get_text("|", strip=True).split("|")[0]
        mapping = next(((label, k) for prefix, label, k in portfolios if title.startswith(prefix)), None)
        if mapping is None and title in {"内閣官房副長官", "内閣法制局長官"}:
            continue
        ruby = who.select_one(".list-profile__name--ruby")
        if ruby:
            ruby.extract()
        name = who.get_text(" ", strip=True)
        profile = urljoin(url, link["href"])
        if not name:
            name = {"hanashi_yasuhiro": "葉梨 康弘"}.get(Path(urlsplit(profile).path).stem, "")
        if not name:
            raise ValueError(f"Current minister's name missing for {title}")
        label, institution = mapping or (title, "portfolio-" + sha256(title.encode()).hexdigest()[:12])
        if institution in seats:
            raise ValueError(f"Ambiguous cabinet portfolio {title}")
        chamber = li.select_one(".label--default")
        seats[institution] = seat(name, label, institution, "cabinet", institution, profile,
                                  role_ja=title, chamber=CHAMBERS.get(chamber.get_text(strip=True)) if chamber else None)
    if not 12 <= len(seats) <= 30 or not {"kantei", "cas", "mof", "mofa", "mod"} <= seats.keys():
        raise ValueError("Cabinet response failed completeness checks")
    return list(seats.values())


def parse_cas(page):
    counts = defaultdict(int)
    seats = []
    korean = {"内閣官房副長官（政務）": "관방부장관·정무", "内閣官房副長官（事務）": "관방부장관·사무",
              "国家安全保障局長": "국가안전보장국장", "国家情報局長": "국가정보국장",
              "内閣危機管理監": "위기관리감", "内閣官房副長官補": "관방부장관보",
              "内閣総理大臣補佐官": "총리보좌관", "内閣広報官": "내각홍보관", "内閣サイバー官": "내각 사이버관"}
    for row in page.select("tr"):
        title, cell = row.select_one('[data-label="職名"]'), row.select_one('[data-label="氏名"]')
        if not title or not cell:
            continue
        role, link = title.get_text(strip=True), cell.select_one("a[href]")
        if role not in korean:
            continue
        name = link.get_text(" ", strip=True) if link else re.split(r"[（(]", cell.get_text(" ", strip=True))[0].strip()
        if not name:
            continue
        counts[role] += 1
        institution = "nss" if role == "国家安全保障局長" else "intelligence" if role == "国家情報局長" else "cas"
        office = role + (":" + key(name) if role in {"内閣総理大臣補佐官", "内閣官房副長官補", "内閣官房副長官（政務）"} else "")
        seats.append(seat(name, korean[role], office, "advisers", institution, urljoin(CAS, link["href"]) if link else CAS))
    if len(seats) < 8 or not counts["国家安全保障局長"]:
        raise ValueError("Cabinet Secretariat leadership list incomplete")
    return seats


def members(page, url, chamber):
    result = {}
    for row in page.select("tr"):
        cols = row.find_all("td", recursive=False)
        if len(cols) < 4:
            continue
        link = cols[0].select_one("a[href]")
        if not link or "profile/" not in link["href"].lower():
            continue
        name = link.get_text(" ", strip=True).removesuffix("君").strip()
        caucus = cols[2].get_text(strip=True)
        result[key(name)] = {"name_ja": name, "person_id": key(name), "party_abbr": CAUCUSES.get(key(caucus)),
                             "caucus": caucus, "chamber": chamber, "official_url": urljoin(url, link["href"])}
    return result


def chamber_officers(page, url, chamber, roster):
    offices = []
    if chamber == "shugiin":
        # The lower house gives each office its own heading and table.
        for table in page.select("table"):
            caption = table.find("caption", recursive=False)
            if caption is None:
                continue
            heading = caption.get_text(strip=True)
            for row in table.select("tr"):
                link = next((a for a in row.select("a[href]") if "profile/" in a["href"].lower()), None)
                if not link:
                    continue
                cells = row.find_all("td", recursive=False)
                role = cells[0].get_text(strip=True) if heading in {"常任委員長", "特別委員長"} else heading
                if re.search(r"(?:議長|委員長|会長)$", role):
                    offices.append((role, link))
    else:
        for row in page.select("tr"):
            link = next((a for a in row.select("td a[href]") if "profile/" in a["href"]), None)
            titles = row.find_all("th", recursive=False)
            if link and titles:
                offices.append((titles[-1].get_text(strip=True), link))
    prefix = "중의원" if chamber == "shugiin" else "참의원"
    roles = {"議長": f"{prefix} 의장", "副議長": f"{prefix} 부의장"}
    result = {}
    for role, link in offices:
        name = link.get_text(" ", strip=True)
        party = roster.get(key(name), {}).get("party_abbr")
        result[role] = seat(name, roles.get(role, role), role, chamber, chamber, urljoin(url, link["href"]),
                            role_ja=role, chamber=chamber, party_abbr=party)
    if len(result) < 18 or not {"議長", "副議長"} <= result.keys():
        raise ValueError(f"{prefix} leadership list incomplete")
    return list(result.values())


def policy_board(page):
    offices = []
    for link in page.select("a[href]"):
        path = urlsplit(link["href"]).path
        if not re.search(r"/policyboard/(gv|dg|bm)_[a-z]+\.htm$", path) or not link.strong:
            continue
        role = {"gv": "총재", "dg": "부총재", "bm": "심의위원"}[Path(path).stem.split("_")[0]]
        name = link.strong.get_text(" ", strip=True)
        office = {"총재": "governor"}.get(role) or f"{role}:{key(name)}"
        offices.append(seat(name, f"일본은행 {role}", office, "boj", "boj", urljoin(BOJ, path)))
    if not 7 <= len(offices) <= 9 or not any(row["office_id"] == "governor" for row in offices):
        raise ValueError("Japan policy board list incomplete")
    return offices


def roster_sources(config, previous, now, reader):
    rosters, all_members = {}, {}
    old = previous.get("office_rosters", {})

    def load(id_, url, parser, minimum=1):
        try:
            parsed = parser(html(reader(url)))
            if len(parsed) < minimum:
                raise ValueError("Official list appears incomplete")
            return {"status": "ok", "checked_at": now.isoformat(), "source_url": url, "complete": True, "offices": list(parsed)}
        except D as err:
            print(f"{id_}: {err}")
            return {**old.get(id_, {"offices": [], "source_url": url}), "status": "stale" if old.get(id_, {}).get("offices") else "unavailable"}

    # Use an explicit session link from the upper house site, with the verified
    # current session as fallback if the generic alias is unavailable.
    for chamber, origin, pages in (
        ("shugiin", LOWER, [f"{i}giin.htm" for i in range(1, 11)]),
        ("sangiin", UPPER, ["current/giin.htm", "222/giin.htm"]),
    ):
        try:
            def get(path):
                url = urljoin(origin, path)
                return members(html(reader(url)), url, chamber)
            if chamber == "shugiin":
                with ThreadPoolExecutor(max_workers=4) as pool:
                    current = {name: row for page in pool.map(get, pages) for name, row in page.items()}
            else:
                current = {}
                for path in pages:
                    try:
                        current = get(path)
                    except D:
                        continue
                    if len(current) > 200:
                        break
            if len(current) < (400 if chamber == "shugiin" else 200):
                raise ValueError("Member list appears incomplete")
            all_members[chamber] = list(current.values())
        except D as err:
            print(f"{chamber}-members: {err}")
            all_members[chamber] = previous.get("diet_members", {}).get(chamber, [])
    all_by_name = {row["person_id"]: row for group in all_members.values() for row in group}

    try:
        roster_url = cabinet_url(html(reader(HOME)))
    except D:
        roster_url = old.get("cabinet", {}).get("source_url", "https://www.kantei.go.jp/jp/105/meibo/index.html")
    for candidate in dict.fromkeys([roster_url, roster_url.replace("www.kantei.go.jp", "kantei.go.jp"), roster_url + "?lang=ja"]):
        rosters["cabinet"] = load("cabinet", candidate, lambda page: parse_cabinet(page, candidate, config["cabinet"]))
        if rosters["cabinet"]["status"] == "ok":
            break
    rosters["advisers"] = load("advisers", CAS, parse_cas)
    rosters["boj"] = load("boj", BOJ, policy_board)
    rosters["shugiin"] = load("shugiin", LOWER_OFFICERS, lambda page: chamber_officers(page, LOWER_OFFICERS, "shugiin", all_by_name))
    for upper in ("current/yakuin.htm", "222/yakuin.htm"):
        address = urljoin(UPPER, upper)
        rosters["sangiin"] = load("sangiin", address, lambda page: chamber_officers(page, address, "sangiin", all_by_name))
        if rosters["sangiin"]["status"] == "ok":
            break
    def parse_party(page, party, origin, abbr):
        roles = {"代表": "대표", "幹事長": "간사장", "政務調査会長": "정조회장",
                 "参議院議員会長": "참의원 의원회장", "代表代行兼国会対策委員長": "대표대행 겸 국회대책위원장"}
        offices = {}
        for entry in page.select("dl" if party == "dpp" else "tr"):
            role = entry.select_one("dt" if party == "dpp" else "td")
            link = entry.select_one('a[href^="/member/"]')
            if not role or not link:
                continue
            label = roles.get(key(role.get_text(strip=True)))
            if label and label not in offices:
                offices[label] = seat(link.get_text(" ", strip=True), label, label, "parties", f"party_{party}",
                                      urljoin(origin, link["href"]), party_abbr=abbr)
        if not {"대표", "간사장"} <= offices.keys():
            raise ValueError("Party leadership list incomplete")
        return list(offices.values())

    for party, _, abbr, url, as_of, roles in config["parties"]:
        roster_id = f"party_{party}"
        if party in {"dpp", "cdp"}:
            observed = load(roster_id, url, lambda page: parse_party(page, party, url, abbr))
            if observed["offices"]:
                rosters[roster_id] = observed
                continue
        rosters[roster_id] = {"status": "reference", "checked_at": as_of, "source_url": url, "complete": False,
                                    "offices": [seat(name, role, role, "parties", f"party_{party}", url, party_abbr=abbr)
                                                for role, name in roles]}
    for roster in rosters.values():
        for row in roster["offices"]:
            member = all_by_name.get(row["person_id"], {})
            row["party_abbr"] = row.get("party_abbr") or member.get("party_abbr")
            row["chamber"] = row.get("chamber") or member.get("chamber")
    return rosters, all_members


def faction_index(config, factions):
    names = {row["id"]: row["name_ko"] for status in factions["by_status"].values() for row in status["factions"]}
    names["none"] = "무계파"
    result = {}
    for day, url, people in config["faction_sources"]:
        for name, faction in people.items():
            pid = key(name)
            if result.get(pid, {}).get("as_of", "") <= day:
                result[pid] = {"label": names[faction], "source_url": url, "as_of": day,
                               "status": "former" if faction.startswith("ex_") else "none" if faction == "none" else "active"}
    return result


def media_sources(outlets, foreign_outlets, rosters):
    key_names = [row["name"].replace(" ", "") for group in ("cabinet", "advisers", "boj")
                 for row in rosters[group]["offices"] if row["office_id"] in {"kantei", "cas", "mof", "mofa", "mod", "governor", "国家安全保障局長", "国家情報局長"}]
    query = "国会 OR 首相 OR 官房長官 OR 日銀 OR 衆院 OR 参院 OR 自民党"
    if key_names:
        query += " OR " + " OR ".join(key_names)
    for domain, (label, perspective) in outlets.items():
        for kind, terms in (
            ("politics", query),
            ("portfolios", "財務相 OR 財務省 OR 外相 OR 外務省 OR 防衛相 OR 官房長官 OR 農水相 OR 経産相 OR 国交相"),
            ("fed", "FRB OR FOMC OR 米連邦準備制度"),
        ):
            yield press_source(f"press-{kind}-{domain}", domain, label, perspective, "JPN",
                               ("ja", "JP", "JP:ja"), terms, kind == "fed")
    for domain, outlet in foreign_outlets.items():
        if outlet["country"] in {"USA", "CHN", "RUS"}:
            yield press_source(f"press-foreign-{domain}", domain, outlet["label"], outlet["perspective"],
                               outlet["country"], outlet["locale"], outlet["query"], False)


def press_source(id_, domain, label, perspective, country, locale, query, fed):
    hl, gl, ceid = locale
    params = {"q": f"({query}) site:{domain} when:{WINDOW_DAYS}d", "hl": hl, "gl": gl, "ceid": ceid}
    return {"id": id_, "label": label, "perspective": perspective, "domain": domain, "press_country": country,
            "format": "rss", "url": "https://news.google.com/rss/search?" + urlencode(params), "fed": fed}


JAPAN_IN_HEADLINE = re.compile(r"japan(?:ese|['’]s)?|takaichi|日本|高市|япон|такаити", re.I)
FOREIGN_TOPICS = {
    "domestic": r"cabinet|parliament|election|内阁|议会|选举|правительств|парламент|выбор",
    "finance": r"bank of japan|budget|yen|monetary|央行|预算|日元|利率|бюджет|банк японии|иен",
    "security": r"defen[cs]e|military|diplomac|defence|defense|spying|外交|防卫|军事|安全|оборон|дипломат|военн",
    "trade": r"trade|tariff|semiconduct|贸易|关税|半导体|торгов|пошлин",
}
BROAD_SCOPES = {"government", "parliament", "party_leadership"}


def coverage_keys(row):
    offices = {("institution", value) for value in row["institutions"] if value not in BROAD_SCOPES}
    people = {("person", person["id"]) for person in row["people"]}
    return offices | people | {("topic", topic["topic"]) for topic in row["topics"]}


def domestic_first(rows):
    """Use at most one overseas article per coverage area across a three-day window."""
    domestic = defaultdict(set)
    candidates, selected = [], []
    for row in rows:
        if row["stream"] != "news":
            selected.append(row)
            continue
        country = row.get("press_country")
        if country == "JPN":
            domestic[local_day(utc(row["published_at"]))].update(coverage_keys(row))
            selected.append(row)
        elif country in {"USA", "CHN", "RUS"} and JAPAN_IN_HEADLINE.search(row["title"]):
            candidates.append(row)
    fallback = defaultdict(set)
    for row in latest(candidates):
        moment = utc(row["published_at"])
        window = [local_day(moment + timedelta(days=days)) for days in (-1, 0, 1)]
        keys = coverage_keys(row)
        if not keys or any(keys.intersection(domestic[day] | fallback[day]) for day in window):
            continue
        fallback[window[1]].update(keys)
        selected.append(row)
    return latest(selected)


def records(source, now, reader):
    origin, kind = source["url"], source["format"]
    if kind == "diet":
        params = {"recordPacking": "json", "maximumRecords": 100,
                  "from": local_day(now - timedelta(days=WINDOW_DAYS))}
        payload = json.loads(reader(origin + "?" + urlencode(params)))
        for row in payload.get("meetingRecord", []):
            if row["nameOfHouse"] == source["house"]:
                speakers = [entry["speaker"] for entry in row.get("speechRecord", []) if entry.get("speaker")]
                yield row["nameOfHouse"] + " · " + row["nameOfMeeting"], clean_url(row["meetingURL"]), stamp(row["date"]), speakers
        return
    raw = reader(origin)
    if kind == "rss":
        for entry in feed_entries(raw):
            link = next((el for el in entry.findall("{*}link") if el.get("rel", "alternate") == "alternate"), None)
            if link is None:
                continue
            url = urljoin(origin, link.get("href") or link.text or "")
            if url.startswith("http://") and host(url) == host(origin):
                url = "https://" + url.removeprefix("http://")
            title = body_text(entry, "title")
            date = utc(entry.findtext("{*}pubDate") or entry.findtext("{*}date") or entry.findtext("{*}published"))
            if "domain" in source:
                attribution = entry.find("{*}source")
                if attribution is None or host(url) != "news.google.com" or not urlsplit(url).path.startswith("/rss/articles/"):
                    continue
                domain = host(attribution.get("url", ""))
                if domain != source["domain"] and not domain.endswith("." + source["domain"]):
                    continue
                title = title.removesuffix(" - " + (attribution.text or "").strip())
                if source["fed"] and not (references_fed(title) or re.search(r"FRB|米連邦準備|米連邦公開市場", title, re.I)):
                    continue
            elif host(url) != host(origin) and host(url) not in source.get("hosts", []):
                continue
            yield title, clean_url(url), date, ""
        return
    page = html(raw)
    pattern = source.get("path", r"^/jp/\d+/(?:statement|actions|kakugikettei)/20\d{2}/|^/jp/tyoukanpress/20\d{4}/")
    found = set()
    for a in page.select("a[href]"):
        url = clean_url(urljoin(origin, a["href"]))
        if url in found or host(url) != host(origin) or not re.search(pattern, urlsplit(url).path):
            continue
        title = a.get_text(" ", strip=True)
        parent = a.find_parent(["li", "article", "dd"])
        if source["id"] == "maff":
            date_match = re.search(r"/(\d{2})(\d{2})(\d{2})\.html$", url)
            if date_match:
                title = f"農林水産大臣記者会見（20{date_match[1]}-{date_match[2]}-{date_match[3]}）"
        date = stamp(a["href"]) or stamp(title) or (stamp(parent.get_text(" ", strip=True)) if parent else None)
        if title and date:
            found.add(url)
            yield title, url, date, ""
    if not found:
        raise ValueError("No dated official documents in public listing")


def directory(terms, diet, factions):
    result = {row["person_id"]: {"name": row["name_ja"], "label": row["name_ja"], "roles": [], "chamber": row["chamber"]}
              for rows in diet.values() for row in rows if row["party_abbr"] == "LDP"}
    for row in terms:
        person = result.setdefault(row["person_id"], {"name": row["name"], "label": row["label"], "roles": []})
        if not row.get("until"):
            person["roles"].append({"role": row["role"], "group": row["group"], "source_url": row["source_url"]})
        if row.get("party_abbr") == "LDP" and not row.get("until"):
            person["faction"] = factions.get(row["person_id"])
    for pid, person in result.items():
        person["names"] = [person["name"]]
        person.setdefault("faction", factions.get(pid) if "chamber" in person else None)
        if "chamber" in person and not person["roles"]:
            person["roles"].append({"role": "자민당 회파 의원", "group": "members"})
    return result


def affiliations(title, day, people, terms):
    text = key(title)
    ids = {pid: {"id": pid, "match": "mention", "basis": "headline", "term": person["name"]}
           for pid, person in people.items() if len(pid) >= 3 and pid in text}
    for pid, rows in terms.items():
        for row in rows:
            role = row.get("role_ja")
            if not is_in_term(row, day):
                continue
            aliases = {
                "kantei": ("首相", "総理大臣"), "cas": ("官房長官",), "mof": ("財務相",), "mofa": ("外相",),
                "mod": ("防衛相",), "meti": ("経産相",), "maff": ("農水相",), "mlit": ("国交相",),
                "mic": ("総務相",), "moj": ("法相",), "mext": ("文科相",), "mhlw": ("厚労相",),
            }
            named_titles = {"governor": ("日本銀行総裁", "日銀総裁"), "国家安全保障局長": ("国家安全保障局長",),
                            "国家情報局長": ("国家情報局長",)}
            titles = ((role, *aliases.get(row["office_id"], ())) if row["group"] == "cabinet" and role
                      else named_titles.get(row["office_id"], ()))
            if not titles:
                continue
            pattern = "|".join(re.escape(key(title)) for title in titles)
            for hit in re.finditer(pattern, text):
                if text[:hit.start()].endswith(("前", "元", "旧", "副", "次期")):
                    continue
                if any(old["office_id"] == row["office_id"] and old.get("until") and old["until"] <= day
                       for other in ids if other != pid for old in terms.get(other, ())):
                    continue
                ids.setdefault(pid, {"id": pid, "match": "role", "basis": "headline", "term": role})
    scopes = set()
    for pid in ids:
        for row in terms.get(pid, ()):
            if is_in_term(row, day):
                scopes.update(row["institutions"])
    return list(ids.values()), scopes


def item(record, source, people, terms):
    title, url, moment, _ = record
    press = "domain" in source
    matched, scopes = affiliations(title, local_day(moment), people, terms)
    if source.get("institution"):
        scopes.add(source["institution"])
    for institution, evidence in {"mof": "財務省", "mofa": "外務省", "mod": "防衛省", "meti": "経済産業省|経産省",
                                    "maff": "農林水産省|農水省", "cas": "内閣官房", "nss": "国家安全保障局",
                                    "intelligence": "国家情報局"}.items():
        if re.search(evidence, title):
            scopes.add(institution)
    if references_fed(title) or re.search(r"FRB|米連邦準備|米連邦公開市場", title, re.I):
        scopes.add("federal_reserve")
    if re.search(r"日銀|日本銀行|bank of japan|\bBOJ\b", title, re.I):
        scopes.add("boj")
    if scopes.intersection({"shugiin", "sangiin"}):
        scopes.add("parliament")
    if any(key.startswith("party_") for key in scopes):
        scopes.add("party_leadership")
    if any(row["group"] in {"cabinet", "advisers"} and set(row["institutions"]).intersection(scopes)
           for rows in terms.values() for row in rows):
        scopes.add("government")
    if scopes.intersection({"mof", "mofa", "mod", "meti", "cas", "kantei"}):
        scopes.add("government")
    report = not press and bool(re.search("報告書|白書|経済・物価情勢の展望", title))
    kind = "news" if press else "report" if report else "congressional_record" if source["format"] == "diet" else (
        "remarks" if "講演" in title or "会見" in title else "agency_release")
    if source["format"] == "diet":
        for raw_name in record[3]:
            name = re.sub(r"(政府参考人|委員長|委員|議長|大臣|参考人|君)$", "", raw_name)
            pid = key(name)
            if pid in people and all(row["id"] != pid for row in matched):
                matched.append({"id": pid, "match": "mention", "basis": "verified", "term": raw_name})
    publisher = source.get("publisher", source["label"])
    unique = f"{source['domain']}/{local_day(moment)}/{key(title)}" if press else url
    result = {"id": sha256(unique.encode()).hexdigest()[:20], "title": title, "url": url,
              "published_at": moment.isoformat(), "publisher": publisher, "source_ids": [source["id"]],
              "stream": "news" if press else "reports" if report else "policy", "kind": kind,
              "group": "media" if press else "congress" if source["format"] == "diet" else "agencies",
              "institutions": sorted(scopes), "people": matched, "topics": [
                  {"topic": slug, "evidence": list(dict.fromkeys(re.findall(pattern, title)))}
                  for slug, (_, pattern) in TOPICS.items() if re.search(pattern, title)]}
    if press:
        press_country = source["press_country"]
        result.update(publisher_domain=source["domain"], press_perspective=source["perspective"],
                      press_country=press_country)
        if press_country != "JPN":
            row_topics = {row["topic"] for row in result["topics"]}
            result["topics"].extend({"topic": topic, "evidence": [hit[0]]} for topic, pattern in FOREIGN_TOPICS.items()
                                    if topic not in row_topics and (hit := re.search(pattern, title, re.I)))
        refs = {"asahi.com": "https://academic.oup.com/ssjj/article-abstract/10/1/59/1616275",
                "yomiuri.co.jp": "https://academic.oup.com/ssjj/article-abstract/10/1/59/1616275",
                "sankei.com": "https://www.sgi-network.org/docs/2024/country/SGI2024_Japan.pdf#page=12"}
        if source["domain"] in refs:
            result.update(press_basis="매체 단위 편집 성향 연구", press_source_url=refs[source["domain"]])
    return result


def refresh(config, factions, previous, now, reader=fetch):
    rosters, diet = roster_sources(config, previous, now, reader)
    terms = reconcile_terms(previous.get("office_terms", []), rosters, local_day(now))
    labels = faction_index(config, factions)
    people = directory(terms, diet, labels)
    index = person_terms(terms)
    cutoff = now - timedelta(days=WINDOW_DAYS)
    source_list = [*config["sources"], *media_sources(config["outlets"], config.get("foreign_outlets", {}), rosters)]
    old_status = {row["id"]: row for row in previous.get("sources", [])}
    previous_rows = previous.get("items", []) + previous.get("major_reports", [])

    def collect(source):
        try:
            out = [item(row, source, people, index) for row in records(source, now, reader)
                   if row[0] and row[1] and row[2] and cutoff <= row[2] <= now]
            return source, out, None
        except D as err:
            return source, [], str(err)

    statuses, results = [], {}
    with ThreadPoolExecutor(max_workers=8) as pool:
        gathered = list(pool.map(collect, source_list))
    if not any(rows for source, rows, _ in gathered if "domain" not in source):
        raise RuntimeError("No official Japanese briefing documents collected")
    for source, rows, error in gathered:
        seen = {row["id"] for row in rows}
        for old in previous_rows:
            if source["id"] in old["source_ids"] and old["id"] not in seen and utc(old["published_at"]) >= cutoff:
                rows.append(item((old["title"], old["url"], utc(old["published_at"]), [match["term"] for match in old["people"] if match.get("basis") == "verified"]), source, people, index))
        institution = source.get("institution")
        statuses.append({"id": source["id"], "label": source["label"], "feed_url": source["url"],
                         "status": "stale" if error and rows else "unavailable" if error else "ok",
                         "last_success_at": old_status.get(source["id"], {}).get("last_success_at") if error else now.isoformat(),
                         "item_count": len(rows), "institutions": [institution] if institution else [],
                         "group": rows[0]["group"] if rows else "media" if "domain" in source else "agencies"})
        if error:
            print(f"{source['id']}: {error}")
        for row in rows:
            if row["id"] in results:
                merge_coverage(results[row["id"]], row)
            else:
                results[row["id"]] = row
    configured = {src["id"]: src for src in source_list}
    for source_id, date, title, url in config.get("verified_official", []):
        moment = stamp(date)
        if cutoff <= moment <= now:
            row = item((title, url, moment, ""), configured[source_id], people, index)
            results.setdefault(row["id"], row)
    for domain, date, title, url in config.get("verified_press", []):
        moment = stamp(date)
        if cutoff <= moment <= now:
            label, perspective = config["outlets"][domain]
            source = {"id": "press-verified", "label": label, "domain": domain, "perspective": perspective, "format": "rss", "press_country": "JPN"}
            row = item((title, url, moment, ""), source, people, index)
            results.setdefault(row["id"], row)
    catalog = {slug: {"label": label} for _, label, slug in config["cabinet"]}
    catalog.update({row["office_id"]: {"label": row["role"]} for row in rosters["cabinet"]["offices"]})
    catalog.update({f"party_{slug}": {"label": label, "official_url": url} for slug, label, _, url, _, _ in config["parties"]})
    catalog.update({slug: {"label": label} for slug, label in [
        ("government", "총리관저·내각"), ("parliament", "일본 국회"), ("shugiin", "중의원"), ("sangiin", "참의원"),
        ("party_leadership", "주요 정당"), ("boj", "일본은행"), ("nss", "국가안전보장국"), ("intelligence", "국가정보국")]})
    catalog["federal_reserve"] = FED_INSTITUTION
    rows = domestic_first(results.values())
    for status in statuses:
        if status["id"].startswith("press-foreign-"):
            status["candidate_count"] = status["item_count"]
            status["item_count"] = sum(status["id"] in row["source_ids"] for row in rows)
    return {"schema": SCHEMA, "country": "JPN", "updated_at": now.isoformat(), "window_days": WINDOW_DAYS,
            "topic_labels": {slug: label for slug, (label, _) in TOPICS.items()}, "executive_institutions": catalog,
            "sources": statuses, "items": [row for row in rows if row["stream"] != "reports"],
            "major_reports": [row for row in rows if row["stream"] == "reports"],
            "office_rosters": rosters, "office_terms": terms, "diet_members": diet, "factions_by_person": labels,
            "person_groups": GROUPS, "people_directory": people, "person_labels": {pid: person["label"] for pid, person in people.items()}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DATA / f"{SCHEMA}.json")
    args = parser.parse_args()
    try:
        previous = read(args.output) if args.output.exists() else {}
        payload = refresh(read(ROOT / "config/jpn_politics_sources.json"), read(ROOT / "config/jpn_ldp_factions.json"),
                          previous, datetime.now(timezone.utc))
        write_snapshot(args.output, payload)
    except (OSError, ValueError, RuntimeError) as err:
        parser.exit(1, f"{err}\n")
    print(f"{len(payload['items'])} items and {len(payload['major_reports'])} reports")


if __name__ == "__main__":
    main()
