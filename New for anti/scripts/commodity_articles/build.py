#!/usr/bin/env python3
"""One pool of commodity articles, shared by the trade screens and the resource monitor.

  build.py [--out F]   write public/data/commodity_articles_v1.json

Nothing is collected here. The pool joins what other steps already wrote:
  commodity_reports_v1.json   agency reports and news headlines
  facility_news_v1.json       headlines already tied to a mine, plant or port (scripts/facility_news)
  resource_news_v1.json       market articles picked by hand
  commodity_measures_v1.json  dated government steps and the headlines about them

  export_controls/*.json      export bans, quotas and duties in force (the curated rows)

An article is stored once, by address and then by headline. The boards of
commodity_reports (every regulator's export-control and sanctions notices) stay
out: most name no commodity. The curated control rows do come in, so that a ban
and the news about it read as one supply event (user, 2026-12-26). classify.py then says what kind of news each is, and
events.py sorts supply issues into events.
"""
import argparse
import copy
import datetime as dt
import json
import re
import unicodedata
from pathlib import Path

import budget
import classify
import events
from commodity_reports.issues import issue_for, load_issues  # noqa: E402  classify put the package on the path

DATA = Path(__file__).resolve().parents[2] / "public" / "data"
OUT = DATA / "commodity_articles_v1.json"
SCHEMA = "commodity_articles_v1"
TOPICS = load_issues()
ASK_HOURS = {8, 9, 10, 11, 20, 21, 22, 23}  # UTC
# Resource-monitor commodity -> commodities the articles are tagged with.
GOODS = {"oil": ["oil", "light_oils"], "gas": ["gas"], "coal": ["thermal_coal", "met_coal"], "uranium_ore": ["uranium_ore", "uranium"],
         "steel": ["steel", "steel_hrc", "steel_crc", "steel_coated", "steel_plate", "steel_long", "steel_pipe", "steel_stainless", "steel_semi"]}


def fold(text):
    text = "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c))
    return re.sub(r"[^\w]+", " ", text.lower()).split()


def trade_goods(names):
    """A site's or picked article's commodity, in the words the reports use."""
    return list(dict.fromkeys({"coal": "thermal_coal"}.get(n, n) for n in names))


def article(kind, id_, date, title, title_ko, url, agency, commodities, countries, **more):
    row = {"id": id_, "kind": kind, "date": date or "", "title": title, "title_ko": title_ko, "url": url, "agency": agency,
           "commodities": commodities, "countries": countries}
    row.update({k: v for k, v in more.items() if v})
    return row


# Goods the controls name more finely than the articles do. Goods with no counterpart are left to their own monitor.
CONTROL_GOODS = {"petroleum_products": "light_oils", "jet_fuel": "light_oils", "rapeseed": "canola", "coal": "thermal_coal",
                 "sunflower_oil": "sunflower", "sunflower_seed": "sunflower", "quartz": "silicon", "lithium_black_mass": "lithium"}
CONTROL_WORDS = {"ban": "수출 금지", "quota": "수출 쿼터", "duty": "수출세", "licensing": "수출 허가제", "state_trading": "국영 수출 창구", "levy": "수출 부담금", "min_price": "최저수출가"}
# Where the control covers only part of a commodity, the name has to say which part.
CONTROL_PART = {"idn-nickel-ore": "니켈 원광·정광", "idn-bauxite": "보크사이트 원광·정광", "idn-copper-ore-concentrate": "구리 원광·정광", "idn-tin-ore-ingot": "주석",
                "idn-manganese-chromium-ore": "망간·크롬 원광·정광", "tza-raw-minerals": "금속 원광·정광", "zwe-lithium-ore-concentrates": "리튬 원광·정광",
                "gab-manganese": "망간 원광", "rus-fuel-products": "휘발유·경유 등", "rus-jet-fuel": "제트연료", "chn-refined-fuels": "정제유", "chn-fuel-products": "정제유",
                "chn-fertilizer": "비료", "chn-rare-earths": "중희토류 7종", "cod-cobalt": "채굴 코발트",
                "chn-antimony-superhard": "안티모니·초경질재료", "chn-tungsten-indium": "텅스텐·텔루륨·비스무트·몰리브덴·인듐", "ago-quartz": "석영",
                "ind-lithium-black-mass": "리튬 배터리 블랙매스", "rus-sunflower-oil": "해바라기유·해바라기씨"}
CONTROL_STAGE = {"watch": "considered", "lifted": "ended"}


def controls_in(modules, labels):
    """Curated export controls that touch a commodity the articles know."""
    out = []
    for c in (c for m in modules for c in m["controls"]):
        goods = [g for g in dict.fromkeys(CONTROL_GOODS.get(x, x) for x in c["commodities"]) if g in labels]
        if goods:
            names = "·".join(labels[g] for g in goods[:3]) + (" 등" if len(goods) > 3 else "")
            word = CONTROL_PART.get(c["id"], names)
            out.append({"id": c["id"], "name_ko": f"{c['country_ko']} {word} {CONTROL_WORDS[c['measure_type']]}", "commodities": goods, "iso3": c["iso"],
                        "stage": CONTROL_STAGE.get(c["level"], "in_force"), "text": c["measure_ko"], "url": c["url"], "source": c["source"],
                        # A ban dated ahead is news of the day it was checked, not of a day to come.
                        "date": min(c.get("lifted_at") or c["effective_from"], c["verified_at"]), "reported": c.get("basis") != "official"})
    return out


def collect(reports, measures, facility_news=None, picked=None, controls=()):
    hidden = {i for ids in reports.get("boards", {}).values() for i in ids}
    rows = []
    for i in reports["items"]:
        if i["id"] in hidden or not i.get("commodities") or not i.get("published_at"):
            continue
        rows.append(article("news" if i.get("publisher_type") == "news" else "official", i["id"], i["published_at"][:10], i["title"]["original"],
                            i["title"].get("ko"), i["url"], i.get("agency_ko") or i.get("agency"), i["commodities"], i.get("countries") or [], source=i["source_id"]))
    sites = (facility_news or {}).get("sites", {})
    for x in (facility_news or {}).get("items", []):
        found = [{"id": f, "name": sites[f][0], "iso3": sites[f][1], "kind": sites[f][2]} for f in x["facilities"] if f in sites]
        if found:
            rows.append(article("news", "f:" + x["id"], x["date"], x["title"], x.get("title_ko"), x["url"], x["outlet"],
                                trade_goods(c for f in found for c in sites[f["id"]][3]), sorted({f["iso3"] for f in found}), facilities=found))
    for x in (picked or {}).get("items", []):
        rows.append(article("news", "p:" + x["id"], x.get("date"), x["title"], x.get("title_ko"), x["url"], x["outlet"], trade_goods(x["commodities"]),
                            x.get("countries") or [], summary_ko=x.get("summary_ko"), unread=not x.get("verified")))
    for s in measures["signals"]:
        rows.append(article("news" if s.get("news") else "official", s["id"], s["date"], s["title"], s.get("title_ko"), s["url"], s["agency"],
                            s["commodities"], [s["iso3"]], supply_effect=s["supply_effect"], measure_ids=s["measure_ids"]))
    for m in measures["measures"]:
        for n, e in enumerate(m["events"]):
            rows.append(article("measure", f"{m['id']}:{e['date']}:{n}", e["date"], e["title_ko"], e["title_ko"], e["url"], m["name_ko"], m["commodities"],
                                [m["iso3"]], supply_effect=e.get("supply_effect") or m["supply_effect"], measure_ids=[m["id"]], basis=e["basis"], action=e["action"]))
    for c in controls:
        rows.append(article("control", "x:" + c["id"], c["date"], c["name_ko"], c["name_ko"], c["url"], c["source"], c["commodities"], [c["iso3"]],
                            summary_ko=c["text"], control=c["id"], basis="reported" if c["reported"] else "official"))
    return rows


def merge(rows):
    """Same address or same headline is one article. The dated government step names it best."""
    rank = {"control": 0, "measure": 0, "official": 1, "news": 2}
    out, seen = [], {}
    # The reports' own id comes first so that an answer already paid for is found again.
    for row in sorted(rows, key=lambda r: (rank[r["kind"]], r["id"].startswith(("f:", "p:")))):
        # One page can record several steps of one measure; those stay apart.
        keys = [("url", row["url"], row["date"] if row["kind"] == "measure" else row["id"] if row["kind"] == "control" else ""), ("title", " ".join(fold(row["title"])), "")]
        old = next((seen[k] for k in keys if k in seen), None)
        if old is None:
            out.append(row)
            # A news row on the same page still finds the step recorded from it.
            for k in keys + [("url", row["url"], "")]:
                seen.setdefault(k, row)
            continue
        for field in ("commodities", "countries", "measure_ids"):
            merged = list(dict.fromkeys([*old.get(field, []), *row.get(field, [])]))
            if merged:
                old[field] = merged
        have = {f["id"] for f in old.get("facilities", [])}
        extra = [f for f in row.get("facilities", []) if f["id"] not in have]
        if extra:
            old["facilities"] = old.get("facilities", []) + extra
        for field in ("supply_effect", "title_ko"):
            if row.get(field) and not old.get(field):
                old[field] = row[field]
    return sorted(out, key=lambda r: (r["date"], r["id"]), reverse=True)


def build(data=DATA, previous=None, answer=None, detail=None, patient=False):
    read = lambda p: json.loads((data / p).read_text(encoding="utf-8"))
    maybe = lambda p: read(p) if (data / p).exists() else None
    previous = previous or {}
    reports, measures = read("commodity_reports_v1.json"), read("commodity_measures_v1.json")
    today = reports["generated_at"][:10]
    purse = budget.Budget(previous.get("usage"), today[:7])
    controls = controls_in([m for m in (maybe(f"export_controls/{n}.json") for n in ("agri", "energy", "minerals")) if m], reports["commodity_labels"])
    rows = merge(collect(reports, measures, maybe("facility_news_v1.json"), maybe("resource_news_v1.json"), controls))
    for row in rows:
        issue = issue_for(f"{row['title']} {row.get('title_ko') or ''}", row["countries"], row["commodities"], TOPICS)
        if issue:
            row["topic"] = issue["id"]
    # Once a week every live event is compared again, so pieces that missed each other meet.
    sweep = not patient and (previous.get("swept") or "") <= events.back(today, 7)
    before = copy.deepcopy(purse.ledger)
    classify.sort_articles(rows, previous.get("items", ()), answer or (lambda items: classify.ask(items, purse)), patient)
    found = events.group(rows, measures["measures"], previous, purse, today, detail, detail, patient, controls, sweep=sweep)
    asked = purse.ledger != before  # a stopped or missing Gemini must not use up the week's look
    names = {k: v["name_ko"] for k, v in reports.get("country_names", {}).items() if v.get("name_ko")}
    return {"schema_version": SCHEMA, "types": classify.TYPES, "causes": events.CAUSES, "stages": events.STAGES, "generated_at": reports["generated_at"],
            "goods": GOODS, "commodity_labels": reports["commodity_labels"],
            "topics": [{k: t[k] for k in ("id", "iso3", "name_ko", "why_ko", "commodities", "weights")} for t in TOPICS], "swept": today if sweep and asked else previous.get("swept"), "effects": measures["labels"]["effect"], "country_names": {**names, "WLD": "다른 나라", "EUU": "EU"}, "usage": purse.ledger, "events": found, "items": rows}, purse


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--now", action="store_true", help="ask Gemini even for a short queue")
    args = parser.parse_args(argv)
    previous = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else None
    # Six runs a day, but a short queue waits for one of these two (05:40 and 17:40 KST).
    hour = dt.datetime.now(dt.timezone.utc).hour
    doc, purse = build(previous=previous, patient=previous is not None and not args.now and hour not in ASK_HOURS)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    counts = {}
    for r in doc["items"]:
        counts[r["type"], r["type_by"]] = counts.get((r["type"], r["type_by"]), 0) + 1
    live = [e for e in doc["events"] if e["count"]]
    print(f"{len(doc['items'])} articles, {sum('facilities' in r for r in doc['items'])} with a facility, {len(live)} events")
    print(", ".join(f"{t}/{by} {n}" for (t, by), n in sorted(counts.items())))
    print("budget " + purse.line())
    for e in live[:25]:
        print(f"   {e['score']} {e['count']:>2}건 [{events.STAGES[e['stage']]}] {e['name_ko']} {e.get('size', '')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
