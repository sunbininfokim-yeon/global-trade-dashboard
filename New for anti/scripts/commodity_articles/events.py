#!/usr/bin/env python3
"""Supply issues in detail: what caused it, how far it has gone, who feels it, and which headlines are one event.

  events.py evaluate      score Gemini on tests/gold_events.json (needs GEMINI_API_KEY)

Curated measures and export controls are events already: their own steps and the headlines tied to
them join without asking. The other issue headlines go to Gemini once each.
A second, short question then merges the events that are the same thing told
again. Answers are checked before use: events merge only when they share a
commodity and a country, and a quantity must stand in the headline. Which way
supply moves, and how important an event is, come from rules here.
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
# What is being done. The direction for each market follows from it (see effects_of).
MOVES = ("export_curb", "export_ease", "import_curb", "import_ease", "output_down", "output_up", "demand_up", "demand_down", "route_cut", "route_open", "none")
BATCH = 25
MAX_PER_RUN = 250
REMEMBER_DAYS = 60
MERGE_BATCH = 60

PROMPT = """You read supply-issue headlines for a commodity analyst. Use the headline only; never add facts from memory.

For each numbered item return:
- "n": its number.
- "flows": true if the headline is about something that itself changes, or may change, the supply, demand or trade of a commodity. False for rescue work and death tolls after an accident, court or personal disputes, opinion and analysis of a policy already made, a trade body's or company's wishes about how quotas are shared, share prices, licences for research, a buyer securing supply, and nuclear fuel or reactor steps that do not change uranium supply.
- "country": ISO 3166 alpha-3 code of the country where it happens or whose government acts ("EUU" for the European Union, "" if not clear). For a trade measure it is the country imposing it, not its target.
- "cause": "disruption" (accident, cyber incident, strike, shutdown, shortage of power or ore, maintenance, guidance cut, and their end), "capacity" (new output or expansion that has begun), "policy" (a government's production quota, mining permit, royalty, domestic-supply or blending rule), "trade" (export or import ban, licence, quota, duty, tariff, anti-dumping, sanctions, customs rule), "logistics" (route, port, rail, freight, ships attacked), "demand" (buyers need more or less).
- "move": the measure or event itself, not its cancellation: "export_curb" (export ban, quota, duty, licence), "export_ease" (export duty cut, exemption), "import_curb" (tariff, anti-dumping, import quota), "import_ease" (wider duty-free quota, imports cleared), "output_down", "output_up", "demand_up", "demand_down", "route_cut", "route_open", or "none". A lifted export ban is move "export_curb" with stage "ended"; a delayed one is "export_curb" with stage "delayed".
- "stage": how far that move has gone: "considered" (weighed, asked for, proposed, under investigation, a delay being discussed), "announced" (decided or dated but not yet in effect), "in_force" (in effect or happening now, including an extension or a review that keeps it), "delayed" (postponement decided), "ended" (lifted, cleared, resumed, expired), "unclear".
- "size": a quantity with its unit exactly as written in the headline, such as "250 Juta Ton", "70%" or "45 producers". Empty if none. Dates, years, prices and death tolls are not sizes.
- "name_ko": a short neutral Korean name of the underlying event, without its stage: who, what commodity, what measure. For example "짐바브웨 리튬 정광 수출 금지" for a headline that says the ban is confirmed, criticised, delayed or lifted.

Return a JSON array with one object per item.

Items:
{items}"""
_S = {"type": "STRING"}
SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["n", "flows", "country", "cause", "move", "stage", "size", "name_ko"], "properties": {
    "n": {"type": "INTEGER"}, "flows": {"type": "BOOLEAN"}, "country": _S, "cause": {"type": "STRING", "enum": list(CAUSES)},
    "move": {"type": "STRING", "enum": list(MOVES)}, "stage": {"type": "STRING", "enum": list(STAGES)}, "size": _S, "name_ko": _S}}}

MERGE_PROMPT = """These numbered entries were made one headline at a time, so one real-world event often appears several times under different names. Put together the entries that are the same underlying event.

Same event: one measure, accident or incident at different moments or in different words -- a ban announced, criticised, asked to be delayed, partly eased or lifted is still one event; reports of one quota decision and of its effects are one event; one company or mine stopping, extending the stop and restarting is one event.
Different events: another country's measure, another commodity's measure, another company or site, another product's anti-dumping case.

Return a JSON array with one object per group of two or more: "same" lists the numbers, "name_ko" is the best short neutral Korean name without its stage. Leave out entries that stand alone. Do not force a match; when unsure, leave it out.

Entries:
{items}"""
MERGE_SCHEMA = {"type": "ARRAY", "items": {"type": "OBJECT", "required": ["same", "name_ko"], "properties": {
    "same": {"type": "ARRAY", "items": {"type": "INTEGER"}}, "name_ko": _S}}}

SUPPLY = {"decrease": "down", "increase": "up"}
DISRUPTIVE = {"suspension", "strike", "closure"}
FLIP = {"up": "down", "down": "up"}
NOT_SIZE = re.compile(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b|[$€£¥]|\bUSD\b|^(?:19|20)\d\d$|\bdays?\b|death|dead|killed", re.I)
IS_SIZE = re.compile(r"\d[\d.,]*\s*(?:%|[^\W\d_]{2,})|\d[\d.,]*\s+[^\W\d_]", re.I)


def squeeze(text):
    return re.sub(r"\s+", " ", str(text)).strip()


def clean(answer, title):
    """Keep only what can be checked or is one of the allowed words."""
    size = squeeze(answer.get("size") or "")
    if not IS_SIZE.search(size) or NOT_SIZE.search(size) or size.casefold() not in squeeze(title).casefold():
        size = ""
    country = str(answer.get("country") or "")
    pick = lambda key, allowed, other: answer.get(key) if answer.get(key) in allowed else other
    return {"cause": pick("cause", CAUSES, None), "move": pick("move", MOVES, "none"), "stage": pick("stage", STAGES, "unclear"),
            **({"size": size} if size else {}), **({"country": country} if re.fullmatch(r"[A-Z]{3}", country) else {})}


def effects_of(move, where):
    """Whose supply or demand moves. An export curb keeps goods at home; an import curb keeps them out."""
    if move in ("export_curb", "export_ease"):
        home = "up" if move == "export_curb" else "down"
        return [{"where": where, "side": "supply", "dir": home}, {"where": "WLD", "side": "supply", "dir": FLIP[home]}]
    if move in ("import_curb", "import_ease"):
        return [{"where": where, "side": "supply", "dir": "down" if move == "import_curb" else "up"}]
    if move in ("output_down", "output_up", "demand_down", "demand_up"):
        kind, way = move.split("_")
        return [{"where": where, "side": "supply" if kind == "output" else "demand", "dir": way}]
    if move in ("route_cut", "route_open"):
        return [{"where": "WLD", "side": "supply", "dir": "down" if move == "route_cut" else "up"}]
    return []


def kin(a, b):
    return bool(set(a["commodities"]) & set(b["commodities"]) and set(a["countries"]) & set(b["countries"]))


def from_measures(measures):
    out = {}
    for m in measures:
        out["m:" + m["id"]] = {
            "id": "m:" + m["id"], "name_ko": m["name_ko"], "commodities": m["commodities"], "countries": [m["iso3"]], "curated": True,
            "cause": "disruption" if m["kind"] == "supply_factor" or (m["lever"] in DISRUPTIVE and m.get("scope") == "site") else "logistics" if m["lever"] == "port_handling" else "policy",
            "effects": [{"where": m["iso3"], "side": "supply", "dir": SUPPLY[m["supply_effect"]]}] if m["supply_effect"] in SUPPLY else []}
    return out


def group(rows, measures, previous=None, budget=None, today="", ask=None, merge=None, patient=False, controls=(), sweep=False):
    """Attach detail and event to issue rows; return the events that have articles, most important first.

    patient: leave a short queue for a later run, so the fixed part of the prompt is not paid six times a day.
    """
    previous = previous or {}
    events = from_measures(measures)
    for c in controls:
        events["x:" + c["id"]] = {"id": "x:" + c["id"], "name_ko": c["name_ko"], "commodities": c["commodities"], "countries": [c["iso3"]], "curated": True,
                                  "cause": "trade", "effects": effects_of("export_curb", c["iso3"]), "stage": c["stage"]}
    # News may already be grouped under a name of its own when a measure or control arrives.
    arrived = {"x:" + c["id"] for c in controls} - {e["id"] for e in previous.get("events", [])}
    oldest = back(today, REMEMBER_DAYS)
    for e in previous.get("events", []):
        if not e.get("curated") and "move" in e and e.get("last", "") >= oldest:
            events[e["id"]] = {k: e[k] for k in ("id", "name_ko", "commodities", "countries", "last", "move") if k in e}
    known = {(r["id"], r["title"]): r for r in previous.get("items", []) if (r.get("detail") or {}).get("move")}
    todo = []
    for row in rows:
        action = row.pop("action", None)
        if row["type"] != "issue" and not ((row["id"], row["title"]) in known and row["type_by"] == "gemini"):
            continue
        tied = next(("m:" + i for i in row.get("measure_ids", []) if "m:" + i in events), None)
        old = known.get((row["id"], row["title"]))
        if row.get("control"):
            row["event"] = "x:" + row["control"]
            row["detail"] = {"stage": events[row["event"]]["stage"]}
        elif tied:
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
    todo, state, fresh = todo[:MAX_PER_RUN], {}, set()
    if patient and len(todo) < BATCH:
        todo = []
    ask = ask or (lambda prompt: call(prompt, SCHEMA, budget, state))
    merge = merge or (lambda prompt: call(prompt, MERGE_SCHEMA, budget, state))
    for at in range(0, len(todo), BATCH):
        batch = todo[at:at + BATCH]
        answers = ask(PROMPT.replace("{items}", json.dumps([{"n": n, "title": r["title"], "goods": r["commodities"][:4]} for n, r in enumerate(batch)], ensure_ascii=False)))
        if answers is None:
            break
        by_n = {a.get("n"): a for a in answers}
        for n, row in enumerate(batch):
            a = by_n.get(n)
            if not a:
                continue
            row["detail"] = clean(a, row["title"])
            if a.get("flows") is False and row["type_by"] != "measure":
                row["detail"]["flows"] = False
                row["type"] = "other"
                row.pop("impact", None)
                continue
            place, name = row["detail"].get("country"), squeeze(a.get("name_ko") or "")[:60]
            # The acting country leads; the tagger's countries help related headlines meet.
            countries = list(dict.fromkeys(([place] if place else []) + row["countries"]))
            if not name or not countries:
                continue
            new = {"name_ko": name, "commodities": list(row["commodities"]), "countries": countries, "title": row["title"]}
            event = next((e for e in events.values() if e["name_ko"] == name and kin(e, new)), None)
            if not event:
                key = "e" + hashlib.sha1(f"{name}|{row['id']}".encode()).hexdigest()[:10]
                event = events[key] = {"id": key, **new}
                fresh.add(key)
            event["last"] = max(event.get("last", ""), row["date"])
            row["event"] = event["id"]
    if fresh or sweep or (arrived and not patient):
        join(rows, events, fresh | arrived, merge, sweep)
    return summarise(rows, events, today, oldest)


def join(rows, events, fresh, merge, sweep=False):
    """Ask once per run which of the new events are something already on the list; a sweep asks about them all."""
    near = [e for e in events.values() if sweep or e["id"] in fresh or any(kin(e, events[f]) for f in fresh)]
    # By country first: one country's coal-and-nickel quota must sit beside the nickel headlines about it.
    near.sort(key=lambda e: (e["countries"][0], e["commodities"][-1], e["id"]))
    moved = {}
    for at in range(0, len(near), MERGE_BATCH):
        part = near[at:at + MERGE_BATCH]
        items = [{"n": n, "name": e["name_ko"], "goods": e["commodities"][:3], "countries": e["countries"][:3], **({"headline": e["title"][:110]} if e.get("title") else {})} for n, e in enumerate(part)]
        for g in merge(MERGE_PROMPT.replace("{items}", json.dumps(items, ensure_ascii=False))) or []:
            chosen = [part[n] for n in dict.fromkeys(g.get("same") or []) if isinstance(n, int) and 0 <= n < len(part) and part[n]["id"] not in moved]
            # One wrong member must not spoil a group: whatever does not fit the first lead gets its own.
            while len(chosen) > 1:
                # A curated measure keeps its place, then an event already on the list, then the first.
                lead = min(chosen, key=lambda e: (not e["id"].startswith("x:"), not e.get("curated"), e["id"] in fresh))
                joined = [e for e in chosen if e is not lead and not e.get("curated") and kin(e, lead)]
                chosen = [e for e in chosen if e is not lead and e not in joined]
                for e in joined:
                    moved[e["id"]] = lead["id"]
                    lead["last"] = max(lead.get("last", ""), e.get("last", ""))
                    if not lead.get("curated"):
                        for field in ("commodities", "countries"):
                            lead[field] = list(dict.fromkeys(lead[field] + e[field]))
                if joined and not lead.get("curated") and lead["id"] in fresh and squeeze(g.get("name_ko") or ""):
                    lead["name_ko"] = squeeze(g["name_ko"])[:60]
    for old in moved:
        del events[old]
    for row in rows:
        seen = set()
        while row.get("event") in moved and row["event"] not in seen:
            seen.add(row["event"])
            row["event"] = moved[row["event"]]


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
        e = {k: v for k, v in e.items() if k != "title"}
        own = sorted(held.get(key, []), key=lambda r: r["date"], reverse=True)
        if not own:
            if not e.get("curated") and e.get("last", "") >= oldest:
                out.append({**e, "count": 0, "score": 0})  # remembered so a later headline can still join
            continue
        details = [r["detail"] for r in own]
        e = dict(e, count=len(own), first=own[-1]["date"], last=own[0]["date"],
                 stage=next((d["stage"] for d in details if d.get("stage", "unclear") != "unclear"), "unclear"))
        if e["id"].startswith("x:"):
            # What the control row says was checked against the text; headlines only add to it.
            told = next((r["detail"]["stage"] for r in own if r["kind"] != "control" and r["detail"].get("stage", "unclear") != "unclear"), None)
            e["stage"] = events[key]["stage"]
            if told and told != e["stage"]:
                e["told"] = told
        e.setdefault("cause", None)
        topic = next((r["topic"] for r in own if r.get("topic")), None)
        if topic:
            e["topic"] = topic
        votes = [d["cause"] for d in details if d.get("cause")]
        if votes and not e.get("curated"):
            e["cause"] = max(set(votes), key=lambda c: (votes.count(c), c))
        if not e.get("curated"):
            moves = [d["move"] for d in details if d.get("move", "none") != "none"]
            e["move"] = max(set(moves), key=lambda m: (moves.count(m), m)) if moves else "none"
            e["effects"] = effects_of(e["move"], e["countries"][0])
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
    points += bool(e.get("topic"))  # an issue the trade watches in that country
    points += bool(e.get("size")) + (e["count"] >= 3) + (e["count"] >= 6) + (e["count"] >= 12)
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
    for field in ("cause", "move", "stage"):
        print(f"{field} {sum(r['detail'][field] == g[field] for r, g in both)}/{len(both)}")
    same = lambda a, b, k: a.get(k) and a.get(k) == b.get(k)
    pairs = [(bool(same(a[0], b[0], "event")), a[1]["event"] == b[1]["event"]) for i, a in enumerate(both) for b in both[i + 1:]]
    hit = sum(x and y for x, y in pairs)
    print(f"사건 묶기 정밀도 {hit}/{sum(x for x, _ in pairs)}  재현율 {hit}/{sum(y for _, y in pairs)} (기사 쌍)")
    for r, g in got:
        wrong = [f"flows {r['type'] == 'issue'}"] if (r["type"] == "issue") != g["flows"] else [f"{k} {r['detail'][k]}!={g[k]}" for k in ("cause", "move", "stage") if g["flows"] and r["detail"][k] != g[k]]
        print(f"   [{', '.join(wrong) or 'ok'}] {r.get('event', '-')} / {g['event']}: {g['title'][:80]} | {r['detail'].get('size', '')}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("evaluate",))
    parser.parse_args()
    evaluate()
