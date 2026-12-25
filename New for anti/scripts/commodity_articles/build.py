#!/usr/bin/env python3
"""One pool of commodity articles, shared by the trade screens and the resource monitor.

  build.py [--out F]   write public/data/commodity_articles_v1.json

Nothing is collected here. The pool joins what other steps already wrote:
  commodity_reports_v1.json   agency reports and news headlines
  commodity_measures_v1.json  dated government steps and the headlines about them
  resource_monitor/countries  facilities, to say which mine or plant a headline names

An article is stored once, by address and then by headline. Export-control
notices stay out: they are shown in the export controls monitor only.

A facility is linked only when its name, its country and its commodity all fit.
A missed link is better than a wrong one, so common words never count as names.
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

import classify

DATA = Path(__file__).resolve().parents[2] / "public" / "data"
OUT = DATA / "commodity_articles_v1.json"
SCHEMA = "commodity_articles_v1"
MAX_SAME_NAME = 3
# Resource-monitor commodity -> commodities the articles are tagged with.
GOODS = {"oil": ["oil", "light_oils"], "gas": ["gas"], "coal": ["thermal_coal", "met_coal"], "uranium_ore": ["uranium_ore", "uranium"],
         "steel": ["steel", "steel_hrc", "steel_crc", "steel_coated", "steel_plate", "steel_long", "steel_pipe", "steel_stainless", "steel_semi"]}
FACILITY_WORDS = set("mine mines mining project refinery smelter plant complex field operation operations colliery deposit".split())
GOODS_WORDS = set("coal copper nickel gold silver zinc lead tin lithium cobalt uranium iron ore oil gas steel platinum palladium bauxite alumina "
                  "aluminum aluminium manganese chromium chrome graphite lng".split())
FILLER = FACILITY_WORDS | GOODS_WORDS | set("open pit opencut opencast underground expansion phase unit works company co ltd llc inc corp pt jsc terminal and of the".split())
# Real facility names that are also everyday words in headlines.
COMMON = set("north south east west northern southern eastern western central center centre middle upper lower new old big great grand little "
             "black white red green blue golden diamond crystal rock stone river lake island islands bay hill hills valley mountain ridge creek spring "
             "summit eagle bear wolf fox lion star sun moon sunrise crown king queen royal prince republic american america union united national "
             "international global world state states federal industry industrial energy power carbon metal metals mineral minerals resource resources "
             "stock market markets trade price prices demand supply output export exports import imports record high boost target first second third "
             "one two three four five six seven eight nine ten flat flood water winter summer victory liberty liberal freedom hope progress pioneer "
             "premier standard general enterprise venture discovery horizon frontier century future alliance atlas apollo phoenix titan delta alpha "
             "beta omega indian chinese russian australian canadian african asian european korean japanese sea gulf ocean pacific atlantic arctic "
             "january february march april may june july august september october november december monday friday bank china".split())


def fold(text):
    text = "".join(c for c in unicodedata.normalize("NFKD", str(text)) if not unicodedata.combining(c))
    return re.sub(r"[^\w]+", " ", text.lower()).split()


def goods(facility):
    return {g for c in facility["commodities"] for g in GOODS.get(c, [c])}


def name_table(facilities, places):
    """Distinctive part of a facility name -> facilities. Place names and everyday words are not names."""
    table = {}
    for f in facilities:
        key = tuple(w for w in fold(re.sub(r"\(.*?\)", " ", f["name"])) if w not in FILLER)
        if not key or key in places or all(w in COMMON or w.isdigit() or len(w) < 3 for w in key):
            continue
        if len(key) == 1 and (len(key[0]) < 4 or key[0] in COMMON):
            continue
        table.setdefault(key, []).append(f)
    return table


def facilities_in(text, countries, commodities, table, longest):
    words, found = fold(text), {}
    for size in range(min(longest, len(words)), 0, -1):
        for at in range(len(words) - size + 1):
            key = tuple(words[at:at + size])
            hits = [f for f in table.get(key, []) if goods(f) & set(commodities)]
            homes = {f["country_iso3"] for f in hits}
            near = set(words[max(0, at - 1):at] + words[at + size:at + size + 1]) & (FACILITY_WORDS | GOODS_WORDS)
            if countries:
                hits = [f for f in hits if f["country_iso3"] in countries]
                if size == 1 and not near and len(key[0]) < 5:
                    continue
            # No country on the article: the name has to carry it alone.
            elif len(homes) != 1 or (size == 1 and not near):
                continue
            if 0 < len(hits) <= MAX_SAME_NAME:
                for f in hits:
                    found.setdefault(f["id"], f)
    return list(found.values())


def article(kind, id_, date, title, title_ko, url, agency, commodities, countries, **more):
    row = {"id": id_, "kind": kind, "date": date, "title": title, "title_ko": title_ko, "url": url, "agency": agency,
           "commodities": commodities, "countries": countries}
    row.update({k: v for k, v in more.items() if v})
    return row


def collect(reports, measures):
    hidden = {i for ids in reports.get("boards", {}).values() for i in ids}
    rows = []
    for i in reports["items"]:
        if i["id"] in hidden or not i.get("commodities") or not i.get("published_at"):
            continue
        rows.append(article("news" if i.get("publisher_type") == "news" else "official", i["id"], i["published_at"][:10], i["title"]["original"],
                            i["title"].get("ko"), i["url"], i.get("agency_ko") or i.get("agency"), i["commodities"], i.get("countries") or [], source=i["source_id"]))
    for s in measures["signals"]:
        rows.append(article("news" if s.get("news") else "official", s["id"], s["date"], s["title"], s.get("title_ko"), s["url"], s["agency"],
                            s["commodities"], [s["iso3"]], supply_effect=s["supply_effect"], measure_ids=s["measure_ids"]))
    for m in measures["measures"]:
        for n, e in enumerate(m["events"]):
            rows.append(article("measure", f"{m['id']}:{e['date']}:{n}", e["date"], e["title_ko"], e["title_ko"], e["url"], m["name_ko"], m["commodities"],
                                [m["iso3"]], supply_effect=e.get("supply_effect") or m["supply_effect"], measure_ids=[m["id"]], basis=e["basis"],
                                names=f"{m['name_local']} {e['title_ko']}"))
    return rows


def merge(rows):
    """Same address or same headline is one article. The dated government step names it best."""
    rank = {"measure": 0, "official": 1, "news": 2}
    out, seen = [], {}
    for row in sorted(rows, key=lambda r: rank[r["kind"]]):
        # One page can record several steps of one measure; those stay apart.
        keys = [("url", row["url"], row["date"] if row["kind"] == "measure" else ""), ("title", " ".join(fold(row["title"])), "")]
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
        old.setdefault("supply_effect", row.get("supply_effect"))
        if old["supply_effect"] is None:
            del old["supply_effect"]
    return sorted(out, key=lambda r: (r["date"], r["id"]), reverse=True)


def link(rows, facilities, places):
    table = name_table(facilities, places)
    longest = max(map(len, table), default=0)
    for row in rows:
        hits = facilities_in(f"{row['title']} {row.pop('names', '')}", row["countries"], row["commodities"], table, longest)
        if hits:
            row["facilities"] = [{"id": f["id"], "name": f["name"], "iso3": f["country_iso3"]} for f in hits]
            if not row["countries"]:
                row["countries"] = sorted({f["country_iso3"] for f in hits})
                row["country_from_facility"] = True
    return rows


def build(data=DATA, previous=(), answer=classify.ask):
    read = lambda p: json.loads((data / p).read_text(encoding="utf-8"))
    reports, measures = read("commodity_reports_v1.json"), read("commodity_measures_v1.json")
    facilities = [f for p in sorted((data / "resource_monitor/countries").glob("*.json")) for f in json.loads(p.read_bytes())]
    places = {tuple(fold(c["name"])) for c in reports.get("country_names", {}).values()}
    places |= {("new", "caledonia"), ("jordan",), ("georgia",), ("niger",), ("chad",), ("guinea",), ("south", "africa"), ("western", "australia"),
               ("queensland",), ("ontario",), ("quebec",), ("alberta",), ("texas",), ("nevada",), ("utah",), ("alaska",), ("arizona",), ("siberia",)}
    rows = link(merge(collect(reports, measures)), facilities, places)
    classify.sort_articles(rows, previous, answer)
    return {"schema_version": SCHEMA, "types": classify.TYPES, "generated_at": reports["generated_at"], "goods": GOODS, "effects": measures["labels"]["effect"], "items": rows}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    previous = json.loads(args.out.read_text(encoding="utf-8"))["items"] if args.out.exists() else []
    doc = build(previous=previous)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{len(doc['items'])} articles, {sum('facilities' in r for r in doc['items'])} linked to a facility")
    counts = {}
    for r in doc["items"]:
        counts[r["type"], r["type_by"]] = counts.get((r["type"], r["type_by"]), 0) + 1
    print(", ".join(f"{t}/{by} {n}" for (t, by), n in sorted(counts.items())))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
