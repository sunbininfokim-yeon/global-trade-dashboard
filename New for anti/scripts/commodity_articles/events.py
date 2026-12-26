#!/usr/bin/env python3
"""Supply issues in detail: what caused it, how far it has gone, who feels it, and which headlines are one event.

  events.py evaluate      score Gemini on tests/gold_events.json (needs GEMINI_API_KEY)

Curated measures are events already: their own steps and the headlines tied to
them join without asking. The other issue headlines go to Gemini once each.
Its answer is checked before use: a headline joins an event only when they
share a commodity and a country, and a quantity must stand in the headline.
How important an event is comes from rules here, never from the model.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from classify import call

HERE = Path(__file__).resolve().parent
CAUSES = {"disruption": "생산 차질", "capacity": "증산·재가동", "policy": "생산·자원 정책", "trade": "무역 조치", "logistics": "물류", "demand": "수요"}
STAGES = {"considered": "검토", "announced": "확정·예고", "in_force": "진행 중", "delayed": "연기", "ended": "해제·종료", "unclear": "단계 불명"}
BATCH = 25
MAX_PER_RUN = 250
REMEMBER_DAYS = 60

PROMPT = """You read supply-issue headlines for a commodity analyst. Use the headline only; never add facts from memory.

For each item return:
- "flows": true if the headline is about something that itself changes, or may change, the supply, demand or trade of a commodity. False for rescue work and death tolls after an accident, court or personal disputes, opinion pieces, trade-body wishes, share prices, licences for research, and nuclear fuel or reactor steps that do not change uranium supply.
- "country": ISO 3166 alpha-3 code of the country where it happens or whose government acts ("EUU" for the European Union, "" if not clear).
- "cause": "disruption" (accident, strike, shutdown, attack, shortage of power or ore, maintenance, guidance cut), "capacity" (new output, restart, expansion that has begun), "policy" (a government's production quota, mining permit, royalty, domestic-supply or blending rule), "trade" (export or import ban, licence, quota, duty, tariff, anti-dumping, sanctions, customs rule), "logistics" (route, port, rail, freight), "demand" (buyers need more or less).
- "stage": how far it has gone by this headline: "considered" (weighed, asked for, proposed, under investigation, feared), "announced" (decided or dated but not yet in effect), "in_force" (in effect or happening now, including an extension), "delayed" (postponed), "ended" (lifted, cleared, resumed, expired), "unclear".
- "effects": up to 2 objects {"where": ISO alpha-3 or "WLD" for buyers in the rest of the world, "side": "supply" or "demand", "dir": "up" or "down"}. Think about whose market: an export ban by X leaves more supply in X and less for WLD; an import tariff by X means less supply in X and less demand for the exporters it targets; a mine halt in X means less supply in WLD. Empty if the headline does not let you tell.
- "size": the quantity or number exactly as written in the headline, such as "250 Juta Ton" or "45 producers". Empty if none. Never convert or translate it. Prices are not a size.
- "event": the id of the known event it belongs to, or "new".
- "name_ko": for "new", a short neutral Korean name for the underlying event, without its stage, such as "짐바브웨 리튬 정광 수출 금지". Headlines in this list about the same underlying event must get exactly the same name_ko. A different country, commodity, company site or legal case is a different event.

Known events:
{events}

Return a JSON array with one object per item, carrying its "key".

Items:
{items}"""
_S = {"type": "STRING"}
SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["key", "flows", "country", "cause", "stage", "effects", "size", "event", "name_ko"], "properties": {
    "key": _S, "flows": {"type": "BOOLEAN"}, "country": _S, "cause": {"type": "STRING", "enum": list(CAUSES)}, "stage": {"type": "STRING", "enum": list(STAGES)},
    "effects": {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["where", "side", "dir"], "properties": {
        "where": _S, "side": {"type": "STRING", "enum": ["supply", "demand"]}, "dir": {"type": "STRING", "enum": ["up", "down"]}}}},
    "size": _S, "event": _S, "name_ko": _S}}}

SUPPLY = {"decrease": "down", "increase": "up"}
DISRUPTIVE = {"suspension", "strike", "closure"}


def squeeze(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def clean(answer, title):
    """Keep only what can be checked or is one of the allowed words."""
    effects = []
    for e in answer.get("effects") or []:
        if isinstance(e, dict) and re.fullmatch(r"[A-Z]{3}", str(e.get("where"))) and e.get("side") in ("supply", "demand") and e.get("dir") in ("up", "down"):
            row = {"where": e["where"], "side": e["side"], "dir": e["dir"]}
            if not any(x["where"] == row["where"] and x["side"] == row["side"] for x in effects):
                effects.append(row)
    size = squeeze(answer.get("size") or "")
    if not (re.search(r"\d|\b(?:two|three|four|five|six|seven|eight|nine|ten|dozens?|half|all)\b", size, re.I) and size.casefold() in squeeze(title).casefold()):
        size = ""
    country = str(answer.get("country") or "")
    return {"cause": answer.get("cause") if answer.get("cause") in CAUSES else None, "stage": answer.get("stage") if answer.get("stage") in STAGES else "unclear",
            "effects": effects[:2], **({"size": size} if size else {}), **({"country": country} if re.fullmatch(r"[A-Z]{3}", country) else {})}


def fits(row, countries, event):
    return bool(set(row["commodities"]) & set(event["commodities"]) and countries & set(event["countries"]))


def from_measures(measures):
    out = {}
    for m in measures:
        out["m:" + m["id"]] = {
            "id": "m:" + m["id"], "name_ko": m["name_ko"], "commodities": m["commodities"], "countries": [m["iso3"]], "curated": True,
            "cause": "disruption" if m["kind"] == "supply_factor" or (m["lever"] in DISRUPTIVE and m.get("scope") == "site") else "logistics" if m["lever"] == "port_handling" else "policy",
            "effects": [{"where": m["iso3"], "side": "supply", "dir": SUPPLY[m["supply_effect"]]}] if m["supply_effect"] in SUPPLY else []}
    return out


def listing(rows):
    return json.dumps([{"key": r["id"], "title": r["title"], "commodities": r["commodities"][:4], "countries": r["countries"][:4]} for r in rows], ensure_ascii=False)


def group(rows, measures, previous=None, budget=None, today="", ask=None):
    """Attach detail and event to issue rows; return the events that have articles, most important first."""
    previous = previous or {}
    events = from_measures(measures)
    oldest = back(today, REMEMBER_DAYS)
    for e in previous.get("events", []):
        if not e.get("curated") and e.get("last", "") >= oldest:
            events[e["id"]] = {k: e[k] for k in ("id", "name_ko", "commodities", "countries", "last") if k in e}
    known = {(r["id"], r["title"]): r for r in previous.get("items", []) if r.get("detail")}
    todo = []
    for row in rows:
        action = row.pop("action", None)
        if row["type"] != "issue" and not ((row["id"], row["title"]) in known and row["type_by"] == "gemini"):
            continue
        tied = next(("m:" + i for i in row.get("measure_ids", []) if "m:" + i in events), None)
        old = known.get((row["id"], row["title"]))
        if tied:
            row["event"] = tied
            row["detail"] = {"stage": {"postponed": "delayed", "ended": "ended"}.get(action, "in_force") if action else "unclear"}
        elif old:
            row["detail"] = old["detail"]
            if old["detail"].get("flows") is False:
                row["type"] = "other"
            elif old.get("event") in events:
                row["event"] = old["event"]
        elif row["type"] == "issue" and row["commodities"] and row["date"] >= oldest:
            todo.append(row)
    todo.sort(key=lambda r: (r["commodities"][0], r["countries"][:1], r["date"], r["id"]))
    todo, state = todo[:MAX_PER_RUN], {}
    ask = ask or (lambda prompt: call(prompt, SCHEMA, budget, state))
    for at in range(0, len(todo), BATCH):
        batch = todo[at:at + BATCH]
        goods = {c for r in batch for c in r["commodities"]}
        near = [e for e in events.values() if goods & set(e["commodities"])]
        near.sort(key=lambda e: e.get("last", ""), reverse=True)
        shown = [{"id": e["id"], "name_ko": e["name_ko"], "countries": e["countries"], "commodities": e["commodities"][:4]} for e in near[:60]]
        answers = ask(PROMPT.replace("{events}", json.dumps(shown, ensure_ascii=False)).replace("{items}", listing(batch)))
        if answers is None:
            break
        by_key = {str(a.get("key")): a for a in answers}
        for row in batch:
            a = by_key.get(row["id"])
            if not a:
                continue
            row["detail"] = clean(a, row["title"])
            if a.get("flows") is False and row["type_by"] != "measure":
                row["detail"]["flows"] = False
                row["type"] = "other"
                row.pop("impact", None)
                continue
            place = row["detail"].get("country")
            countries = set(row["countries"]) | ({place} if place else set())
            event = events.get(str(a.get("event")))
            if not (event and fits(row, countries, event)):
                name = squeeze(a.get("name_ko") or "")[:60]
                if not name or not countries:
                    continue
                event = next((e for e in events.values() if e["name_ko"] == name and fits(row, countries, e)), None)
                if not event:
                    key = "e" + hashlib.sha1(f"{name}|{row['id']}".encode()).hexdigest()[:10]
                    event = events[key] = {"id": key, "name_ko": name, "commodities": list(row["commodities"]), "countries": [place] if place else sorted(countries)[:1]}
            event["last"] = max(event.get("last", ""), row["date"])
            row["event"] = event["id"]
    return summarise(rows, events, today, oldest)


def back(day, days):
    import datetime as dt
    return (dt.date.fromisoformat(day) - dt.timedelta(days=days)).isoformat() if day else ""


def summarise(rows, events, today, oldest):
    held = {}
    for row in rows:
        if row.get("event"):
            held.setdefault(row["event"], []).append(row)
    out = []
    for key, e in events.items():
        own = sorted(held.get(key, []), key=lambda r: r["date"], reverse=True)
        if not own:
            if not e.get("curated") and e.get("last", "") >= oldest:
                out.append({**e, "count": 0, "score": 0})  # remembered so a later headline can still join
            continue
        details = [r["detail"] for r in own]
        e = dict(e, count=len(own), first=own[-1]["date"], last=own[0]["date"],
                 stage=next((d["stage"] for d in details if d.get("stage", "unclear") != "unclear"), "unclear"))
        e.setdefault("cause", None)
        votes = [d["cause"] for d in details if d.get("cause")]
        if votes and not e.get("curated"):
            e["cause"] = max(set(votes), key=lambda c: (votes.count(c), c))
        if not e.get("curated"):
            e["effects"] = next((d["effects"] for d in details if d.get("effects")), [])
        size = next((d["size"] for d in details if d.get("size")), None)
        if size:
            e["size"] = size
        e["score"] = score(e, today)
        out.append(e)
    return sorted(out, key=lambda e: (e["score"], e.get("last", ""), e["id"]), reverse=True)


def score(e, today):
    """Rules anyone can check: how far it has gone, how wide it reaches, how much it is reported, how fresh it is."""
    points = {"in_force": 3, "announced": 3, "delayed": 2, "considered": 1, "ended": 1, "unclear": 0}[e["stage"]]
    points += e["cause"] in ("policy", "trade")
    points += any(x["where"] == "WLD" for x in e.get("effects", []))
    points += bool(e.get("size")) + (e["count"] >= 3) + (e["count"] >= 6)
    points += 2 if e["last"] >= back(today, 3) else 1 if e["last"] >= back(today, 14) else 0
    return points


def evaluate():
    import budget as B
    gold = json.loads((HERE / "tests" / "gold_events.json").read_text(encoding="utf-8"))["items"]
    rows = [{"id": str(n), "title": g["title"], "commodities": g["commodities"], "countries": g["countries"], "date": "2026-12-20", "type": "issue", "type_by": "gemini"}
            for n, g in enumerate(gold)]
    purse = B.Budget(month="evaluation")
    group(rows, [], budget=purse, today="2026-12-20")
    got = [(r, g) for r, g in zip(rows, gold) if r.get("detail")]
    print(f"== 세부 항목: 답 {len(got)}/{len(gold)} · {purse.line()}")
    if not got:
        return
    flows = [(r["type"] == "issue", g["flows"]) for r, g in got]
    print(f"수급 무관 거르기 {sum(a == b for a, b in flows)}/{len(flows)}")
    both = [(r, g) for r, g in got if r["type"] == "issue" and g["flows"]]
    for field in ("cause", "stage"):
        print(f"{field} {sum(r['detail'][field] == g[field] for r, g in both)}/{len(both)}")
    same = lambda a, b, k: a.get(k) and a.get(k) == b.get(k)
    pairs = [(bool(same(a[0], b[0], "event")), a[1]["event"] == b[1]["event"]) for i, a in enumerate(both) for b in both[i + 1:]]
    hit = sum(x and y for x, y in pairs)
    print(f"사건 묶기 정밀도 {hit}/{sum(x for x, _ in pairs)}  재현율 {hit}/{sum(y for _, y in pairs)} (기사 쌍)")
    for r, g in got:
        wrong = [f"flows {r['type'] == 'issue'}"] if (r["type"] == "issue") != g["flows"] else [f"{k} {r['detail'][k]}!={g[k]}" for k in ("cause", "stage") if g["flows"] and r["detail"][k] != g[k]]
        print(f"   [{', '.join(wrong) or 'ok'}] {r.get('event', '-')} / {g['event']}: {g['title'][:80]} {json.dumps(r['detail'].get('effects'))} {r['detail'].get('size', '')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("evaluate",))
    parser.parse_args()
    evaluate()
