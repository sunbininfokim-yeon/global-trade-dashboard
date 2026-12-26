#!/usr/bin/env python3
"""미국 행정부 보드: 부처별 보고서 · 대통령 지시 · 규제 · 의회 · 예산.

  python3 build.py                 # every engine
  python3 build.py --only reports  # one engine, the rest from state/
  python3 build.py --inspect       # also print a sample per department (Actions log)

Each engine keeps its last good result in state/; a failed engine is reported
in index_v1.json and its previous rows stay on the page.
"""
from __future__ import annotations

import argparse
import faulthandler
import hashlib
import json
import logging
import os
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
logging.getLogger("pypdf").setLevel(logging.CRITICAL)  # thousands of lines about malformed PDFs
from us_exec import budget, directives, focus, korean, legislation, reports, rules, text  # noqa: E402

DATA = HERE.parents[1] / "public" / "data"
OUT, STATE = DATA / "us_executive", HERE / "state"
SINCE = "2025-01-20"  # 현 행정부 출범
CONGRESS = 119
ENGINES = ("directives", "rules", "legislation", "reports")
LIMITS = {"directives": 120, "rules": 120, "legislation": 80}


def load(path: Path, default):
    return json.loads(path.read_text("utf-8")) if path.exists() else default


def dump(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")


def run_engine(name: str, state: dict) -> dict:
    previous = state[name].get("rows", [])
    if name == "directives":
        return directives.collect(SINCE, previous)
    if name == "rules":
        orders = {r["eo_number"] for r in state["directives"].get("rows", []) if r["eo_number"]}
        return rules.collect(SINCE, orders)
    if name == "legislation":
        return legislation.collect(CONGRESS)
    sources = json.loads((HERE / "config" / "report_sources.json").read_text("utf-8"))["sources"]
    return reports.collect(sources, previous, api_key=os.environ.get("DATA_GOV_API_KEY", ""))


def fingerprint(value) -> str:
    return hashlib.sha1((value or "").encode()).hexdigest()[:8]


def translate(state: dict) -> dict:
    """Reports first, then orders, laws and rules; whatever does not fit waits for the next run."""
    memory = load(STATE / "ko.json", {})
    queue = []
    for name, body in (("reports", "abstract"), ("directives", None), ("legislation", "summary"), ("rules", "abstract")):
        rows = state[name].get("rows", [])
        if name == "directives":
            rows = [r for r in rows if r["depts"]]
        if name == "reports":
            rows = [r for r in rows if r.get("tried") or r.get("abstract")]  # the rest still waits for its abstract
            rows = sorted(rows, key=lambda r: (r["flagship"], r["date"] or ""), reverse=True)
        for row in rows:
            known = memory.get(row["id"])
            stale = known and name == "reports" and (known["of"] != fingerprint(row[body]) if known.get("of") else row.get("parser", 1) > 1)
            if not known or stale or (name == "reports" and row.get(body) and not known["body"]):
                queue.append({"key": row["id"], "title": row["title"], "body": (row.get(body) or "") if body else ""})
    result = korean.translate(queue, calls=int(os.environ.get("TRANSLATE_CALLS", "24")))
    texts = {q["key"]: q["body"] for q in queue}
    memory.update({k: {**v, "of": fingerprint(texts[k])} for k, v in result["done"].items()})
    live = {r["id"] for name in ENGINES for r in state[name].get("rows", [])}
    memory = {k: v for k, v in sorted(memory.items()) if k in live}
    dump(STATE / "ko.json", memory)
    print(f"translate: {len(result['done'])}/{len(queue)} error={result['error']}")
    return memory


def publish(state: dict, ko: dict, status: dict, now: str) -> dict:
    budgets = load(DATA / "us_budget" / "budget_live_v1.json", None)
    rows = {name: state[name].get("rows", []) for name in ENGINES}

    def with_ko(row: dict) -> dict:
        found = ko.get(row["id"])
        if found and found.get("of") and "abstract" in row and found["of"] != fingerprint(row["abstract"]):
            return {**row, "title_ko": found["title"]}  # the abstract was replaced; its translation follows
        return {**row, "title_ko": found["title"], "body_ko": found["body"]} if found else row

    def mine(row: dict, dept: str) -> dict:
        own = next(d for d in row["depts"] if d["dept"] == dept)
        rest = {k: v for k, v in row.items() if k not in ("depts", "parser", "budget")}
        clauses = [{"text": c["text"], "amounts": c["amounts"]} for c in row.get("budget") or []
                   if dept in c["depts"] or (not c["depts"] and own["role"] == "directed")]
        return with_ko({**rest, "role": own["role"], "evidence": own["evidence"], "budget": clauses[:2],
                        "others": [d["dept"] for d in row["depts"] if d["dept"] != dept]})

    rules_by_order: dict = {}
    for rule in rows["rules"]:
        for number in rule["orders"]:
            rules_by_order.setdefault(number, []).append(rule)

    hidden = ("tried", "fetch_error", "gone", "landing_url", "year", "ko", "deep", "current", "period_dated", "numeric", "guessed", "again", "parser", "reread")

    def shown(row: dict, area: dict = None) -> dict:
        topic = focus.topic_of(area, row) if area else None
        return with_ko({**{k: v for k, v in row.items() if k not in hidden}, **({"topic": topic} if topic else {})})

    def area_index(area: dict, found: list, sent: list, counts: dict) -> dict:
        per = Counter(r["topic"] for r in found)
        return {"id": area["id"], "dept": area.get("dept"), "name_ko": area["name_ko"], "name_en": area["name_en"], "counts": counts,
                "latest_report": next((r["date"] for r in found if r["date"]), None),
                "topics": [{"id": k, "name_ko": v, "count": per[k]} for k, v in {t["id"]: t["name_ko"] for t in area["topics"]}.items() if per[k]],
                "sources": [{k: s.get(k) for k in ("id", "name", "url", "count", "ok", "error")}
                            for s in focus.sources_of(area, found + sent, state["reports"].get("status", []))]}

    def split(found: list) -> tuple:
        return [r for r in found if not text.to_congress(r)], [r for r in found if text.to_congress(r)]

    areas: dict = {}
    for area in focus.AREAS:
        if area.get("dept"):
            continue
        # A subject spread over departments gets a page of its own, orders, rules and bills included when their title names it.
        about = lambda row: focus.topic_of(area, row)  # noqa: E731
        found, sent = split([shown(r, area) for r in rows["reports"] if about(r)])

        def across(row: dict) -> dict:
            first = next((d for d in row["depts"] if d["role"] == "directed"), row["depts"][0])
            return {**mine(row, first["dept"]), "role": "", "others": [d["dept"] for d in row["depts"]]}

        orders = [dict(across(r), rules=len(rules_by_order.get(r["eo_number"], []))) for r in rows["directives"] if r["depts"] and about(r)]
        laws = [across(r) for r in rows["legislation"] if r["depts"] and about(r)]
        area_rules = [with_ko(r) for r in rows["rules"] if about(r)]
        counts = {"reports": len(found), "congress": len(sent), "directives": len(orders), "rules": len(area_rules), "legislation": len(laws)}
        areas[area["id"]] = area_index(area, found, sent, counts)
        dump(OUT / f"{area['id']}_v1.json", {
            "schema_version": "us-executive-dept-v1", "generated_at": now, "id": area["id"], "kind": "focus", "name_ko": area["name_ko"],
            "name_en": area["name_en"], "counts": counts, "topics": areas[area["id"]]["topics"], "sources": areas[area["id"]]["sources"],
            "reports": found, "congress": sent, "directives": orders[:LIMITS["directives"]], "rules": area_rules[:LIMITS["rules"]],
            "legislation": laws[:LIMITS["legislation"]]})

    index = []
    for dept in text.DEPARTMENTS:
        area = next((a for a in focus.AREAS if a.get("dept") == dept["id"]), None)
        key = dept["id"]
        named = [r for r in rows["directives"] if any(d["dept"] == key for d in r["depts"])]
        # Ceremonial proclamations name offices in passing.
        named = [r for r in named if r["kind"] != "proclamation" or any(d["dept"] == key and d["role"] == "directed" for d in r["depts"])]
        bills = [r for r in rows["legislation"] if any(d["dept"] == key for d in r["depts"])]
        dept_rules = [with_ko(r) for r in rows["rules"] if key in r["depts"]]
        dept_reports, sent = split([shown(r, area) for r in rows["reports"] if r["dept"] == key])
        orders = [dict(mine(r, key), rules=len(rules_by_order.get(r["eo_number"], []))) for r in named]
        laws = [mine(r, key) for r in bills]
        counts = {"reports": len(dept_reports), "congress": len(sent), "directives": len(orders),
                  "directed": sum(r["role"] == "directed" for r in orders), "rules": len(dept_rules),
                  "order_rules": sum(bool(r["orders"]) for r in dept_rules), "legislation": len(laws),
                  "laws": sum(r["stage"] == "enacted" for r in laws)}
        if area:
            areas[area["id"]] = area_index(area, dept_reports, sent, counts)
        dept_rules.sort(key=lambda r: (bool(r["orders"]), r["published"]), reverse=True)
        dump(OUT / f"{key}_v1.json", {
            "schema_version": "us-executive-dept-v1", "generated_at": now, "id": key, "name_ko": dept["name_ko"],
            "name_en": dept["name_en"], "counts": counts, "reports": dept_reports, "congress": sent, "directives": orders[:LIMITS["directives"]],
            "rules": dept_rules[:LIMITS["rules"]], "legislation": laws[:LIMITS["legislation"]],
            "budget": budget.for_department(dept, budgets) if budgets else None,
            **({"topics": areas[area["id"]]["topics"], "sources": areas[area["id"]]["sources"]} if area else {}),
        })
        index.append({"id": key, "kind": dept["kind"], "name_ko": dept["name_ko"], "name_en": dept["name_en"],
                      "agency_ids": [f"fr-{slug}" for slug in dept["fr_slugs"]], "counts": counts,
                      "latest_report": dept_reports[0]["date"] if dept_reports else None})

    def brief(row: dict, kind: str, when: str, **extra) -> dict:
        found = ko.get(row["id"], {})
        return {"id": row["id"], "kind": kind, "title": row["title"], "title_ko": found.get("title"), "date": when, "url": row["url"],
                "depts": [{"dept": d["dept"], "role": d["role"]} for d in row["depts"]], "money": bool(row.get("budget")), **extra}

    decisions = [brief(r, r["kind"], r["signed"], eo_number=r["eo_number"], rules=len(rules_by_order.get(r["eo_number"], [])))
                 for r in rows["directives"] if r["depts"] and r["kind"] not in ("proclamation", "notice")][:60]
    laws = [brief(r, r["stage"], r["date"], law=r["law"]) for r in rows["legislation"] if r["stage"] in ("enacted", "presented_to_president", "passed_both_chambers")][:60]
    latest, sent = ([with_ko({k: r[k] for k in ("id", "dept", "title", "url", "date", "type", "series", "flagship", "publisher", "origin")}) for r in part][:60]
                    for part in split([r for r in rows["reports"] if r["date"]]))
    result = {"schema_version": "us-executive-v1", "generated_at": now, "since": SINCE, "congress": CONGRESS,
              "report_types": text.TYPE_LABELS, "stages": {k: v[1] for k, v in legislation.STAGES.items()},
              "focus": [{**areas[a["id"]], "sources": {"total": len(areas[a["id"]]["sources"]), "failed": sum(not s["ok"] for s in areas[a["id"]]["sources"])}}
                        for a in focus.AREAS], "departments": index, "decisions": decisions, "laws": laws, "latest_reports": latest, "latest_congress": sent, "status": status}
    dump(OUT / "index_v1.json", result)
    dump(OUT / "orders_v1.json", {"schema_version": "us-executive-orders-v1", "generated_at": now, "orders": {
        str(r["eo_number"]): {"depts": r["depts"], "budget": r["budget"], "notes": r["notes"], "title_ko": (ko.get(r["id"]) or {}).get("title"),
                              "rules": [{k: x[k] for k in ("id", "kind", "title", "published", "url", "depts")}
                                        for x in rules_by_order.get(r["eo_number"], [])[:30]]}
        for r in rows["directives"] if r["eo_number"]}})
    return result


def inspect(state: dict) -> None:
    for s in state["reports"].get("status", []):
        print(f"SRC {s['id']:16} n={s['count']:4} {s['error'] or ''}")
    for dept in text.DEPARTMENTS:
        rows = [r for r in state["reports"].get("rows", []) if r["dept"] == dept["id"]]
        print(f"\n== {dept['id']} reports={len(rows)} abstract={sum(bool(r['abstract']) for r in rows)} "
              f"dated={sum(bool(r['date']) for r in rows)} {dict(Counter(r['source_id'] for r in rows))}")
        seen: Counter = Counter()
        for r in rows:
            seen[r["source_id"]] += 1
            if seen[r["source_id"]] <= 5:
                print(f"  [{r['source_id']}|{r['type']}|{r['series'] or '-'}] {r['date']} {r['title'][:90]} <{r['url'][-70:]}> "
                      f"{r['abstract_source']}: {(r['abstract'] or r.get('fetch_error') or '')[:150]}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", choices=ENGINES, action="append")
    parser.add_argument("--publish-only", action="store_true")
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args()
    faulthandler.dump_traceback_later(1200, exit=True)  # a hang names itself in the log
    now = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    state = {name: load(STATE / f"{name}.json", {}) for name in ENGINES}
    failed = 0

    def step(name: str) -> bool:
        started = time.monotonic()
        try:
            result = run_engine(name, state)
            old = len(state[name].get("rows", []))
            if len(result["rows"]) < old * 0.5:
                raise RuntimeError(f"{old}건에서 {len(result['rows'])}건으로 줄어 반영하지 않음")
            state[name] = {**result, "collected_at": now}
            dump(STATE / f"{name}.json", state[name])
            print(f"{name}: {len(result['rows'])} rows in {time.monotonic() - started:.0f}s",
                  {k: v for k, v in result.items() if k not in ("rows", "status")}, flush=True)
            return True
        except Exception as exc:  # noqa: BLE001 -- keep the last good result, say so on the page
            state[name]["error"] = f"{type(exc).__name__}: {str(exc)[:200]}"
            print(f"::warning::us_executive {name}: {state[name]['error']}", flush=True)
            return False

    wanted = () if args.publish_only else (args.only or ENGINES)
    with ThreadPoolExecutor(3) as pool:  # different hosts, so they can overlap
        failed += [*pool.map(step, [n for n in wanted if n != "rules"])].count(False)
    if "rules" in wanted:  # needs the order numbers directives just listed
        failed += not step("rules")
    started = time.monotonic()
    ko = load(STATE / "ko.json", {}) if args.publish_only else translate(state)
    print(f"translate took {time.monotonic() - started:.0f}s", flush=True)
    status = {name: {"collected_at": state[name].get("collected_at"), "error": state[name].get("error")} for name in ENGINES}
    status["sources"] = [s for s in state["reports"].get("status", []) if not s["ok"]]
    index = publish(state, ko, status, now)
    for d in index["departments"]:
        print(f"{d['id']:16} {d['counts']}")
    if args.inspect:
        inspect(state)
    return 1 if wanted and failed == len(wanted) else 0


if __name__ == "__main__":
    raise SystemExit(main())
