#!/usr/bin/env python3
"""Daily publisher for us_semis_to_kr.py -> public/data/us_semis_to_kr_v1.json.

Run after the US close and before the KRX open (07:30 KST): issues today's
삼성전자 / SK하이닉스 / 코스피 open and close direction and expected open gap,
settles earlier issues against the actual open and close, and refreshes the
walk-forward validation. The first issue of a date stands; nothing is
rewritten. The model is refitted on every earlier row each day (research
model, not frozen).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd

import us_semis_to_kr as e

OUT = Path(__file__).resolve().parent / "../../public/data/us_semis_to_kr_v1.json"
SCHEMA = "us-semis-to-kr-v1"


def score(rows: list[dict]) -> dict:
    out = {}
    for k in e.TARGETS:
        out[k] = {}
        for h, a_key in (("opening", "open_pct"), ("closing", "close_pct")):
            n = hit = 0
            for r in rows:
                p = ((r.get("p") or {}).get(k) or {}).get(f"{h}_up")
                a = ((r.get("actual") or {}).get(k) or {}).get(a_key)
                if p is None or a is None or a == 0 or round(p * 100) == 50:
                    continue
                n += 1
                hit += int((p > 0.5) == (a > 0))
            out[k][h] = {"n": n, "hit": hit}
    return out


def run(directory: Path, now: pd.Timestamp, prev: dict | None, with_validation: bool = True) -> dict:
    today = now.tz_convert("Asia/Seoul").tz_localize(None).normalize()
    pan = e.panel(directory, today)
    kr, kr_s, ny = e.calendars(today - pd.Timedelta(days=15), today + pd.Timedelta(days=10))
    hist = prev if prev and prev.get("schema_version") == SCHEMA else {}
    rows = {r["date"]: r for r in hist.get("rows", [])}

    validation = hist.get("validation")
    if with_validation or not validation:
        validation = {k: {"long": e.validate(pan[k], e.GROUPS["long"]),
                          "sndk": e.validate(pan[k], e.GROUPS["sndk"], start="2025")} for k in e.TARGETS}
    best = {k: e.best_group(validation[k]["long"]) for k in e.TARGETS}

    key = str(today.date())
    if today in kr_s and key not in rows:
        last_us = ny.sessions[ny.sessions < today][-1]
        if ny.session_close(last_us) <= now < kr.session_open(today):
            p = {k: f for k in e.TARGETS if (f := e.forecast(pan[k], today, best[k]))}
            if p:
                rows[key] = {"date": key, "kind": "live", "us_session": str(last_us.date()),
                             "as_of": now.isoformat(timespec="minutes"), "p": p}

    for d, r in rows.items():
        t = pd.Timestamp(d)
        if r.get("actual") or t not in kr_s or now < kr.session_close(t):
            continue
        a = {}
        for k in e.TARGETS:
            f = pan[k]
            if t in f.index and pd.notna(f.at[t, "gap"]) and pd.notna(f.at[t, "close_ret"]):
                a[k] = {"open_pct": round(float(np.expm1(f.at[t, "gap"])) * 100, 3),
                        "close_pct": round(float(np.expm1(f.at[t, "close_ret"])) * 100, 3)}
        if a:
            r["actual"] = a

    ordered = [rows[k] for k in sorted(rows)]
    return {
        "schema_version": SCHEMA,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "names_ko": e.NAMES, "groups_ko": e.GROUPS_KO,
        "rows": ordered, "forward_score": score(ordered), "validation": validation, "best_group": best,
        "notes_ko": [
            "미국 장 마감 뒤, 한국 개장 전(07:30 KST)에 그날 삼성전자·SK하이닉스·코스피의 시가·종가 방향과 예상 시가 등락률을 냅니다.",
            "가격만 쓰는 연구 모델이고 매일 그 이전 자료 전부로 다시 학습합니다(동결 모델 아님). 매매 신호가 아닙니다.",
            "순차 검증은 2016년부터 분기마다 그 이전 자료로만 학습한 모델이 그 분기를 맞힌 결과입니다. Brier는 낮을수록 좋습니다.",
            "샌디스크는 2025-02 상장이라 별도 비교(2025~)로만 씁니다.",
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prices", type=Path)
    ap.add_argument("--now")
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--no-validation", action="store_true")
    args = ap.parse_args()
    now = pd.Timestamp(args.now) if args.now else pd.Timestamp.now(tz="UTC")
    prev = json.loads(args.out.read_text()) if args.out.exists() else None
    with TemporaryDirectory() as tmp:
        d = args.prices or Path(tmp)
        if not args.prices:
            e.fetch(d)
        doc = run(d, now, prev, not args.no_validation)
    args.out.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps({"rows": doc["rows"][-2:], "validation": doc["validation"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
