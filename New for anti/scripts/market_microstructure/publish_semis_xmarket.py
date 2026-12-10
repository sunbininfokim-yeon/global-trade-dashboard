#!/usr/bin/env python3
"""Daily publisher for the two cross-market semiconductor engines.

  --engine to_kr  us_semis_to_kr.py       07:30 KST, before the KRX open:
                  삼성전자 / SK하이닉스 / 코스피 open & close direction, open gap
  --engine to_us  asia_semis_to_us_memory  18:00 KST, after the Asian closes and
                  before the NYSE open: 마이크론 / 샌디스크 open & close, open gap

Each run issues the day's forecast inside its window (the first issue of a
date stands), settles earlier issues against the actual open and close, and
refreshes the walk-forward validation. Models are refitted on every earlier
row each day; inputs are re-selected per target (research, not frozen).

Public file: public/data/<engine>_v1.json (no per-target input choices).
Internal file: scripts/market_microstructure/models/research/<engine>_selection.json
(which inputs each target chose; scripts/ is not deployed).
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

import asia_semis_to_us_memory as to_us
import us_semis_to_kr as to_kr

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / "../../public/data"
PRIVATE = ROOT / "models/research"
CONF = {
    "to_kr": {"mod": to_kr, "schema": "us-semis-to-kr-v1", "file": "us_semis_to_kr_v1.json"},
    "to_us": {"mod": to_us, "schema": "asia-semis-to-us-memory-v1", "file": "asia_semis_to_us_memory_v1.json"},
}
NOTES = {
    "to_kr": ["미국 장 마감 뒤, 한국 개장 전(07:30 KST)에 그날 삼성전자·SK하이닉스·코스피의 시가·종가 방향과 예상 시가 등락률을 냅니다.",
              "종목마다 반영하는 미국 주식이 달라, 그날 예측에는 종목·시가/종가마다 순차 검증 성적이 가장 좋은 모델(고정 묶음 또는 종목별 자동 선택)을 씁니다."],
    "to_us": ["한국·대만·일본·홍콩 장이 모두 끝난 뒤, 미국 개장 전(18:00 KST)에 그날 밤 마이크론·샌디스크의 시가·종가 방향과 예상 시가 등락률을 냅니다.",
              "아시아 종목은 각자 지수(코스피·가권·닛케이) 대비 움직임으로 읽어, 시장 전체 움직임은 지수로 한 번만 반영합니다.",
              "그날 예측에는 종목·시가/종가마다 순차 검증 성적이 가장 좋은 모델을 씁니다.",
              "샌디스크는 2025-02 상장, 키오시아는 2024-12 상장이라 검증 기간이 짧습니다."],
}
COMMON = ["가격만 쓰는 연구 모델이고 매일 그 이전 자료 전부로 다시 학습합니다(동결 모델 아님). 매매 신호가 아닙니다.",
          "순차 검증은 분기마다 그 이전 자료로만 학습한 모델이 그 분기를 맞힌 결과입니다. 「종목별 자동 선택」도 매 분기 그 이전 자료로만 입력을 골라 같은 방식으로 채점했습니다. Brier는 낮을수록 좋습니다."]


def _window(engine: str, mod, now: pd.Timestamp, today: pd.Timestamp):
    """The target date if `now` is inside the issue window, else None."""
    if engine == "to_kr":
        kr, kr_s, ny = mod.calendars(today - pd.Timedelta(days=15), today + pd.Timedelta(days=10))
        if today not in kr_s:
            return None
        last_us = ny.sessions[ny.sessions < today][-1]
        return today if ny.session_close(last_us) <= now < kr.session_open(today) else None
    cals, ny = mod.calendars(today - pd.Timedelta(days=15), today + pd.Timedelta(days=10))
    if today not in ny.sessions:
        return None
    closes = [cal.session_close(today) for cal, s in cals.values() if today in s]
    return today if closes and max(closes) <= now < ny.session_open(today) else None


def _target_cal(engine: str, mod, day: pd.Timestamp):
    if engine == "to_kr":
        kr, kr_s, _ = mod.calendars(day - pd.Timedelta(days=5), day + pd.Timedelta(days=5))
        return kr, kr_s
    _, ny = mod.calendars(day - pd.Timedelta(days=5), day + pd.Timedelta(days=5))
    return ny, ny.sessions


def score(rows, targets):
    out = {}
    for k in targets:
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


def run(engine: str, directory: Path, now: pd.Timestamp, prev: dict | None, prev_private: dict | None,
        with_validation: bool = True) -> tuple[dict, dict]:
    c = CONF[engine]
    mod = c["mod"]
    today = now.tz_convert("Asia/Seoul").tz_localize(None).normalize()
    pan = mod.panel(directory, today)
    hist = prev if prev and prev.get("schema_version") == c["schema"] else {}
    private = prev_private or {}
    rows = {r["date"]: r for r in hist.get("rows", [])}

    validation = hist.get("validation")
    if with_validation or not validation:
        validation, picks = {}, {}
        for k in mod.TARGETS:
            v, internal = (mod.validate(pan[k]) if engine == "to_kr" else mod.validate(pan[k], k))
            validation[k], picks[k] = v, internal
        private["validation_picks"] = picks

    day = _window(engine, mod, now, today)
    key = str(day.date()) if day is not None else None
    # The first issue of each target stands; a later run in the window only fills
    # targets the earlier one could not forecast (missing input that morning).
    have = (rows.get(key) or {}).get("p") or {} if key else {}
    if key and any(k not in have for k in mod.TARGETS):
        p, chosen = dict(have), {}
        for k in mod.TARGETS:
            if k in have:
                continue
            f, ch = (mod.forecast(pan[k], day, validation.get(k)) if engine == "to_kr"
                     else mod.forecast(pan[k], k, day, validation.get(k)))
            if f:
                p[k], chosen[k] = f, ch
        if chosen:
            prev = rows.get(key) or {}
            rows[key] = {"date": key, "kind": "live",
                         "as_of": prev.get("as_of") or now.isoformat(timespec="minutes"), "p": p}
            if prev.get("as_of"):
                rows[key]["filled_at"] = now.isoformat(timespec="minutes")
            private.setdefault("issued", {}).setdefault(key, {}).update(chosen)

    for d, r in rows.items():
        t = pd.Timestamp(d)
        cal, sessions = _target_cal(engine, mod, t)
        if r.get("actual") or t not in sessions or now < cal.session_close(t):
            continue
        a = {}
        for k in mod.TARGETS:
            f = pan[k]
            if t in f.index and pd.notna(f.at[t, "gap"]) and pd.notna(f.at[t, "close_ret"]):
                a[k] = {"open_pct": round(float(np.expm1(f.at[t, "gap"])) * 100, 3),
                        "close_pct": round(float(np.expm1(f.at[t, "close_ret"])) * 100, 3)}
        if a:
            r["actual"] = a

    ordered = [rows[k] for k in sorted(rows)]
    public = {
        "schema_version": c["schema"], "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "names_ko": mod.NAMES, "groups_ko": mod.GROUPS_KO, "rows": ordered,
        "forward_score": score(ordered, mod.TARGETS), "validation": validation,
        "notes_ko": NOTES[engine] + COMMON,
    }
    private["schema_version"] = c["schema"] + "-selection"
    private["generated_at"] = public["generated_at"]
    return public, private


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--engine", choices=list(CONF), required=True)
    ap.add_argument("--prices", type=Path)
    ap.add_argument("--now")
    ap.add_argument("--public-dir", type=Path, default=PUBLIC)
    ap.add_argument("--private-dir", type=Path, default=PRIVATE)
    ap.add_argument("--no-validation", action="store_true")
    args = ap.parse_args()
    c = CONF[args.engine]
    pub_path = args.public_dir / c["file"]
    priv_path = args.private_dir / c["file"].replace("_v1.json", "_selection.json")
    now = pd.Timestamp(args.now) if args.now else pd.Timestamp.now(tz="UTC")
    prev = json.loads(pub_path.read_text()) if pub_path.exists() else None
    prev_private = json.loads(priv_path.read_text()) if priv_path.exists() else None
    with TemporaryDirectory() as tmp:
        d = args.prices or Path(tmp)
        if not args.prices:
            c["mod"].fetch(d)
        public, private = run(args.engine, d, now, prev, prev_private, not args.no_validation)
    pub_path.parent.mkdir(parents=True, exist_ok=True)
    pub_path.write_text(json.dumps(public, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    priv_path.parent.mkdir(parents=True, exist_ok=True)
    priv_path.write_text(json.dumps(private, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"rows": public["rows"][-1:], "validation": public["validation"],
                      "picks": private.get("validation_picks")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
