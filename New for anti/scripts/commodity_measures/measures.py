#!/usr/bin/env python3
"""Government measures per commodity: validate, find candidates, build.

  measures.py validate                 check every catalogue file
  measures.py candidates thermal_coal  list collected headlines worth a human look
  measures.py build --out DIR          write only reviewed measures

A headline that matches a pattern is a candidate, never an event. A person reads
the source and adds the event to the catalogue.
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CATALOGUE = HERE / "catalogue"
REPORTS = HERE.parents[1] / "public" / "data" / "commodity_reports_v1.json"
SCHEMA = "commodity_measures_v1"

KINDS = {"government_measure", "supply_factor"}
EFFECTS = {"increase", "decrease", "mixed", "unclear"}
EFFECT_BASES = {"document", "editorial"}
STATUSES = {"in_force", "suspended", "ended", "needs_review"}
ACTIONS = {"issued", "amended", "suspended", "ended"}
EVENT_BASES = {"official", "reported"}
FIELDS = {"id", "iso3", "commodities", "kind", "name_ko", "name_local", "issuer", "legal_basis", "summary_ko",
          "supply_effect", "effect_basis", "status", "last_verified", "events", "sources", "match"}

# Export bans, quotas, duties and clearance belong to the export controls monitor.
EXPORT_RULE = re.compile(
    r"export (?:ban|curb|quota|dut|tax|levy|fee|rule|control|restriction|licen)|rules? for .{0,40}exports?\b"
    r"|(?:ban|curb|vet|fee|levy|dut(?:y|ies)|tax)\w*\b.{0,50}\bexports?\b"
    r"|(?:larangan|pembatasan|kuota|pengaturan|kebijakan|izin|fee|bea)\b.{0,40}\bekspor|bea keluar|dilarang ekspor"
    r"|出口(?:禁令|管制|配额|关税)", re.I)


def is_date(value):
    try:
        return isinstance(value, str) and dt.date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def is_url(value):
    return isinstance(value, str) and re.match(r"https?://[^\s/]+", value) is not None


def check(doc, commodity):
    """Return a list of problems; empty means valid."""
    errors, seen = [], set()
    if doc.get("schema_version") != SCHEMA:
        errors.append(f"schema_version must be {SCHEMA}")
    if doc.get("commodity") != commodity:
        errors.append(f"commodity must be {commodity}")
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
        if not re.fullmatch(r"[A-Z]{3}", m["iso3"] or ""):
            bad("iso3 must be three capitals")
        if commodity not in m["commodities"]:
            bad(f"commodities must include {commodity}")
        for key, allowed in (("kind", KINDS), ("supply_effect", EFFECTS), ("effect_basis", EFFECT_BASES), ("status", STATUSES)):
            if m[key] not in allowed:
                bad(f"{key} {m[key]!r} not allowed")
        for key in ("name_ko", "name_local", "summary_ko"):
            if not m[key]:
                bad(f"{key} is empty")
        for pattern in m["match"]:
            try:
                re.compile(pattern)
            except re.error as exc:
                bad(f"bad pattern {pattern!r}: {exc}")
        for event in m["events"]:
            if not is_date(event.get("date")):
                bad("event date must be YYYY-MM-DD")
            if event.get("action") not in ACTIONS:
                bad(f"event action {event.get('action')!r} not allowed")
            if event.get("basis") not in EVENT_BASES:
                bad(f"event basis {event.get('basis')!r} not allowed")
            if not is_url(event.get("url")):
                bad("event has no url")
            if not event.get("issuer") or not event.get("title_original"):
                bad("event needs issuer and title_original")
        for source in m["sources"]:
            if not is_url(source.get("url")) or not source.get("label"):
                bad("source needs label and url")
            if source.get("basis") not in EVENT_BASES:
                bad(f"source basis {source.get('basis')!r} not allowed")
        if m["status"] != "needs_review":
            # Press reports are auxiliary: they may accompany an official text, not replace it.
            if not any(s.get("basis") == "official" for s in m["sources"]):
                bad("a reviewed measure needs an official source")
            if not is_date(m["last_verified"]):
                bad("a reviewed measure needs last_verified")
            if m["kind"] == "government_measure" and not m["issuer"]:
                bad("a reviewed government measure needs an issuer")
    return errors


def candidates(doc, reports):
    """Match collected headlines to measures. Titles only: summaries match too loosely."""
    board = set(reports.get("boards", {}).get("export_controls", []))
    rows = []
    for item in reports.get("items", []):
        if doc["commodity"] not in item.get("commodities", []):
            continue
        title = item["title"]["original"]
        hits = [m["id"] for m in doc["measures"]
                if m["iso3"] in item.get("countries", []) and any(re.search(p, title, re.I) for p in m["match"])]
        to_monitor = item["id"] in board or bool(EXPORT_RULE.search(title))
        if not hits and not to_monitor:
            continue
        rows.append({"date": (item.get("published_at") or "")[:10], "countries": item.get("countries", []),
                     "source_id": item["source_id"], "title": title, "url": item["url"], "measures": hits,
                     "route": "export_controls" if to_monitor else "measure"})
    return sorted(rows, key=lambda r: r["date"], reverse=True)


def public(doc):
    """Drop unreviewed measures and the internal match patterns."""
    kept = [{k: v for k, v in m.items() if k != "match"} for m in doc["measures"] if m["status"] != "needs_review"]
    for m in kept:
        m["events"] = sorted(m["events"], key=lambda e: e["date"], reverse=True)
    return {"schema_version": SCHEMA, "commodity": doc["commodity"], "measures": kept}


def load(commodity):
    return json.loads((CATALOGUE / f"{commodity}.json").read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("validate")
    find = sub.add_parser("candidates")
    find.add_argument("commodity")
    find.add_argument("--reports", type=Path, default=REPORTS)
    make = sub.add_parser("build")
    make.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    if args.command == "candidates":
        reports = json.loads(args.reports.read_text(encoding="utf-8"))
        print(json.dumps(candidates(load(args.commodity), reports), ensure_ascii=False, indent=1))
        return 0

    names = sorted(p.stem for p in CATALOGUE.glob("*.json"))
    problems = [f"{name}: {e}" for name in names for e in check(load(name), name)]
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    if args.command == "build":
        args.out.mkdir(parents=True, exist_ok=True)
        for name in names:
            text = json.dumps(public(load(name)), ensure_ascii=False, indent=1)
            (args.out / f"{name}.json").write_text(text + "\n", encoding="utf-8")
    print(f"ok: {', '.join(names)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
