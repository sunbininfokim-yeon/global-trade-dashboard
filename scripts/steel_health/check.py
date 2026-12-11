#!/usr/bin/env python3
"""Per-source health of the steel desk collectors, and an alert when one goes quiet.

Every collector in .github/workflows/steel_data.yml runs with
continue-on-error, so one broken source never blocks the others -- which also
means a source can stop silently (KTC changing its menu, CISA its endpoint).
This step records, per source, the last run that actually produced data, and
says which ones have gone longer than STALE_DAYS without one.

    python3 scripts/steel_health/check.py --outcomes remedies=success,output=failure,cn=success,ktc=success

Writes New for anti/public/data/steel_health_v1.json and, with --issue-file,
the Markdown body for the alert issue when anything is stale (the workflow
opens/updates/closes the issue with gh).
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, Optional

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "New for anti" / "public" / "data"
OUT = DATA / "steel_health_v1.json"
STALE_DAYS = 14

SOURCES = {
    "us_fr": "미국 상무부 AD/CVD 공고 (Federal Register)",
    "eu_tron": "EU 무역방어 조사 (TRON)",
    "kr_ktc": "한국 무역위원회 (브라우저 수집)",
    "worldsteel": "세계철강협회 월간 조강 생산",
    "cisa": "중국강철공업협회 가격지수·조강",
    "jisf": "일본철강연맹 월간 생산",
    "aco_brasil": "브라질 Aço Brasil 월간 통계",
    "worldstainless": "세계스테인리스협회 분기 생산",
}


def _load(path: Path) -> Optional[Dict]:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def judge(outcomes: Dict[str, str], measures: Optional[Dict], output: Optional[Dict], cn: Optional[Dict],
          assoc: Optional[Dict] = None, stainless: Optional[Dict] = None) -> Dict[str, Optional[str]]:
    """source -> None when this run produced data for it, else the reason."""
    out: Dict[str, Optional[str]] = {}
    rem_ok = outcomes.get("remedies") == "success" and measures is not None
    out["us_fr"] = None if rem_ok and (measures.get("notice_count") or 0) > 0 else f"remedies step {outcomes.get('remedies')}"
    eu = (measures or {}).get("eu_source") or {}
    out["eu_tron"] = None if rem_ok and not eu.get("error") else (eu.get("error") or f"remedies step {outcomes.get('remedies')}")
    kr = (measures or {}).get("kr_source") or {}
    if outcomes.get("ktc") != "success":
        out["kr_ktc"] = f"ktc step {outcomes.get('ktc')}"
    elif kr.get("carried_over"):
        out["kr_ktc"] = "no rows read; previous snapshot kept"
    else:
        out["kr_ktc"] = None if rem_ok else f"remedies step {outcomes.get('remedies')}"
    out["worldsteel"] = None if outcomes.get("output") == "success" and output and not output.get("errors") \
        else ((output or {}).get("errors") and str(output["errors"][0])[:160]) or f"output step {outcomes.get('output')}"
    out["cisa"] = None if outcomes.get("cn") == "success" and cn and not cn.get("errors") \
        else ((cn or {}).get("errors") and str(cn["errors"][0])[:160]) or f"cn step {outcomes.get('cn')}"
    errs = {e.get("source"): e.get("error") for e in (assoc or {}).get("errors") or []}
    for sid in ("jisf", "aco_brasil"):
        if outcomes.get("assoc") not in ("success", "failure"):
            out[sid] = f"assoc step {outcomes.get('assoc')}"
        else:
            out[sid] = errs.get(sid) if sid in errs else (None if assoc else "assoc file missing")
    out["worldstainless"] = None if outcomes.get("stainless") == "success" and stainless and not stainless.get("errors") \
        else ((stainless or {}).get("errors") and str(stainless["errors"][0].get("error"))[:160]) \
        or f"stainless step {outcomes.get('stainless')}"
    return out


def update(previous: Optional[Dict], failures: Dict[str, Optional[str]], now: datetime) -> Dict:
    prev = (previous or {}).get("sources") or {}
    sources = {}
    for sid, label in SOURCES.items():
        p = prev.get(sid) or {}
        ok = failures.get(sid) is None
        last = now.isoformat(timespec="seconds") if ok else p.get("last_success")
        age = None if not last else (now - datetime.fromisoformat(last)).days
        sources[sid] = {"label": label, "last_attempt": now.isoformat(timespec="seconds"), "last_success": last,
                        "last_error": None if ok else failures.get(sid),
                        "stale": last is None or age > STALE_DAYS}
    return {"schema_version": 1, "generated_at": now.isoformat(timespec="seconds"), "stale_after_days": STALE_DAYS,
            "sources": sources, "stale": [k for k, v in sources.items() if v["stale"]]}


def issue_body(doc: Dict) -> str:
    rows = "\n".join(f"| {v['label']} | {(v['last_success'] or '없음')[:10]} | {v['last_error'] or ''} |"
                     for v in doc["sources"].values() if v["stale"])
    return (f"철강 데스크 수집기 중 {doc['stale_after_days']}일 넘게 새 데이터를 못 받은 소스가 있습니다.\n\n"
            "| 소스 | 마지막 성공 | 이번 실행 오류 |\n|---|---|---|\n" + rows +
            "\n\n화면은 마지막 성공 데이터를 계속 보여 줍니다. 수집기: `.github/workflows/steel_data.yml` · "
            "사이트 구조 확인: `tools/ops/feed_probe.py` (render / render_js / post).\n\n"
            "_이 이슈는 Steel desk data 워크플로가 자동으로 열고, 모든 소스가 회복되면 닫습니다._")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--outcomes", default="")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--issue-file")
    a = ap.parse_args()
    outcomes = dict(kv.split("=", 1) for kv in a.outcomes.split(",") if "=" in kv)
    failures = judge(outcomes, _load(DATA / "steel_trade_measures_v1.json"), _load(DATA / "steel_output_v1.json"),
                     _load(DATA / "steel_cn_v1.json"), _load(DATA / "steel_assoc_v1.json"),
                     _load(DATA / "steel_stainless_v1.json"))
    doc = update(_load(Path(a.out)), failures, datetime.now(timezone.utc))
    Path(a.out).write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n")
    for sid, v in doc["sources"].items():
        print(f"{sid:<11} last_success={v['last_success']} stale={v['stale']} error={v['last_error']}")
    if a.issue_file:
        Path(a.issue_file).write_text(issue_body(doc) if doc["stale"] else "")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
