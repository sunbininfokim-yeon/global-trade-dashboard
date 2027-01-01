#!/usr/bin/env python3
"""What kind of news is it: a supply event, an outlook, a reading of the present, or a price story.

  classify.py evaluate [--llm]   score the rules (and Gemini) on tests/gold_types.json

Rules settle the headlines that say it plainly. Only the rest go to Gemini, once
each: the answer is carried in commodity_articles_v1.json by id and headline.
Without a key, or on any error, the rules' best guess stands and is marked so.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "commodity_reports"))
from commodity_reports import gemini  # noqa: E402  the endpoint, models and key the build already uses

TYPES = {"issue": "수급 이슈", "outlook": "전망", "status": "현황", "price": "시황", "other": "기타"}
IMPACTS = {"tighter": "공급 부족 쪽", "looser": "공급 여유 쪽", "unclear": "방향 불명"}
BATCH = 40
MAX_PER_RUN = 800

# A regular report says what it is by where it comes from, whatever the headline.
SOURCES = {"us_fas_gain_reports": "status", "int_fao_giews_country_briefs": "status", "us_fas_wmt_circulars": "outlook",
           "us_usda_wasde": "outlook", "us_ers_market_outlook": "outlook", "eu_eurofer_outlook": "outlook"}
# Wording is trusted only for these two. On headlines the rules had not seen, "sure"
# issue and price calls were right 18 of 27 and 4 of 8 times; these were 24 of 24.
TRUSTED = {"status", "outlook"}
RULES = {
    "outlook": r"\b(?:forecasts?|outlook|projections?|projected|projects? (?:a|an|\d)|expect(?:s|ed)?|sees|seen|likely|estimated to|set to|set for|to (?:rise|fall|reach|hit) .{0,30}\b20(?:27|28|29|3\d))\b"
               r"|\bestimates\b|\bworld markets and trade\b|\bWASDE\b|\bwill (?:enter|rise|fall|reach|hit)\b|\blooms?\b"
               r"|\b(?:proyeksi\w*|diproyeksikan|prev[eé]n?|proyecc\w+|perspectivas)\b|预测|展望|预计|прогноз|전망",
    "status": r"\b(?:monthly|weekly|quarterly|annual|yearbook|statistics|statistical|country brief|market report|balance sheet)\b"
              r"|\b(?:output|production|imports?|exports?|stocks?|stockpiles?|inventor\w+|shipments?|consumption|sales)\b.{0,60}\b(?:up|down|rises?|rose|falls?|fell|drops?|dropped|hit|jump\w*|recovers?|grew|declin\w+|steady|record)\b.{0,60}(?:%|\bin (?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|\b(?:high|low)\b|\by/?o/?y\b)"
              r"|\b(?:january|february|march|april|june|july|august|september|october|november|december) 20\d\d\b.{0,40}\bproduction\b|(?:产量|进口量|出口量)|생산량|수출량",
    "price": r"\b(?:prices?|harga|precios?|futures|premiums?|margins?|discounts?|rall(?:y|ies|ied)|rebounds?|selloff|settles?|HPE|FOB|CIF)\b"
             r"|^(?:oil|gold|silver|copper|gas|wheat|corn|soybeans?|nickel|zinc|aluminium|aluminum|brent|wti)\b.{0,25}\b(?:rises?|falls?|slips?|gains?|extends?|climbs?|eases?|edges?|jumps?|drops?|steady|swings?)\b"
             r"|价格|цен[аы]|시세|가격",
    "issue": r"\b(?:shut ?downs?|shutdown|halts?|halted|suspen\w+|strikes?|walkout|force majeure|outages?|blockade|spill\w*|accident|explosion|collapse|flood\w*|trapped|missing"
             r"|quotas?|bans?|banned|curbs?|restrict\w*|embargo|sanctions?|tariffs?|duty|duties|antidumping|anti-dumping|safeguard|export (?:rules?|controls?|tax|levy|permits?|licen[cs]\w+)"
             r"|lev(?:y|ies)|new rules|royalty holiday|tax waiver|guidance|authori[sz]es? (?:imports?|exports?)|clears? .{0,30}exports?|resum\w+|restart\w*|attacks?|disrupt\w*|cuts? (?:output|production))\b"
             r"|\b(?:RKAB|pembatasan|dibatasi|dihentikan|larangan|kebijakan)\b|\bhuelga\b|停产|限产|禁止|出口管制|запрет|скидк|надбавк|\bФАС\b.{0,90}(?:тариф|норматив|бирж|предписан|правил)|приказ\w* ФАС|индексац\w+ тариф|пошлин|эмбарго|забастовк|파업|금지|정지|할당",
}
RULES = {k: re.compile(v, re.I) for k, v in RULES.items()}
# When a guess is needed: a price story about an attack is a price story.
ORDER = ("price", "outlook", "issue", "status")


def by_rule(title, source=None):
    """(type, sure). Sure only for a regular report, or when one trusted kind of wording stands alone."""
    if source in SOURCES:
        return SOURCES[source], True
    hits = [k for k in ORDER if RULES[k].search(title)]
    if len(hits) == 1:
        return hits[0], hits[0] in TRUSTED
    return (hits[0] if hits else "other"), False


PROMPT = """You sort commodity headlines for a supply-and-demand analyst. Judge the headline only; never add facts.

Give each item one "type":
- "issue": something happened or was decided that changes physical supply, demand or trade flows: a mine or plant stops, restarts or has an accident; a strike; a government quota, ban, tariff, duty, export or royalty rule, or one being seriously considered; a producer cuts or raises its production guidance; a blocked route.
- "outlook": looks ahead: forecasts, projections, estimates for a coming season or year, expected deficit or surplus, someone's price forecast.
- "status": reports what already is: output, trade, stock or consumption figures for a past period, and regular statistical or country reports.
- "price": mainly about prices, premiums, margins or market mood, even when it names a cause such as an attack or a stock report.
- "other": company deals, financing, exploration results, project plans, technology, events, opinion, health and safety, politics that does not change flows.
When two fit, choose what the headline is mainly telling the reader. A new mine that is only planned, funded or studied is "other"; one that starts or stops producing is "issue".

For "issue" also give "impact" on supply of the commodity named: "tighter", "looser" or "unclear". Use "unclear" for every other type.

Examples:
"Ero Copper faces extended Brazil mine shutdown" -> issue, tighter
"Alberta proposes two-year lithium royalty holiday" -> issue, looser
"Oil prices settle up 4% as Middle East tanker attacks fan supply concerns" -> price, unclear
"Nornickel sees global palladium market swinging to slight deficit this year" -> outlook, unclear
"Palm Oil Exports Fall 34.8% in October 2026, Stocks Rise" -> status, unclear
"Rio Tinto invests US$518 million in autonomous trains for Pilbara iron ore rail network" -> other, unclear

Headlines may be in any language. Return a JSON array with one object per item, carrying its number "n".

Items:
{items}"""
SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["n", "type", "impact"], "properties": {
    "n": {"type": "INTEGER"}, "type": {"type": "STRING", "enum": list(TYPES)}, "impact": {"type": "STRING", "enum": list(IMPACTS)}}}}


def call(prompt, schema, budget, state, api_key=None, post=None, report=print):
    """One request -> parsed rows, or None when it failed. state remembers the model, or that we should stop."""
    api_key = os.environ.get("GEMINI_API_KEY", "") if api_key is None else api_key
    if not api_key or state.get("stop"):
        return None
    if budget and not budget.open:
        report(f"gemini: monthly limit reached, rules only ({budget.line()})")
        state["stop"] = True
        return None
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json", "responseSchema": schema}}
    for name in [state["model"]] if state.get("model") else gemini.DEFAULT_MODELS:
        try:
            payload = (post or gemini._post)(gemini.ENDPOINT.format(model=name), body, api_key, 60.0)
        except Exception as exc:  # noqa: BLE001 -- sorting is optional, the pool is not
            if getattr(exc, "code", None) == 404:
                continue
            report(f"gemini stopped: {type(exc).__name__} {getattr(exc, 'code', '')} on {name}")
            state["stop"] = True
            return None
        state["model"] = name
        if budget:
            budget.add(payload)
        try:
            rows = json.loads(payload["candidates"][0]["content"]["parts"][0]["text"])
        except (KeyError, IndexError, TypeError, ValueError):
            return []
        return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
    report("gemini: no model answered")
    state["stop"] = True
    return None


def ask(items, budget=None, **kw):
    """items: [{"key", "title"}] -> key -> (type, impact). Missing keys mean no answer. Never raises."""
    out, state = {}, {}
    for at in range(0, len(items), BATCH):
        batch = items[at:at + BATCH]
        rows = call(PROMPT.replace("{items}", json.dumps([{"n": n, "title": i["title"]} for n, i in enumerate(batch)], ensure_ascii=False)), SCHEMA, budget, state, **kw)
        if rows is None:
            break
        for row in rows:
            n = row.get("n")
            if isinstance(n, int) and 0 <= n < len(batch) and row.get("type") in TYPES:
                out[batch[n]["key"]] = (row["type"], row.get("impact") if row.get("impact") in IMPACTS else "unclear")
    return out


def sort_articles(rows, previous=(), answer=ask, patient=False):
    """Set type, type_by and, where known, impact on every row."""
    known = {(r["id"], r["title"]): r for r in previous if r.get("type_by") == "gemini"}
    todo = []
    for row in rows:
        source = row.pop("source", None)
        if row["kind"] in ("measure", "control") or row.get("supply_effect"):
            row.update(type="issue", type_by="measure")
            continue
        old = known.get((row["id"], row["title"]))
        if old:
            row.update(type=old["type"], type_by="gemini", **({"impact": old["impact"]} if "impact" in old else {}))
            continue
        kind, sure = by_rule(row["title"], source)
        row.update(type=kind, type_by="rule" if sure else "guess")
        if not sure:
            todo.append(row)
    answers = {} if patient and len(todo) < BATCH else answer([{"key": r["id"], "title": r["title"]} for r in todo[:MAX_PER_RUN]])
    for row in todo:
        if row["id"] in answers:
            row["type"], impact = answers[row["id"]]
            row["type_by"] = "gemini"
            if row["type"] == "issue" and impact != "unclear":
                row["impact"] = impact
    return rows


def score(name, pairs):
    right = sum(a == b for a, b in pairs)
    print(f"{name}: {right}/{len(pairs)} ({right / len(pairs):.0%})")
    for t in TYPES:
        said, true, both = sum(a == t for a, _ in pairs), sum(b == t for _, b in pairs), sum(a == b == t for a, b in pairs)
        print(f"   {TYPES[t]:<6} 정밀도 {both}/{said}  재현율 {both}/{true}")


def evaluate(use_llm=False):
    gold = json.loads((HERE / "tests" / "gold_types.json").read_text(encoding="utf-8"))["items"]
    answers = ask([{"key": str(n), "title": g["title"]} for n, g in enumerate(gold)]) if use_llm else {}
    for part in ("dev", "test"):
        rows = [(str(n), g, *by_rule(g["title"], g.get("source"))) for n, g in enumerate(gold) if g["set"] == part]
        print(f"== {part}")
        score("규칙만", [(k, g["type"]) for _, g, k, _ in rows])
        sure = [(k, g["type"]) for _, g, k, s in rows if s]
        score(f"규칙이 확신한 {len(sure)}건", sure)
        if answers:
            score("Gemini만", [(answers.get(n, ("", ""))[0], g["type"]) for n, g, _, _ in rows])
            score("규칙+Gemini", [(k if s else answers.get(n, (k, ""))[0], g["type"]) for n, g, k, s in rows])
            if part == "test":
                for n, g, k, s in rows:
                    got = k if s else answers.get(n, (k, ""))[0]
                    if got != g["type"]:
                        print(f"   miss [{'rule' if s else 'llm'}] {got} != {g['type']}: {g['title'][:110]}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("evaluate",))
    parser.add_argument("--llm", action="store_true")
    evaluate(parser.parse_args().llm)
