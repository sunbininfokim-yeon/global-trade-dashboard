#!/usr/bin/env python3
"""Outlook figures read by hand (Antigravity) -> public/data/commodity_outlooks_v1.json.

Some publishers offer no file a script can read or refuse automated clients. For those, a
person's Antigravity session reads the report and leaves one packet per issue in
docs/literature/commodity_outlooks/packets/; the format is in the README beside it. Packets
never change the page directly: this checks them (on the pull request) and lays them over the
kept figures (in the 4-hourly refresh). Standard library only.

    python3 apply_packets.py --todo     # reports whose next issue is due, with the kept figures
    python3 apply_packets.py --check    # validate every packet, change nothing
    python3 apply_packets.py            # validate and apply; an invalid packet is skipped, exit 1
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "New for anti" / "public" / "data" / "commodity_outlooks_v1.json"
PACKETS = ROOT / "docs" / "literature" / "commodity_outlooks" / "packets"
AUTOMATIC = {"eia-steo", "usda-wasde", "wb-cmo"}
# Balances and changes swing around zero; a percentage says nothing about them.
SWINGS = re.compile(r"과부족|증감")


def day(text) -> date | None:
    try:
        return date.fromisoformat(text)
    except (TypeError, ValueError):
        return None


def issued(text) -> date | None:
    """A publication date; the first of the month where the publisher names only a month (2026-11)."""
    return day(f"{text}-01" if re.fullmatch(r"\d{4}-\d{2}", str(text)) else text)


def site(url: str) -> str:
    """publications.opec.org and www.opec.org are one publisher; two .gov.au departments are not."""
    parts = (urlparse(url).hostname or "").split(".")
    return ".".join(parts[-3:] if len(parts) > 2 and len(parts[-1]) == 2 and parts[-2] in ("gov", "org", "com", "co", "gob", "go", "or") else parts[-2:])


def number(text: str) -> float | None:
    try:
        return float(text.replace(",", "").replace("−", "-").replace("+", "").strip())
    except ValueError:
        return None


def problems(packet: dict, doc: dict, today: date) -> list[str]:
    """Everything wrong with a packet, in words its author can act on."""
    report = next((r for r in doc["reports"] if r["id"] == packet.get("report")), None)
    if report is None:
        return [f"report {packet.get('report')!r}: 목록에 없는 보고서"]
    if report["id"] in AUTOMATIC:
        return [f"{report['id']}: 자동 수집 보고서라 쪽지를 받지 않음"]
    out = []
    published, read_on = issued(packet.get("published")), day(packet.get("read_on"))
    if not published or published > today:
        out.append("published: 발행일(YYYY-MM-DD, 일이 안 적혀 있으면 YYYY-MM)이 없거나 미래")
    if not read_on or read_on > today or (published and read_on < published):
        out.append("read_on: 읽은 날(YYYY-MM-DD)이 없거나 발행일보다 앞섬")
    if not str(packet.get("edition") or "").strip():
        out.append("edition: 호 이름이 없음")
    if packet.get("next_release") and not day(packet["next_release"]):
        out.append("next_release: YYYY-MM-DD 형식이 아님")
    if not re.match(r"https://", str(packet.get("source_url"))):
        out.append("source_url: https 주소가 아님")
    figures = packet.get("figures") or []
    if not figures:
        out.append("figures: 수치가 없음")
    commodities = {c for s in doc["sectors"] for c in s["commodities"]}
    kept = {(f["commodity"], f["metric_ko"]): f for f in doc["forecasts"] if f["report"] == report["id"]}
    seen = set()
    for f in figures:
        key = (f.get("commodity"), f.get("metric_ko"))
        name = f"{key[0]} {key[1]}"
        if key in seen:
            out.append(f"{name}: 같은 지표가 두 번")
        seen.add(key)
        old = kept.get(key)
        # A packet from before the kept issue is an archive: it is not applied, so not compared either.
        current = old if old and (old["published"] or "") <= str(packet.get("published")) else None
        if key[0] not in commodities or not key[1] or not f.get("unit"):
            out.append(f"{name}: 품목 코드, 지표 이름, 단위 중 하나가 잘못됨")
            continue
        if old is None and f.get("new") is not True:
            out.append(f"{name}: 지금 없는 지표. 새로 넣는 것이면 \"new\": true")
        if current and current["unit"] != f["unit"]:
            out.append(f"{name}: 단위가 다름 (기존 {current['unit']}, 쪽지 {f['unit']})")
        quote = str(f.get("quote") or "")
        if not quote or not f.get("page"):
            out.append(f"{name}: 원문 문장(quote)이나 쪽수(page)가 없음")
        values = f.get("values") or []
        if len(values) not in (1, 2):
            out.append(f"{name}: 기간은 1개 또는 2개")
        for v in values:
            value, printed = v.get("value"), str(v.get("printed") or "")
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not v.get("period"):
                out.append(f"{name}: 기간이나 숫자가 잘못됨")
                continue
            if not printed or not re.search(rf"(?<![\d.,]){re.escape(printed)}(?![\d]|[.,]\d)", quote):
                out.append(f"{name} {v['period']}: 원문 문장에 {printed!r}이 없음")
            if number(printed) != value and not f.get("convert_ko"):
                out.append(f"{name} {v['period']}: 원문 {printed!r}과 값 {value}이 다름. 환산했으면 convert_ko에 계산법")
            before = next((o["value"] for o in (current or {}).get("values", []) if o["period"] == v["period"]), None)
            if before and not SWINGS.search(key[1]) and abs(value / before - 1) > 0.3 and not f.get("check_ko"):
                out.append(f"{name} {v['period']}: 이전 {before}에서 30% 넘게 바뀜. 맞으면 check_ko에 이유")
    return out


def lay_over(packet: dict, doc: dict) -> dict:
    """The document with one valid packet applied. Older than what is kept: unchanged."""
    report = next(r for r in doc["reports"] if r["id"] == packet["report"])
    fresh = {(f["commodity"], f["metric_ko"]): f for f in packet["figures"]}
    # A secondary source stays marked as one.
    basis = "official" if site(packet["source_url"]) == site(report["url"]) else "reported"
    # Circulars under one name, each on its own calendar (USDA FAS): the dates stay with the figures.
    separate = any("next_release" in f for f in doc["forecasts"] if f["report"] == report["id"])
    rows, used = [], set()

    def row(f: dict) -> dict:
        return {"commodity": f["commodity"], "metric_ko": f["metric_ko"], "unit": f["unit"], "report": report["id"], "edition": packet["edition"],
                "published": packet["published"], "values": [{"period": v["period"], "value": v["value"]} for v in f["values"]],
                "basis": basis, "source_url": packet["source_url"], "note_ko": f.get("note_ko"),
                **({"next_release": packet.get("next_release")} if separate else {})}
    for old in doc["forecasts"]:
        key = (old["commodity"], old["metric_ko"])
        if old["report"] != report["id"] or key not in fresh:
            rows.append(old)
            continue
        used.add(key)
        rows.append(old if (old["published"] or "") > packet["published"] else row(fresh[key]))
    rows += [row(f) for key, f in fresh.items() if key not in used]
    latest = report["latest"] or {}
    changes = {}
    if not separate and (latest.get("published") or "") <= packet["published"]:
        changes["latest"] = {"edition": packet["edition"], "published": packet["published"], "url": packet["source_url"]}
        if packet.get("next_release"):
            changes["next_release"] = packet["next_release"]
    changes["commodities"] = report["commodities"] + sorted({f["commodity"] for f in packet["figures"]} - set(report["commodities"]))
    return {**doc, "as_of": max(doc["as_of"], packet["read_on"]), "forecasts": rows,
            "reports": [{**r, **changes} if r is report else r for r in doc["reports"]]}


def interval(cadence: str) -> int:
    """Days between issues, from the report's cadence in words."""
    return next((days for word, days in (("격년", 730), ("매월", 31), ("10회", 36), ("분기", 91), ("반기", 182), ("연 2회", 182), ("매년", 365)) if word in cadence), 91)


def todo(doc: dict, today: date) -> list[tuple[str, dict, list[dict]]]:
    """(due date or '', report, kept figures) of every hand-read report that is due, the unknown ones first."""
    out = []
    for report in doc["reports"]:
        rows = [f for f in doc["forecasts"] if f["report"] == report["id"]]
        if not rows or report["id"] in AUTOMATIC:
            continue

        def due_on(f: dict) -> str:
            last = issued(f["published"])
            return f.get("next_release") or report.get("next_release") or ((last + timedelta(days=interval(report["cadence_ko"]))).isoformat() if last else "")
        due = min(due_on(f) for f in rows)
        if due <= today.isoformat() or any(f["basis"] != "official" for f in rows):
            out.append((due, report, rows))
    return sorted(out, key=lambda t: t[0])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--todo", action="store_true")
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--packets", type=Path, default=PACKETS)
    args = ap.parse_args()
    doc, today = json.loads(args.data.read_text(encoding="utf-8")), date.today()
    if args.todo:
        for due, report, rows in todo(doc, today):
            state = "새 호 확인" if due <= today.isoformat() else "원문 대조만"
            print(f"\n[{state}] {report['id']} · {report['name']} · {report['cadence_ko']} · 다음 {due or '모름'}\n  {report['url']}")
            for f in rows:
                print(f"  - {f['commodity']} | {f['metric_ko']} | {f['unit']} | {f['edition']} | "
                      + ", ".join(f"{v['period']}: {v['value']}" for v in f["values"]) + ("" if f["basis"] == "official" else " | 원문 대조 전"))
        return 0
    packets, bad = [], 0
    for path in sorted(args.packets.glob("*.json")):
        try:
            packet = json.loads(path.read_text(encoding="utf-8"))
            wrong = problems(packet, doc, today)
        except (ValueError, TypeError, AttributeError, KeyError) as error:
            wrong = [f"읽을 수 없음: {error}"]
        for line in wrong:
            print(f"::error::{path.name}: {line}")
        if wrong:
            bad += 1
        else:
            packets.append((packet["published"], path.name, packet))
    print(f"쪽지 {len(packets)}개 통과, {bad}개 불합격")
    if not args.check:
        new = doc
        for _, _, packet in sorted(packets, key=lambda p: p[:2]):
            new = lay_over(packet, new)
        if new != doc:
            args.data.write_text(json.dumps(new, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print("화면 자료에 반영함")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
