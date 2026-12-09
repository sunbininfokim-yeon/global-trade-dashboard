#!/usr/bin/env python3
"""비상장 계열사 재무: 각 기업집단의 계열회사 목록 → 감사보고서 본문 재무제표.

Input: the `group.members` every listed snapshot (kfa_pecr/<corp>_v1.json)
carries from its 사업보고서 IX. 계열회사 상세표 -- name, 상장여부 and
법인등록번호 as the filer wrote them.

For each unlisted member with a 법인등록번호:
  1. candidates = OpenDART corpCode.xml entries whose normalised name equals
     the member's (㈜ / (주) / 주식회사 and spaces removed);
  2. a candidate is the member only if its company.json jurir_no equals the
     filed 법인등록번호 -- a same-named company is never taken on name alone
     (the 파리크라상 in corpCode since 2026-01 is a different 법인);
  3. its newest 감사보고서 (pblntf_ty F) → dart_kfa.audit_fs.statements.

Output: kfa_pecr/affiliates.json -- group -> members with status and figures.
Statuses: ok | no_corp_code (법인등록번호로 찾지 못함) | no_audit_report |
not_parsed | foreign_or_no_jurir. Members are re-read only when a newer
감사보고서 exists, so the daily run spends calls on new filings.

    DART_API_KEY=... python3 tools/ops/build_kfa_affiliates.py [--groups SPC그룹,LG] [--max-calls 3000]
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
import re
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_kfa_pecr_snapshots import ENGINE, NO_GROUP, OUT_DIR, BudgetExhausted, Dart, merge_groups  # noqa: E402

sys.path.insert(0, str(ENGINE))
from dart_kfa.audit_fs import statements  # noqa: E402
from dart_kfa.subsidiaries import _clean_name  # noqa: E402

AUDIT_NAME = re.compile(r"^(\[[^\]]*\]\s*)*(연결)?감사보고서\s*\((\d{4})\.(\d{2})\)")
KEEP = ("revenue", "op", "net_income", "assets", "liabilities", "equity", "cash", "borrowings", "cfo",
        "op_margin", "debt_to_equity", "gross_profit", "sga")


def compact(vals: dict) -> dict:
    return {k: (round(vals[k], 4) if abs(vals[k]) < 100 else round(vals[k])) for k in KEEP if vals.get(k) is not None}


def norm(name: str) -> str:
    return re.sub(r"[\s.,·()\-]", "", _clean_name(name or "")).lower()


# Korean registers a Latin acronym under its letter-by-letter Hangul reading
# (SPC GFS → 에스피씨지에프에스, 한일L&C → 한일엘앤씨). corpCode carries that
# registered name, the 계열회사 table often the Latin one. The 법인등록번호
# check below still decides; this only widens the candidate list.
LETTERS = dict(zip("abcdefghijklmnopqrstuvwxyz", "에이 비 씨 디 이 에프 지 에이치 아이 제이 케이 엘 엠 엔 오 피 큐 알 에스 티 유 브이 더블유 엑스 와이 제트".split()))


def spelled(key: str) -> str:
    return "".join(LETTERS.get(ch, ch) for ch in key.replace("&", "앤"))


def keys(name: str) -> list[str]:
    k = norm(name)
    return [k] if spelled(k) == k else [k, spelled(k)]


def corp_index(dart: Dart) -> dict[str, list[str]]:
    import xml.etree.ElementTree as ET
    blob = dart.get_bytes("corpCode.xml")
    if not blob:
        raise RuntimeError("corpCode.xml unavailable")
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        root = ET.fromstring(z.read(z.namelist()[0]))
    idx: dict[str, list[str]] = {}
    for e in root.iter("list"):
        if (e.findtext("stock_code") or "").strip():
            continue                      # listed members are covered by their own snapshot
        idx.setdefault(norm(e.findtext("corp_name") or ""), []).append(e.findtext("corp_code"))
    return idx


def find_corp(dart: Dart, idx: dict, name: str, jurir: str) -> str | None:
    for code in [c for k in keys(name) for c in idx.get(k, [])]:
        info = dart.get("company.json", corp_code=code)
        if (info.get("jurir_no") or "").replace("-", "") == jurir:
            return code
    return None


def latest_audit(dart: Dart, corp: str, today: dt.date) -> dict | None:
    lst = dart.get("list.json", corp_code=corp, bgn_de=(today - dt.timedelta(days=800)).strftime("%Y%m%d"),
                   end_de=today.strftime("%Y%m%d"), pblntf_ty="F", page_count=40)
    rows = [r for r in lst.get("list") or [] if AUDIT_NAME.search(r.get("report_nm") or "")]
    if not rows:
        return None
    # newest fiscal year; the stand-alone 감사보고서 before a 연결감사보고서 of the same year
    def rank(r):
        m = AUDIT_NAME.search(r["report_nm"])
        return (m.group(3) + m.group(4), m.group(2) is None, r["rcept_no"])
    best = max(rows, key=rank)
    m = AUDIT_NAME.search(best["report_nm"])
    return {"receipt": best["rcept_no"], "report": best["report_nm"].strip(), "consolidated": bool(m.group(2)),
            "fiscal": f"{m.group(3)}.{m.group(4)}"}


def audit_doc(dart: Dart, receipt: str) -> str | None:
    blob = dart.get_bytes("document.xml", rcept_no=receipt)
    if not blob:
        return None
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        return "\n".join(z.read(n).decode("utf-8", errors="ignore") for n in sorted(z.namelist()) if n.endswith(".xml"))


def groups_from_snapshots(only: set[str] | None) -> dict[str, dict]:
    """The same merged groups as groups.json (name variants joined by shared
    법인등록번호), with each member's 법인등록번호 kept."""
    snaps = []
    for f in sorted(OUT_DIR.glob("*_v1.json")):
        if f.name == "index_v1.json":
            continue
        try:
            snap = json.loads(f.read_text())
        except Exception:  # noqa: BLE001
            continue
        g = snap.get("group")
        if g and g.get("name") and not NO_GROUP.search(g["name"]):
            snaps.append(snap)
    groups = merge_groups(snaps, keep_jurir=True)
    if only:
        groups = {k: v for k, v in groups.items() if k in only or only & set(v.get("aliases") or [])}
    return {k: {**v, "receipt": v.get("as_of_receipt")} for k, v in groups.items()}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache", type=Path, default=Path(os.environ.get("TMPDIR", "/tmp")) / "kfa_pecr_cache")
    ap.add_argument("--groups", default="", help="comma-separated 기업집단 names (default: all)")
    ap.add_argument("--max-calls", type=int, default=None)
    ap.add_argument("--max-minutes", type=float, default=None)
    ap.add_argument("--recheck-days", type=int, default=30, help="re-read a member only after this many days")
    args = ap.parse_args()
    key = os.environ.get("DART_API_KEY", "").strip()
    if not key:
        print("DART_API_KEY is not set", file=sys.stderr)
        return 2
    dart, today = Dart(key, args.cache, args.max_calls), dt.date.today()
    deadline = time.monotonic() + args.max_minutes * 60 if args.max_minutes else None
    only = {g.strip() for g in args.groups.split(",") if g.strip()} or None
    out_path = OUT_DIR / "affiliates.json"
    prev = json.loads(out_path.read_text()).get("groups", {}) if out_path.exists() else {}
    groups = groups_from_snapshots(only)
    idx = corp_index(dart)
    result, stop = ({} if not only else dict(prev)), None
    for gname, g in sorted(groups.items()):
        old = {m.get("jurir_no") or m["name"]: m for name in [gname, *(g.get("aliases") or [])]
               for m in (prev.get(name) or {}).get("members", [])}
        members = []
        for m in g.get("members") or []:
            if m.get("listed"):
                continue
            jur = (m.get("jurir_no") or "").replace("-", "")
            rec = {"name": m["name"], "jurir_no": jur or None, "checked": today.isoformat()}
            if stop or (deadline and time.monotonic() > deadline):
                stop = stop or "deadline"
                members.append(old.get(jur or m["name"]) or {**rec, "status": "pending"})
                continue
            if not jur:
                members.append({**rec, "status": "foreign_or_no_jurir"})
                continue
            was = old.get(jur)
            # audit reports come once a year: a member checked in the last
            # --recheck-days keeps its record and spends no calls
            if was and was.get("status") not in ("pending", None) and was.get("checked") and \
                    (today - dt.date.fromisoformat(was["checked"])).days < args.recheck_days:
                members.append({**was, "name": m["name"]})
                continue
            try:
                corp = (was or {}).get("corp_code") or find_corp(dart, idx, m["name"], jur)
                if not corp:
                    members.append({**rec, "status": "no_corp_code"})
                    continue
                audit = latest_audit(dart, corp, today)
                if not audit:
                    members.append({**rec, "corp_code": corp, "status": "no_audit_report"})
                    continue
                if was and was.get("receipt") == audit["receipt"] and was.get("status") == "ok":
                    members.append({**was, "name": m["name"], "checked": today.isoformat()})
                    continue
                doc = audit_doc(dart, audit["receipt"])
                fs = statements(doc) if doc else None
                if not fs or not fs["current"].get("assets"):
                    members.append({**rec, "corp_code": corp, **audit, "status": "not_parsed"})
                    continue
                members.append({**rec, "corp_code": corp, **audit, "status": "ok", "gaap": fs.get("gaap"),
                                "period_end": fs.get("period_end"),
                                "current": compact(fs["current"]), "prior": compact(fs["prior"])})
            except BudgetExhausted as exc:
                stop = f"budget: {exc}"
                members.append(old.get(jur) or {**rec, "status": "pending"})
        members.sort(key=lambda x: -((x.get("current") or {}).get("revenue") or 0))
        counts = {}
        for x in members:
            counts[x["status"]] = counts.get(x["status"], 0) + 1
        result[gname] = {"name": gname, "aliases": g.get("aliases") or [], "as_of_receipt": g.get("receipt"),
                         "counts": counts, "members": members}
        print(f"{gname}: {counts}", file=sys.stderr, flush=True)
    out_path.write_text(json.dumps({
        "schema": "kfa_affiliates/1", "generated_at": today.isoformat(),
        "source": "상장 계열사 사업보고서의 계열회사 상세표(법인등록번호) → OpenDART 고유번호(법인등록번호 일치 확인) → 최신 감사보고서 본문 재무제표",
        "basis": "각 계열사의 별도(또는 연결) 감사보고서 수치. 일반기업회계기준(K-GAAP) 회사는 계정 정의가 상장사와 다를 수 있습니다.",
        "groups": dict(sorted(result.items()))}, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")
    if stop:
        print(f"STOP {stop} after {dart.calls} calls", file=sys.stderr)
    print(f"{len(groups)} groups, {dart.calls} OpenDART calls", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
