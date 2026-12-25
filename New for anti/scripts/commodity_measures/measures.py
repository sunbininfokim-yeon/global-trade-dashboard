#!/usr/bin/env python3
"""Government steps that move commodity output: who ordered them, on what stated ground.

  measures.py validate           check catalogue/*.json
  measures.py build [--out F]    write the dashboard file

Three layers go out and never mix:
  measures  curated by hand, one file per country in catalogue/
  agreements  pacts between companies, with who left (agreements.json)
  signals   found by rule in the headlines commodity_reports already collects

A ground is what the authority said, not a motive we infer. Signals come from
headlines alone and are always auxiliary.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOGUE = HERE / "catalogue"
AGREEMENTS = HERE / "agreements.json"
DATA = HERE.parents[1] / "public" / "data"
REPORTS = DATA / "commodity_reports_v1.json"
OUT = DATA / "commodity_measures_v1.json"
SCHEMA = "commodity_measures_v1"
KEEP_DAYS = 180

LABELS = {
    "grounds": {
        "safety": "안전", "security": "보안·공격 위험", "environment": "환경", "energy": "에너지 절감", "land_permit": "토지·채굴 허가",
        "resource": "자원 보존", "market_order": "시장 질서·과잉 공급", "supply_security": "국내 공급",
        "compliance": "불법 단속", "revenue": "재정", "labour": "노동 쟁의", "water": "물 부족", "contract": "계약·투자 불이행",
        "court": "법원 판결", "referendum": "국민투표", "disease": "병해 방지",
        "farm_income": "농가 소득", "productivity": "노후목 교체", "domestic_industry": "국내 산업 육성", "industry_aid": "업계 경영난", "unstated": "명분 미확인",
    },
    "lever": {
        "inspection": "점검·감찰", "suspension": "조업 정지", "permit": "허가 심사", "quota": "생산 쿼터",
        "output_target": "생산 목표", "seizure": "환수·압류", "domestic_obligation": "국내 공급 의무",
        "emission_limit": "배출 한도", "royalty": "로열티", "port_handling": "항만 취급 제한", "closure": "영구 폐쇄",
        "farming_limit": "영농 제한", "area_cap": "재배면적 상한", "strike": "파업",
        "transport": "운송 요금", "eradication": "병든 나무 제거", "harvest_limit": "벌채 상한", "blend_mandate": "의무 혼합", "support": "생산·재식재 지원",
    },
    "effect": {"increase": "공급 증가", "decrease": "공급 감소", "mixed": "양방향", "unclear": "영향 불명", "deferred": "제한 연기"},
    "pact_kind": {"private": "민간 협약", "public_private": "민관 협약"},
    "pact_status": {"active": "유지", "weakened": "이행 불확실", "collapsed": "사실상 무너짐"},
    "pact_change": {"exit": "탈퇴", "site_exit": "광산 심사 철회", "deviation": "합의와 다른 행보", "join": "가입"},
    "scope": {"national": "전국", "regional": "지역", "site": "개별 현장"},
}
KINDS = {"government_measure", "supply_factor"}
STATUSES = {"in_force", "suspended", "ended", "needs_review"}
ACTIONS = {"postponed", "issued", "amended", "suspended", "ended"}
BASES = {"official", "official_unread", "reported"}
FIELDS = {"id", "commodities", "kind", "name_ko", "name_local", "issuers", "legal_basis", "grounds", "lever", "scope",
          "summary_ko", "supply_effect", "effect_basis", "status", "last_verified", "events", "schedule", "sources", "match"}

# --- Headline rules -----------------------------------------------------------

# Trade measures belong to the export controls monitor, not here.
TRADE = re.compile(
    r"\bexports?\b|\bimports?\b|tariff|anti-?dumping|countervailing|safeguard dut|\bsanction"
    r"|\bekspor|\bimpor\b|bea keluar|出口|进口|关税|экспорт|импорт|пошлин", re.I)
# Rows about markets, plans and studies that happen to use the same verbs.
NOISE = re.compile(
    r"\bshares?\b|\bstocks?\b|\bfutures\b|\bconference\b|\bwebinar\b|\bblog\b|\btrading (?:halt|suspend)"
    r"|impact statement|notice of (?:intent|availability)|\blawsuit seeks\b", re.I)
AUTHORITY = re.compile(
    r"\b(?:governments?|ministry|minister|regulators?|authorit(?:y|ies)|president|court|state|agency|task force|police|army|province)\b"
    r"|\b(?:ESDM|SMA|MIIT|NDRC|NEA|DGMS|EPA|MSHA|Satgas|Kementerian|Menteri|Pemerintah|Dirjen|Bahlil|Beijing|Jakarta|Kinshasa)\b"
    r"|правительств|власт[иь]|губернатор|минтранс|ростехнадзор|росприроднадзор|приморь"
    r"|国家|工信部|能源局|监察局|发改委|自然资源|生态环境|应急管理|省", re.I)
LEVERS = (
    ("farming_limit", r"\b(?:ban|bar|prohibit|restrict|limit)\w*\b.{0,40}\b(?:cultivation|planting|sowing|crop burning|stubble burning|second crop)\b"
                      r"|\b(?:cultivation|planting|sowing|burning)\b.{0,20}\b(?:ban|restrictions?|limits?)\b"),
    ("closure", r"\bpermanent(?:ly)? (?:clos|shut)\w*"),
    ("port_handling", r"\b(?:ban|bar|prohibit|restrict|limit|phas\w+ out)\w*\b.{0,50}\b(?:handling|trans?-?shipment|loading|port terminals?)\b"
                      r"|\b(?:handling|trans?-?shipment|loading)\b.{0,30}\b(?:ban|restrictions?|limits?|halt)\b"
                      r"|запре\w+.{0,40}перевалк|перевалк\w+.{0,60}(?:запре|останов|сократ)"),
    ("seizure", r"\bseiz\w+|\bconfiscat\w+|\bnationali[sz]\w+|\bdisita\b|\bsita\b|\breclaim\w*\b.{0,30}\b(?:mine|land|plantation|hectare)|没收"),
    ("suspension", r"\b(?:suspend|suspension|halt|shut ?down|shutter|stoppage)\w*|\b(?:orders?|forc\w+)\b.{0,40}\b(?:close|closure|stop)\w*|\bdihentikan\b|\bdibekukan\b|\bpenghentian\b|停产|关停|停工"),
    ("permit", r"\b(?:revok|cancel|withdr[ae]w)\w*\b.{0,40}\b(?:licen[cs]e|permit|concession)|\b(?:licen[cs]e|permit|concession)s?\b.{0,40}\b(?:revok|cancel|denied|reject)|\bizin\b.{0,30}\bdicabut|\bcabut\b.{0,30}\bizin|吊销"),
    ("quota", r"\b(?:quotas?|output cap|production cap|output curbs?|production curbs?|ore curbs?)\b|\bRKAB\b|\bkuota produksi\b|\bpembatasan produksi\b|限产|压减|总量控制"),
    ("inspection", r"\b(?:inspections?|safety audits?|safety checks?|crackdown|safety review)\b|\bpengawasan\b.{0,20}\bkeselamatan\b|\binspeksi\b|\bpenertiban\b|\brazia\b|督察|监察|核查|排查|整治"),
)
LEVERS = tuple((key, re.compile(rx, re.I)) for key, rx in LEVERS)
GROUNDS = (
    ("water", r"\bwater (?:shortage|scarcity|crisis)|\bdrought\b|\bgroundwater\b"),
    ("contract", r"\b(?:unmet|breach\w*|failure to (?:build|invest|meet))\b.{0,40}\b(?:commitments?|contracts?|refinery|obligations?)\b"),
    ("court", r"\bcourt\b"),
    ("security", r"\bdrones?\b|\battacks?\b|\bsecurity (?:risk|threat|concern)|беспилотник"),
    ("safety", r"\bsafety\b|\baccidents?\b|\bdisasters?\b|\bexplosion|\bcollapse|\bfatal|\bdeaths?\b|\bkecelakaan\b|\bkeselamatan\b|安全|事故|瓦斯"),
    ("environment", r"\benvironment|\bpollut|\bdust\b|эколог|пыл[ьи]|\bemission|\bspill|\bwaste(?:water)?\b|\bforest|\bclimate\b|\bwater contamination|\breclamation|\blingkungan\b|\bhutan\b|\breklamasi\b|环保|污染|生态|排放"),
    ("energy", r"\benergy (?:use|consumption|efficiency|intensity)|\bpower (?:shortage|rationing)|能耗|节能"),
    ("land_permit", r"\bwithout (?:a )?permits?|\bpermit (?:lapse|violation|expir)|\bland (?:rights|dispute)|储量核实|采矿许可"),
    ("resource", r"\bdepletion|\bresource (?:conservation|protection)|\bconserv\w+ (?:reserves|resources)"),
    ("market_order", r"\boversupply|\bovercapacity|\bglut\b|\bprop up prices?|\bsupport prices?|内卷|过剩"),
    ("compliance", r"\billegal|\bcorruption|\bsmuggl|\btraceab|\bcompliance\b|\bfraud|\bilegal\b|违法|非法"),
)
GROUNDS = tuple((key, re.compile(rx, re.I)) for key, rx in GROUNDS)
# The state undoing an earlier curb. Checked first: "lifts suspension" is not a curb.
EASING = re.compile(
    r"\b(?:lift|eas|end|revers|scrap)\w*\b.{0,40}\b(?:suspension|ban|curbs?|halt|restrictions?|moratorium)"
    r"|\b(?:resum|restart|reopen)\w*|\b(?:rais|increas|expand)\w*\b.{0,30}\bquota|复产|保供|增产", re.I)


# A curb pushed back is still coming: neither more output nor less yet.
DEFERRAL = re.compile(r"\b(?:postpon|delay|defer|push(?:es|ed)? back|put off)\w*\b.{0,60}\b(?:ban|curbs?|restrictions?|closure|suspension|limits?|phase-?out)\b"
                      r"|\b(?:ban|curbs?|restrictions?|phase-?out)\b.{0,60}\b(?:postponed|delayed|deferred|pushed back)\b"
                      r"|(?:отлож|перенес|растянул|отсроч)\w*.{0,40}запре|запре\w+.{0,80}(?:отлож|перенес|растянул|отсроч)", re.I)
# A rail tariff is a cost of getting the goods out, not a customs tariff, so it is read before TRADE.
RAIL = re.compile(r"\b(?:railways?|railroads?|rail (?:freight|tariffs?|rates?|transport|shipments?|discounts?)|RZD)\b|РЖД|железнодорож|перевозк\w* угля|угольн\w+ перевоз|ж/д|铁路", re.I)
RAIL_PRICE = re.compile(r"\b(?:tariffs?|freight rates?|discounts?|rail rates?)\b|скидк|тариф|运价|运费", re.I)
RAIL_END = re.compile(r"\b(?:end|scrap|cancel|remov|lose|withdraw)\w*\b.{0,40}\b(?:discount|support)|отмен\w+.{0,40}скид|без скид", re.I)
RAIL_DOWN = re.compile(r"\b(?:cut|lower|reduc|slash|discount)\w*|скидк|сни[жз]|下调|优惠", re.I)
RAIL_UP = re.compile(r"\b(?:rais|hik|increas)\w*|индекс|повы[шс]|вырос|上调", re.I)
# Named bodies that place a headline when no country name does.
ACTORS = (("RUS", re.compile(r"\bRZD\b|\bRussian Railways\b|РЖД")), ("IDN", re.compile(r"\b(?:ESDM|Bahlil|Minerba)\b")))
PACT_EXIT = re.compile(r"\b(?:quit|leav|withdr[ae]w|exit|abandon|pull(?:s|ed|ing)? out|drops? out|resign|ditch)\w*|\b(?:left|collaps\w+)\b|\b(?:keluar|mundur) dari\b|\bdeixa\w*|退出", re.I)
PACT_FIELDS = {"id", "commodities", "iso3s", "kind", "status", "name_ko", "name_local", "since", "promise_ko", "summary_ko",
               "member_note_ko", "members", "changes", "sources", "match"}
QUOTA_CUT = re.compile(r"\bcut\w*|\bcurb|\breduc|\blower|\blimits?\b|\bcap\b|pembatasan|dibatasi|pangkas|tebas|压减|限产", re.I)


def is_day(value):
    try:
        return isinstance(value, str) and dt.date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def is_event_date(value):
    """A day, or a month when the source gives no day."""
    return is_day(value) or (isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}", value) is not None and is_day(value + "-01"))


def is_url(value):
    return isinstance(value, str) and re.match(r"https?://[^\s/]+", value) is not None


def check(doc, iso3, commodities):
    """Return a list of problems; empty means valid."""
    errors, seen = [], set()
    if doc.get("schema_version") != SCHEMA:
        errors.append(f"schema_version must be {SCHEMA}")
    if doc.get("iso3") != iso3 or not re.fullmatch(r"[A-Z]{3}", iso3):
        errors.append(f"iso3 must be {iso3}")
    if not doc.get("country_ko"):
        errors.append("country_ko is empty")
    for m in doc.get("measures", []):
        mid = m.get("id") or "(no id)"

        def bad(text):
            errors.append(f"{mid}: {text}")

        if set(m) != FIELDS:
            bad(f"fields differ: {sorted(set(m) ^ FIELDS)}")
            continue
        if mid in seen:
            bad("duplicate id")
        seen.add(mid)
        if not mid.startswith(iso3.lower() + "-"):
            bad("id must start with the country code")
        if not m["commodities"] or set(m["commodities"]) - commodities:
            bad(f"unknown commodity {sorted(set(m['commodities']) - commodities)}")
        if not m["grounds"] or set(m["grounds"]) - (set(LABELS["grounds"]) - {"unstated"}):
            bad(f"grounds {m['grounds']} not allowed")
        for key, allowed in (("kind", KINDS), ("lever", LABELS["lever"]), ("scope", LABELS["scope"]),
                             ("supply_effect", LABELS["effect"]), ("effect_basis", {"document", "editorial"}), ("status", STATUSES)):
            if m[key] not in allowed:
                bad(f"{key} {m[key]!r} not allowed")
        for key in ("name_ko", "name_local", "summary_ko"):
            if not m[key]:
                bad(f"{key} is empty")
        if m["kind"] == "government_measure" and not m["issuers"]:
            bad("a government measure needs an issuer")
        for pattern in m["match"]:
            try:
                re.compile(pattern)
            except re.error as exc:
                bad(f"bad pattern {pattern!r}: {exc}")
        for event in m["events"]:
            if not is_event_date(event.get("date")):
                bad("event date must be YYYY-MM-DD or YYYY-MM")
            if "supply_effect" in event and event["supply_effect"] not in LABELS["effect"]:
                bad(f"event supply_effect {event['supply_effect']!r} not allowed")
            if event.get("action") not in ACTIONS:
                bad(f"event action {event.get('action')!r} not allowed")
            if event.get("basis") not in BASES:
                bad(f"event basis {event.get('basis')!r} not allowed")
            if not is_url(event.get("url")) or not event.get("title_ko"):
                bad("event needs url and title_ko")
        for step in m["schedule"]:
            if not (is_event_date(step.get("date")) or re.fullmatch(r"\d{4}", str(step.get("date")))) or not step.get("title_ko"):
                bad("schedule needs a date and title_ko")
        if not m["sources"]:
            bad("needs a source")
        for source in m["sources"]:
            if not is_url(source.get("url")) or not source.get("label"):
                bad("source needs label and url")
            if source.get("basis") not in BASES:
                bad(f"source basis {source.get('basis')!r} not allowed")
        # Press reports accompany an official text, they do not replace it.
        read = any(s.get("basis") == "official" for s in m["sources"])
        if m["status"] != "needs_review" and not (read and is_day(m["last_verified"])):
            bad("a confirmed status needs an official source that was read, and last_verified")
        if m["effect_basis"] == "document" and not read:
            bad("effect_basis document needs an official source that was read")
    return errors


def check_agreements(doc, commodities):
    """Same contract for company pacts: every change names a company and a source."""
    errors, seen = [], set()
    if doc.get("schema_version") != SCHEMA:
        errors.append(f"schema_version must be {SCHEMA}")
    for a in doc.get("agreements", []):
        aid = a.get("id") or "(no id)"

        def bad(text):
            errors.append(f"{aid}: {text}")

        if set(a) != PACT_FIELDS:
            bad(f"fields differ: {sorted(set(a) ^ PACT_FIELDS)}")
            continue
        if aid in seen:
            bad("duplicate id")
        seen.add(aid)
        if not a["commodities"] or set(a["commodities"]) - commodities:
            bad(f"unknown commodity {sorted(set(a['commodities']) - commodities)}")
        if any(not re.fullmatch(r"[A-Z]{3}", iso) for iso in a["iso3s"]):
            bad("iso3s must be three capitals")
        if a["kind"] not in LABELS["pact_kind"] or a["status"] not in LABELS["pact_status"]:
            bad("kind or status not allowed")
        if not (a["name_ko"] and a["promise_ko"] and a["summary_ko"]):
            bad("name_ko, promise_ko and summary_ko are required")
        for change in a["changes"]:
            if not change.get("company") or change.get("type") not in LABELS["pact_change"]:
                bad("change needs a company and a known type")
            date = change.get("date")
            if date is not None and not is_event_date(date) and not re.fullmatch(r"\d{4}", str(date)):
                bad("change date must be a date or null")
            if not is_url(change.get("url")) or change.get("basis") not in BASES:
                bad("change needs url and basis")
        if not a["sources"] or any(not is_url(s.get("url")) or not s.get("label") or s.get("basis") not in BASES for s in a["sources"]):
            bad("needs sources with label, url and basis")
        for pattern in a["match"]:
            try:
                re.compile(pattern)
            except re.error as exc:
                bad(f"bad pattern {pattern!r}: {exc}")
    return errors


def pact_news(reports, agreements, previous=(), today=None):
    """Headlines that say somebody is leaving a pact we track. Auxiliary, like every headline."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    floor = (today - dt.timedelta(days=KEEP_DAYS)).isoformat()
    rows = {r["id"]: {k: r[k] for k in ("id", "date", "title", "title_ko", "url", "agency")} for r in previous}
    for item in reports.get("items", []):
        if item.get("published_at"):
            rows[item["id"]] = {"id": item["id"], "date": item["published_at"][:10], "title": item["title"]["original"],
                                "title_ko": item["title"].get("ko"), "url": item["url"],
                                "agency": item.get("agency_ko") or item.get("agency") or item["source_id"]}
    out, seen = [], set()
    for row in sorted(rows.values(), key=lambda r: (r["date"], r["id"]), reverse=True):
        if row["date"] < floor or not is_url(row["url"]) or not PACT_EXIT.search(row["title"]):
            continue
        ids = [a["id"] for a in agreements if any(re.search(p, row["title"], re.I) for p in a["match"])]
        if ids and row["title"].casefold() not in seen:
            seen.add(row["title"].casefold())
            out.append({**row, "agreement_ids": ids})
    return out


def subject_countries(item, names):
    """Countries the headline is about. 'Anglo American' is not the United States."""
    for iso, rx in ACTORS:
        if rx.search(item["title"]["original"]):
            return [iso]
    tagged = item.get("countries", [])
    if len(tagged) < 2:
        return tagged
    title = item["title"]["original"].lower()
    placed = sorted((title.find(names[iso]["name"].lower()), iso) for iso in tagged if iso in names and names[iso]["name"].lower() in title)
    return [placed[0][1]] if placed else []


def classify(title, measures=(), country=""):
    """Read one headline. None when it is not a government step on output."""
    # In China "production curbs" are the local government's, even inside a price report.
    curbs = country == "China" and re.search(r"\bproduction curbs?\b", title, re.I)
    if RAIL.search(title) and RAIL_PRICE.search(title) and not NOISE.search(title):
        effect = ("decrease" if RAIL_END.search(title) else "increase" if RAIL_DOWN.search(title)
                  else "decrease" if RAIL_UP.search(title) else "unclear")
        return {"lever": "transport", "grounds": ["unstated"], "supply_effect": effect,
                "measure_ids": [m["id"] for m in measures if any(re.search(p, title, re.I) for p in m["match"])]}
    if TRADE.search(title) or (NOISE.search(title) and not curbs):
        return None
    known = [m for m in measures if any(re.search(p, title, re.I) for p in m["match"])]
    easing = bool(EASING.search(title))
    lever = next((key for key, rx in LEVERS if rx.search(title)), None)
    if not lever and not (easing and known):
        return None
    # "Chile orders suspension": the country itself is the authority. A smelter
    # that halts on its own is not.
    acts = r"(?:orders?|bans?|suspends?|halts?|revokes?|lifts?|seizes?|cuts?|curbs?|postpones?|delays?|defers?|restricts?|tightens?|launches|steps? up)"
    named = bool(country) and re.search(rf"\b{re.escape(country)}\b(?:[’']s|:)?\s+(?:\w+\s+)?{acts}\b", title, re.I)
    if not known and not named and not curbs and not AUTHORITY.search(title) and not re.search(r"\bsafety audits?\b", title, re.I):
        return None
    grounds = [key for key, rx in GROUNDS if rx.search(title)]
    # Naming a quota is not news of one: "waiting for RKAB 2027" says nothing about output.
    if lever == "quota" and not easing and not QUOTA_CUT.search(title):
        return None
    effect = "deferred" if DEFERRAL.search(title) else "increase" if easing else "unclear" if lever == "inspection" else "decrease"
    return {"lever": lever or known[0]["lever"], "grounds": grounds or ["unstated"], "supply_effect": effect,
            "measure_ids": [m["id"] for m in known]}


def signals(reports, catalogue, previous=(), today=None):
    """Classify current headlines and keep earlier ones that still pass the rules."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    floor = (today - dt.timedelta(days=KEEP_DAYS)).isoformat()
    names = reports.get("country_names", {})
    board = set(reports.get("boards", {}).get("export_controls", []))
    rows = {}
    for old in previous:
        rows[old["id"]] = {k: old[k] for k in ("id", "date", "iso3", "country_ko", "commodities", "title", "title_ko", "url", "agency", "news")}
        rows[old["id"]]["mine_wide"] = bool(old.get("mine_wide"))
    for item in reports.get("items", []):
        found = subject_countries(item, names)
        rows.pop(item["id"], None)
        if item["id"] in board or len(found) != 1 or not item.get("commodities") or not item.get("published_at"):
            continue
        rows[item["id"]] = {
            "id": item["id"], "date": item["published_at"][:10], "iso3": found[0],
            "country_ko": names.get(found[0], {}).get("name_ko") or found[0], "commodities": item["commodities"],
            "title": item["title"]["original"], "title_ko": item["title"].get("ko"), "url": item["url"],
            "agency": item.get("agency_ko") or item.get("agency") or item["source_id"], "news": item.get("publisher_type") == "news",
            "mine_wide": bool(item.get("mine_wide")),
        }
    out = []
    for row in rows.values():
        if row["date"] < floor or not is_url(row["url"]):
            continue
        measures = [m for m in catalogue.get(row["iso3"], {}).get("measures", []) if set(m["commodities"]) & set(row["commodities"])]
        verdict = classify(row["title"], measures, names.get(row["iso3"], {}).get("name", ""))
        if verdict:
            out.append({**row, **verdict})
    out.sort(key=lambda r: (r["date"], r["id"]), reverse=True)
    # The same story often arrives through two feeds.
    seen = set()
    return [r for r in out if (key := (r["iso3"], r["title"].casefold())) not in seen and not seen.add(key)]


def public_measure(m, doc):
    row = {k: v for k, v in m.items() if k != "match"}
    row.update(iso3=doc["iso3"], country_ko=doc["country_ko"],
               confirmed=m["status"] != "needs_review",
               events=sorted(m["events"], key=lambda e: e["date"], reverse=True))
    return row


def load_catalogue():
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(CATALOGUE.glob("*.json"))}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("validate", "build"))
    parser.add_argument("--reports", type=Path, default=REPORTS)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)

    reports = json.loads(args.reports.read_text(encoding="utf-8"))
    catalogue = load_catalogue()
    known = set(reports["commodity_labels"])
    pacts = json.loads(AGREEMENTS.read_text(encoding="utf-8"))
    problems = [f"{iso}: {e}" for iso, doc in catalogue.items() for e in check(doc, iso, known)]
    problems += [f"agreements: {e}" for e in check_agreements(pacts, known)]
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    if args.command == "build":
        previous = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {}
        doc = {
            "schema_version": SCHEMA, "generated_at": reports["generated_at"], "labels": LABELS,
            "measures": [public_measure(m, d) for d in catalogue.values() for m in d["measures"]],
            "signals": signals(reports, catalogue, previous.get("signals", [])),
            "agreements": [{k: v for k, v in a.items() if k != "match"} for a in pacts["agreements"]],
            "agreement_news": pact_news(reports, pacts["agreements"], previous.get("agreement_news", [])),
        }
        args.out.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{len(doc['measures'])} measures, {len(doc['signals'])} signals")
    else:
        print(f"ok: {', '.join(catalogue)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
