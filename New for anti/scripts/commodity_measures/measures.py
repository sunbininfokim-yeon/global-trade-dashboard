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
GOLD = HERE / "tests" / "gold_headlines.json"
DROPPED = HERE.parent / "commodity_reports" / "logs" / "dropped_headlines.json"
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
    r"|\b(?:ESDM|SMA|Sernageomin|NRC|ANM|Ibama|MIIT|NDRC|NEA|DGMS|EPA|MSHA|official says|Centre|CM|chief minister|Govt|Satgas|Kementerian|Menteri|Pemerintah|Dirjen|Bahlil|Beijing|Jakarta|Kinshasa)\b"
    r"|\b(?:Alberta|Queensland|New South Wales|NSW|Western Australia|British Columbia|Quebec|Saskatchewan|Ontario|Inner Mongolia|Shanxi|Sichuan)\b"
    r"|\b(?:gobierno|ministerio|tribunal|governo|minist[eé]rio|justi[çc]a)\b"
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
    ("suspension", r"\b(?:suspend|suspension|halt|shut ?down|shutter|stoppage)\w*|\b(?:orders?|forc\w+)\b.{0,40}\b(?:close|closure|stop)\w*|\bdihentikan\b|\bdibekukan\b|\bpenghentian\b|停产|关停|停工|\b(?:suspende|paraliza|clausura|interdita|paralisa)\b"),
    ("permit", r"\bmoratorium\b.{0,30}\b(?:smelters?|mines?|mining|tambang|permits?)\b|\brem\b.{0,20}\bpembangunan smelter\b|\b(?:revok|cancel|withdr[ae]w)\w*\b.{0,40}\b(?:licen[cs]e|permit|concession)|\b(?:licen[cs]e|permit|concession)s?\b.{0,40}\b(?:revok|cancel|denied|reject)|\bizin\b.{0,30}\bdicabut|\bcabut\b.{0,30}\bizin|吊销"),
    ("quota", r"\b(?:quotas?|output cap|production cap|output curbs?|production curbs?|ore curbs?)\b|\bRKAB\b|\bkuota produksi\b|\bpembatasan produksi\b|\b(?:di)?batasi\b.{0,12}\bproduksi\b|\bproduksi\b.{0,40}\bdibatasi\b|\bpengajuan produksi\b.{0,60}\brestui|\bpemangkasan\b.{0,25}\b(?:kuota|produksi|RKAB)\b|\b(?:pangkas|potong|tahan|rem|kendalikan|patok)\w*\b.{0,25}\b(?:kuota|produksi)\b|\bproduksi\b.{0,40}\b(?:dikendalikan|dipangkas|dipotong)\b|\b(?:curb|cut|slash|limit|reduc|cap)\w*\b.{0,20}\b(?:output|production)\b|限产|压减|总量控制"),
    ("inspection", r"\billegal\b.{0,25}\bmining\b.{0,50}\b(?:arrest|jail|raid|deport|shut)\w*|\baudit all mines\b|\breview (?:of )?mine safety\b|\b(?:inspections?|safety audits?|safety checks?|crackdown|safety review)\b|\bpengawasan\b.{0,20}\bkeselamatan\b|\binspeksi\b|\bpenertiban\b|\brazia\b|督察|监察|核查|排查|整治"),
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
# Steps that let more out.
MORE = (
    ("permit", r"\b(?:approv|grant|issu|clear)\w*\b.{0,60}\b(?:mines?|mining|extension|expansion|licen[cs]es?|permits?|smelter|quarry)\b"
               r"|\blicen[cs]es\b.{0,60}\b(?:mine|plant|facility)\b|\bizin\b.{0,20}\b(?:terbit|diterbitkan)\b|\ballows?\b.{0,50}\b(?:mine|mining|ore)\b"),
    ("domestic_obligation", r"\bdomestic market obligation\b"),
    ("support", r"\b(?:approv|launch|announc|unveil|read(?:y|ies)|giv|offer)\w*\b.{0,40}\b(?:incentives?|subsid(?:y|ies)|seedlings)\b"),
    ("royalty", r"\broyalt(?:y|ies)\b.{0,40}\b(?:holiday|relief|cuts?|rais\w+|hikes?|increas\w+|lower\w*)\b|\b(?:rais|hik|cut|lower|propos)\w*\b.{0,40}\broyalt(?:y|ies)\b"),
    ("output_target", r"\b(?:boosts?|accelerates?|expands?)\b.{0,40}\b(?:production|output|paddy|planting|acreage)\b|\b(?:plans?|aims?|targets?|eyes?|vows?)\b.{0,40}\b(?:double|triple|boost|raise|increase|lift)\b.{0,40}\b(?:production|output|acreage)\b"
                      r"|\binvestment to (?:increase|raise|boost)\b.{0,20}\bproduction\b|\btargets?\b.{0,20}\d.{0,40}\breliance\b"
                      r"|\b(?:plans?|aims?|targets?|eyes?|vows?)\b.{0,30}\bhectares?\b.{0,40}\b(?:farmland|planting|self-sufficiency|cultivation)\b"),
)
MORE = tuple((key, re.compile(rx, re.I)) for key, rx in MORE)
# A curb that is denied, requested by outsiders, or only counted afterwards is not a step.
NOT_STEP = re.compile(r"\bPIL\b|\bpetition\b|\brecalls?\b|\bseeks?\b.{0,40}\b(?:probe|audit|inquiry)\b|^bukan\b|\bbukan pangkas\b|\binstead of\b|\badviser\b|\bcapai\b.{0,15}\d|\bajukan\b|\bpermohonan\b|\btalks\b|\bbelum berencana\b", re.I)
# Approvals that put nothing on the market: waste stores, exploration, company deals.
NOT_OUTPUT = re.compile(r"\brepositor(?:y|ies)\b|\bexploration\b|\bshipments?\b|\bsale\b|\bstake\b|\bmerger\b|\bacqui\w+|\btake ?over\b|\breview timetable\b|\bstud(?:y|ies)\b", re.I)
RELIEF = re.compile(r"\bholiday\b|\brelief\b|\bcuts?\b|\blower\w*|\breduc\w+|\bwaiv\w+", re.I)
# Talk about a quota: outlooks, share picks, what a lobby thinks of it.
COMMENT = re.compile(r"\b(?:menakar|untung rugi|prospek|nasib|saham|ramal\w*|dukung|dinilai|defisit|berpotensi|dibayangi|risiko|sebut|terancam|prediksi)\b"
                     r"|\banalysts?\b|\boutlook\b|\bpush(?:es)? (?:smelters|miners|buyers)\b|\boffers?\b.{0,40}\bsupport\b", re.I)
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
# "Proposed not to raise": nothing moves yet, and it is not a rise.
RAIL_HOLD = re.compile(r"\bне (?:повы|индекс|подним)|замороз|обсужда|\b(?:freeze|not (?:to )?rais\w*)\b", re.I)
RAIL_TALK = re.compile(r"\?|обзор|дайджест|разбор|почему|сколько|\bweekly\b|\bexplain", re.I)
# A rail story in Russian that names no other railway is about Russia, whatever border it mentions.
CYRILLIC = re.compile(r"[а-яё]{3}", re.I)
OTHER_RAIL = re.compile(r"Казахстан|КТЖ|Узбек|Белорус|БЖД|Монгол|Украин|Укрзал", re.I)
NATIONWIDE = re.compile(r"\bnationwide\b|\bacross (?:the )?(?:country|india)\b|\bnational\b|\ball mines\b(?!.{0,12}\bin\b)|\bseluruh\b", re.I)
# Named bodies that place a headline when no country name does.
ACTORS = (("RUS", re.compile(r"\bRZD\b|\bRussian Railways\b|РЖД")), ("IDN", re.compile(r"\b(?:ESDM|Bahlil|Minerba)\b")))
PACT_EXIT = re.compile(r"\b(?:quit|leav|withdr[ae]w|exit|abandon|pull(?:s|ed|ing)? out|drops? out|resign|ditch)\w*|\b(?:left|collaps\w+)\b|\b(?:keluar|mundur) dari\b|\bdeixa\w*|退出", re.I)
PACT_FIELDS = {"id", "commodities", "iso3s", "kind", "status", "name_ko", "name_local", "since", "promise_ko", "summary_ko",
               "member_note_ko", "members", "changes", "sources", "match"}
QUOTA_CUT = re.compile(r"\bcut\w*|\bslash|potong|\btahan\b|kendali|patok|\bdirem\b|\bcurb|\breduc|\blower|\blimits?\b|\bcap\b|pembatasan|batasi|dibatasi|\brestui\b|pangkas|tebas|压减|限产", re.I)

# A quota with its tonnage is the decision itself: "RKAB 2027: coal no more than 700 million tons".
QUOTA_SET = re.compile(r"\d[\d.,–—-]*\s?(?:juta|million|mn|mmt|mt)\b", re.I)
QUOTA_UP = re.compile(r"\b(?:tambah|naikkan|dinaikkan|direstui|disetujui|rampung)\b|\b(?:rais|increas|expand)\w*\b", re.I)
# A company trimming its own output, even when a ministry is quoted beside it.
OWN_CUT = re.compile(r"\b(?:smelters?|raksasa|produsen|producers?|giants?|makers?|miners?)\b.{0,30}\b(?:pangkas|potong|cut|cuts|curb|slash|weigh)\b", re.I)
LOBBY = re.compile(r"\b(?:APNI|FINI|Perhapi|Aspebindo|IMI|APBI|GAPKI|DEN)\b")
# What headlines call a country when it is not its formal name.
SHORT = {"Democratic Republic of the Congo": "Congo|DRC|DR Congo", "DR Congo": "Congo|DRC", "Indonesia": "RI|Indonesian government", "United States": "US|U\\.S\\.",
         "United Kingdom": "UK|Britain", "South Korea": "Korea", "Türkiye": "Turkey"}
# "... as trade records expose": the reason, not the step.
CLAUSE = re.compile(r"\s+(?:as|amid|to (?:curb|cut|reduce) imports?)\b", re.I)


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
    title = item["title"]["original"]
    if CYRILLIC.search(title) and RAIL.search(title) and RAIL_PRICE.search(title) and not OTHER_RAIL.search(title):
        return ["RUS"]
    tagged = item.get("countries", [])
    if len(tagged) < 2:
        return tagged
    title = item["title"]["original"].lower()
    placed = sorted((title.find(names[iso]["name"].lower()), iso) for iso in tagged if iso in names and names[iso]["name"].lower() in title)
    return [placed[0][1]] if placed else []


def judge(title, measures=(), country=""):
    """(verdict, None) for a government step on output, else (None, why not)."""
    # In China "production curbs" are the local government's, even inside a price report.
    curbs = country == "China" and re.search(r"\bproduction curbs?\b", title, re.I)
    known = [m for m in measures if any(re.search(p, title, re.I) for p in m["match"])]
    ids = [m["id"] for m in known]
    if RAIL.search(title) and RAIL_PRICE.search(title) and not NOISE.search(title):
        # Market columns name the tariffs too; without a move they are not news of one.
        if RAIL_TALK.search(title) or not any(rx.search(title) for rx in (RAIL_HOLD, RAIL_END, RAIL_DOWN, RAIL_UP)):
            return None, "commentary"
        effect = ("unclear" if RAIL_HOLD.search(title) else "decrease" if RAIL_END.search(title) else "increase" if RAIL_DOWN.search(title)
                  else "decrease" if RAIL_UP.search(title) else "unclear")
        return {"lever": "transport", "grounds": ["unstated"], "supply_effect": effect, "measure_ids": ids}, None
    if TRADE.search(title):
        clause = CLAUSE.split(title, maxsplit=1)[0]
        if clause == title or TRADE.search(clause):
            return None, "trade"
        title = clause
    if NOISE.search(title) and not curbs:
        return None, "market_noise"
    if NOT_STEP.search(title):
        return None, "not_a_step"
    easing = bool(EASING.search(title))
    lever = next((key for key, rx in LEVERS if rx.search(title)), None)
    # Steps that let more out are looked for only when nothing restrictive was found.
    more = next((key for key, rx in MORE if rx.search(title)), None) if not lever else None
    if more and NOT_OUTPUT.search(title):
        more = None
    if not lever and not more and not (easing and known):
        return None, "no_step"
    # "Chile orders suspension": the country itself is the authority. A smelter
    # that halts on its own is not.
    acts = (r"(?:orders?|bans?|suspends?|halts?|revokes?|lifts?|seizes?|cuts?|curbs?|postpones?|delays?|defers?|restricts?|tightens?|launches|steps? up"
            r"|approves?|grants?|licen[cs]es|clears?|issues?|proposes?|plans?|aims?|targets?|eyes?|vows?|raises?|lowers?|bakal|akan"
            r"|slash(?:es)?|invokes?|looks|boosts?|accelerates?|allows?|moves|signals?|urges?|weighs?|jails?|pangkas|batasi|potong)")
    names = "|".join(filter(None, [re.escape(country), SHORT.get(country, "")]))
    named = bool(names) and re.search(rf"\b(?:{names})\b(?:[’']s|:)?\s+(?:to\s+)?(?:\w+\s+)?{acts}\b", title, re.I)
    official = bool(AUTHORITY.search(title))
    if more == "output_target" and not named and not official:
        return None, "no_authority"
    if not known and not named and not curbs and not official and not re.search(r"\bsafety audits?\b|\bcrackdown\b", title, re.I):
        return None, "no_authority"
    if more and not named and not official:
        return None, "no_authority"
    # Naming a quota is not news of one: "waiting for RKAB 2027" says nothing about output.
    if lever == "quota" and re.search(r"\btambah\b.{0,15}\bkuota\b", title, re.I):
        easing = True
    if lever == "quota" and not easing and not QUOTA_CUT.search(title) and not QUOTA_SET.search(title):
        return None, "quota_only_named"
    if lever == "quota" and not curbs and (OWN_CUT.search(title) and not re.search(r"\burges?\b|\bminta\b", title, re.I) or not named and not official and (COMMENT.search(title) or LOBBY.search(title))):
        return None, "commentary"
    grounds = [key for key, rx in GROUNDS if rx.search(title)]
    if more == "royalty":
        effect = "increase" if RELIEF.search(title) else "decrease" if RAIL_UP.search(title) else "unclear"
    elif more:
        effect = "unclear" if more == "domestic_obligation" else "increase"
    else:
        effect = "deferred" if DEFERRAL.search(title) else "increase" if easing else "unclear" if lever == "inspection" else (
            "increase" if lever == "quota" and QUOTA_UP.search(title) and not QUOTA_CUT.search(title) else "decrease")
    return {"lever": lever or more or known[0]["lever"], "grounds": grounds or ["unstated"], "supply_effect": effect, "measure_ids": ids}, None


def classify(title, measures=(), country=""):
    """Read one headline. None when it is not a government step on output."""
    return judge(title, measures, country)[0]


def place(item, names, catalogue):
    """The one country a headline is about; a tracked mine places it when no country name does."""
    found = subject_countries(item, names)
    if len(found) == 1:
        return found
    title = item["title"]["original"]
    sites = {iso for iso, doc in catalogue.items() for m in doc["measures"]
             if m["scope"] == "site" and any(re.search(p, title, re.I) for p in m["match"])}
    return sorted(sites) if not found and len(sites) == 1 else found


def evaluate(gold, catalogue):
    """Score the rules on hand-labelled headlines. `unsure` rows are counted apart, never as right or wrong."""
    names = {iso: {"name": name} for iso, name in gold["country_names"].items()}
    out = {"caught": 0, "missed": [], "false": [], "unsure_caught": 0, "wrong_reading": [], "rows": len(gold["rows"])}
    for row in gold["rows"]:
        item = {"title": {"original": row["title"]}, "countries": row["countries"]}
        found, verdict = place(item, names, catalogue), None
        if len(found) == 1:
            measures = [m for m in catalogue.get(found[0], {}).get("measures", []) if set(m["commodities"]) & set(row["commodities"])]
            verdict = classify(row["title"], measures, names.get(found[0], {}).get("name", ""))
        if row["label"] == "yes":
            if not verdict:
                out["missed"].append(row["title"])
                continue
            out["caught"] += 1
            got = {"iso3": found[0], "lever": verdict["lever"], "supply_effect": verdict["supply_effect"]}
            if got != row["expect"]:
                out["wrong_reading"].append((row["title"], row["expect"], got))
        elif verdict:
            if row["label"] == "unsure":
                out["unsure_caught"] += 1
            else:
                out["false"].append(row["title"])
    total = out["caught"] + len(out["missed"])
    shown = out["caught"] + len(out["false"])
    out["recall"] = out["caught"] / total if total else None
    out["precision"] = out["caught"] / shown if shown else None
    return out


def review(reports, dropped, catalogue):
    """Headlines that look like a step but were not shown, with the reason. For a person to read."""
    names, rows = reports.get("country_names", {}), []
    board = {i for ids in reports.get("boards", {}).values() for i in ids}
    for item in reports.get("items", []):
        if item["id"] in board:
            continue
        found = place(item, names, catalogue)
        iso = found[0] if len(found) == 1 else ""
        verdict, why = judge(item["title"]["original"], catalogue.get(iso, {}).get("measures", []), names.get(iso, {}).get("name", ""))
        if verdict and len(found) != 1:
            rows.append(("no_single_country", item["source_id"], item["title"]["original"]))
        elif why in ("no_authority", "commentary"):
            rows.append((why, item["source_id"], item["title"]["original"]))
    for row in dropped:
        verdict, why = judge(row["title"])
        if verdict or why == "no_authority":
            rows.append((row["reason"], row["source_id"], row["title"]))
    return sorted(set(rows))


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
        found = place(item, names, catalogue)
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
    # One order for all mines makes a dozen headlines: the first of a week stands for them.
    wide = {}
    for r in sorted((r for r in out if r["mine_wide"]), key=lambda r: (r["date"], not NATIONWIDE.search(r["title"]), r["id"])):
        first = wide.setdefault((r["iso3"], r["lever"]), [])
        if not first or (dt.date.fromisoformat(r["date"]) - dt.date.fromisoformat(first[-1]["date"])).days > 7:
            first.append(r)
    keep = {r["id"] for rows_ in wide.values() for r in rows_}
    out = [r for r in out if not r["mine_wide"] or r["id"] in keep]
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
    parser.add_argument("command", choices=("validate", "build", "evaluate", "review"))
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
    if args.command == "evaluate":
        got = evaluate(json.loads(GOLD.read_text(encoding="utf-8")), catalogue)
        print(f"{got['rows']} headlines | recall {got['recall']:.0%} ({got['caught']}/{got['caught'] + len(got['missed'])})"
              f" | precision {got['precision']:.0%} | false {len(got['false'])} | unsure shown {got['unsure_caught']}")
        for key in ("missed", "false", "wrong_reading"):
            for row in got[key]:
                print(f"  {key}: {row}")
        return 0
    if args.command == "review":
        dropped = json.loads(DROPPED.read_text(encoding="utf-8"))["rows"] if DROPPED.exists() else []
        for why, source, title in review(reports, dropped, catalogue):
            print(f"{why:18} {source:26} {title[:130]}")
        return 0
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
