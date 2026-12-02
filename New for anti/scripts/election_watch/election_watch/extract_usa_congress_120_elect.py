"""Build config/extracted/usa_congress_120_elect.json (120th Congress members-elect).

Kept strictly apart from the sitting 119th roster (usa_congress.json), which this
module only reads. Inputs:

- config/sources/usa_2026_results_seed.json — hand-curated, auditable calls and
  state certifications (refreshed by Cursor via usa_2026_calls_import).
- config/extracted/usa_congress.json — 119th roster for incumbents, prior party
  and the Senate seats not up in 2026 (class info attached by
  extract_usa_senate_terms).

    python -m election_watch.extract_usa_congress_120_elect [--check-certifications] [--today YYYY-MM-DD]

Exits 1 when validation fails; the output is still written so the failure can be
inspected, but CI must not publish it.
"""
from __future__ import annotations

import argparse
import json
import unicodedata
import urllib.request
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

ROOT = Path(__file__).resolve().parents[1]
SEED_PATH = ROOT / "config" / "sources" / "usa_2026_results_seed.json"
CONGRESS_PATH = ROOT / "config" / "extracted" / "usa_congress.json"
OUT_PATH = ROOT / "config" / "extracted" / "usa_congress_120_elect.json"

SCHEMA = "usa_congress_120_elect_v1"
CALL_STATUSES = ("certified", "ap_call", "runoff", "rcv_pending", "uncalled")
RESOLVED = ("certified", "ap_call")
PARTIES = ("DEM", "GOP", "IND", "OTH")
HOUSE_SEATS = 435
HOUSE_MAJORITY = 218
SENATE_SEATS = 100
SENATE_MAJORITY = 51
FEED_STALE_DAYS = 8

STATUS_LABEL_KO = {
    "certified": "주 인증",
    "ap_call": "AP 판정",
    "runoff": "결선",
    "rcv_pending": "순위선택 집계 대기",
    "uncalled": "미확정",
}

POLICY_KO = (
    "120대 의회 당선자 집계. 119대 현직 명부와 별개 파일이며 현직 명부에 예측·판정을 쓰지 않는다. "
    "'certified' 는 주 선거관리 기관의 인증 문서·공식 개표 URL 이 있는 의석만, 'ap_call' 은 AP 판정(공식 결과 아님)이다. "
    "다수당 전망은 주 인증 의석만으로 과반이 되지 않는 한 '보도 기준'으로 표기한다."
)
ARCHIVAL_NOTE_KO = (
    "2027-01-03 120대 의회 개원 후 현직 명부(usa_congress.json)는 congress.gov 120대 자료로 다시 만든다. "
    "그 시점부터 이 파일은 선거 결과 기록(보관용)이다."
)


def load_json(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _norm(text: Optional[str]) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return " ".join(text.lower().replace(".", " ").replace(",", " ").split())


def _last_name(roster_name: str) -> str:
    return _norm(roster_name.split(",")[0])


def match_member(name: Optional[str], members: Iterable[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Unique roster member whose surname ends the candidate's name, else None."""
    target = _norm(name)
    if not target:
        return None
    hits = [m for m in members if target == _last_name(m["name"]) or target.endswith(" " + _last_name(m["name"]))]
    return hits[0] if len(hits) == 1 else None


def seat_id(chamber: str, state: str, district: Optional[str], special: bool = False) -> str:
    if chamber == "house":
        return f"house:{state}:{district}"
    return f"senate:{state}" + (":special" if special else "")


def _roster_index(congress: Dict[str, Any]) -> Dict[str, Any]:
    members = [dict(m) for m in congress.get("members") or []]
    abbr_of = {m["state"]: m["state_abbr"] for m in members if m.get("state") and m.get("state_abbr")}
    for m in members:
        if not m.get("state_abbr"):
            m["state_abbr"] = abbr_of.get(m.get("state"))
    house = [m for m in members if m.get("chamber") == "house" and not m.get("is_delegate")]
    senate = [m for m in members if m.get("chamber") == "senate"]
    return {
        "house_by_state": _group(house),
        "house_by_seat": {(m.get("state_abbr"), str(m.get("district"))): m for m in house},
        "senate_by_state": _group(senate),
        "vacancies": {
            (v.get("state"), str(v.get("district"))): v
            for v in congress.get("vacancies") or []
            if v.get("chamber") == "house"
        },
        "senate": senate,
    }


def _group(members: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    for m in members:
        out.setdefault(m.get("state_abbr"), []).append(m)
    return out


def _prior(call: Dict[str, Any], idx: Dict[str, Any]) -> Dict[str, Any]:
    state = call["state"]
    if call["chamber"] == "house":
        holder = idx["house_by_seat"].get((state, str(call["district"])))
        if holder is None and str(call["district"]) == "1":
            holder = idx["house_by_seat"].get((state, "0"))  # at-large seats are district 0 in the roster
        if holder:
            return {"prior_party": holder.get("abbr"), "prior_member": holder.get("name"), "prior_bioguide": holder.get("bioguideId")}
        vacancy = idx["vacancies"].get((state, str(call["district"])))
        if vacancy:
            return {"prior_party": vacancy.get("prior_party_abbr"), "prior_member": vacancy.get("prior_member"), "prior_bioguide": None, "prior_vacant": True}
        return {"prior_party": None, "prior_member": None, "prior_bioguide": None}
    up = [
        m for m in idx["senate_by_state"].get(state, [])
        if m.get("up_in_2026") and (m.get("election_kind_2026") == "special") == bool(call.get("special"))
    ]
    if len(up) == 1:
        m = up[0]
        return {"prior_party": m.get("abbr"), "prior_member": m.get("name"), "prior_bioguide": m.get("bioguideId"), "senate_class": m.get("senate_class")}
    return {"prior_party": None, "prior_member": None, "prior_bioguide": None, "senate_class": None}


def build_seat(call: Dict[str, Any], seed: Dict[str, Any], idx: Dict[str, Any], overrides: Dict[str, Dict[str, Any]], today: date) -> Dict[str, Any]:
    chamber = call["chamber"]
    sid = seat_id(chamber, call["state"], call.get("district"), bool(call.get("special")))
    ov = overrides.get(sid, {})
    status = call.get("call_status") or "uncalled"
    if status not in CALL_STATUSES:
        status = "uncalled"
    resolved = status in RESOLVED
    pool = idx["house_by_state" if chamber == "house" else "senate_by_state"].get(call["state"], [])

    winner = call.get("winner_name") if resolved else None
    incumbent = match_member(winner, pool) if winner and call.get("winner_is_incumbent") else None
    defeated = []
    if resolved:
        for name in call.get("incumbents_on_ballot") or []:
            if _norm(name) == _norm(winner):
                continue
            m = match_member(name, pool)
            defeated.append({"name": name, "bioguide": m.get("bioguideId") if m else None, "party": m.get("abbr") if m else None})

    prior = _prior(call, idx)
    party = call.get("party") if resolved else None
    if not resolved:
        flipped = None
    elif call.get("source_flipped") is not None:
        flipped = bool(call["source_flipped"])
    elif prior.get("prior_party") and party:
        flipped = party != prior["prior_party"]
    else:
        flipped = None

    redistricting = seed.get("redistricting") or {}
    redistricted = (call["state"] in (redistricting.get("states") or [])) if chamber == "house" and redistricting else None

    seat: Dict[str, Any] = {
        "seat_id": sid,
        "chamber": chamber,
        "state": call["state"],
        "district": call.get("district"),
        "senate_class": prior.get("senate_class") if chamber == "senate" else None,
        "special": bool(call.get("special")),
        "winner_name": winner,
        "party": party,
        "incumbent_bioguide": incumbent.get("bioguideId") if incumbent else None,
        "prior_party": prior.get("prior_party"),
        "prior_member": prior.get("prior_member"),
        "prior_vacant": bool(prior.get("prior_vacant")),
        "flipped": flipped,
        "incumbent_defeated": bool(defeated) if resolved else None,
        "defeated_incumbents": defeated,
        "redistricted": redistricted,
        "call_status": status,
        "call_status_label_ko": STATUS_LABEL_KO[status],
        "called_by": call.get("called_by") if status in ("ap_call", "runoff") else None,
        "called_at": call.get("called_at") if status in ("ap_call", "runoff") else None,
        "call_source_url": call.get("call_source_url") if status in ("ap_call", "runoff") else None,
        "certified_at": None,
        "certification_source_url": None,
        "runoff_candidates": call.get("runoff_candidates") if status == "runoff" else None,
        "leader": call.get("leader") if not resolved else None,
        "expected_resolution_date": None,
        "stale": False,
        "note_ko": None,
        "top_candidates": call.get("top_candidates") or [],
    }
    for key in ("called_at", "call_source_url", "note_ko", "expected_resolution_date", "concession_source_url"):
        if ov.get(key) is not None:
            if key in ("called_at", "call_source_url") and status not in ("ap_call", "runoff"):
                continue
            seat[key] = ov[key]
    if ov.get("call_status") in CALL_STATUSES:
        seat["call_status"] = ov["call_status"]
        seat["call_status_label_ko"] = STATUS_LABEL_KO[ov["call_status"]]

    cert = (seed.get("certifications") or {}).get(call["state"])
    if cert and sid not in (cert.get("excluded_seats") or []) and seat["call_status"] == "ap_call":
        seat["call_status"] = "certified"
        seat["call_status_label_ko"] = STATUS_LABEL_KO["certified"]
        seat["certified_at"] = cert.get("certified_at")
        seat["certification_source_url"] = cert.get("certification_source_url")

    exp = seat.get("expected_resolution_date")
    if seat["call_status"] not in RESOLVED and exp and date.fromisoformat(exp[:10]) < today:
        seat["stale"] = True
    return seat


def build_delegates(seed: Dict[str, Any], congress: Dict[str, Any]) -> List[Dict[str, Any]]:
    roster = {
        m.get("state"): m for m in congress.get("members") or [] if m.get("chamber") == "house" and m.get("is_delegate")
    }
    names = {
        "DC": "District of Columbia", "GU": "Guam", "VI": "Virgin Islands", "AS": "American Samoa",
        "MP": "Northern Mariana Islands", "PR": "Puerto Rico",
    }
    out = []
    for row in seed.get("delegates") or []:
        holder = roster.get(names.get(row["state"], ""))
        out.append(
            {
                "seat_id": f"delegate:{row['state']}",
                "state": row["state"],
                "up_in_2026": not row.get("not_up_in_2026"),
                "winner_name": None,
                "party": None,
                "call_status": "uncalled" if not row.get("not_up_in_2026") else None,
                "call_status_label_ko": STATUS_LABEL_KO["uncalled"] if not row.get("not_up_in_2026") else "선거 없음",
                "reported_winner": row.get("reported_winner"),
                "prior_party": holder.get("abbr") if holder else None,
                "prior_member": holder.get("name") if holder else None,
                "note_ko": row.get("note_ko"),
            }
        )
    return out


def _party_counts(rows: Iterable[Dict[str, Any]], key: str = "party") -> Dict[str, int]:
    c = Counter((r.get(key) or "OTH") if r.get(key) in PARTIES or r.get(key) is None else "OTH" for r in rows)
    return {p: c.get(p, 0) for p in PARTIES if c.get(p, 0)}


def _projected(by_party: Dict[str, int], certified_by_party: Dict[str, int], threshold: int) -> Dict[str, Any]:
    if not by_party:
        return {"party": None, "seats": 0, "basis_ko": "판정 없음", "certified": False}
    party, seats = max(by_party.items(), key=lambda kv: kv[1])
    cert = certified_by_party.get(party, 0)
    if cert >= threshold:
        return {"party": party, "seats": seats, "basis_ko": "주 인증 기준", "certified": True}
    if seats >= threshold:
        return {"party": party, "seats": seats, "basis_ko": "보도 기준(AP 판정)", "certified": False}
    return {"party": None, "seats": seats, "basis_ko": "과반 미확정", "certified": False}


def _seat_label(seat: Dict[str, Any]) -> str:
    if seat["chamber"] == "house":
        return f"{seat['state']}-{'AL' if seat['district'] in ('0', '1') and seat['state'] in ('AK', 'DE', 'ND', 'SD', 'VT', 'WY') else seat['district']}"
    return f"{seat['state']} 상원" + (" 보궐" if seat.get("special") else "")


def chamber_summary(seats: List[Dict[str, Any]], threshold: int, total: int, continuing: Optional[Dict[str, int]] = None) -> Dict[str, Any]:
    status_counts = {s: sum(1 for x in seats if x["call_status"] == s) for s in CALL_STATUSES}
    certified = [x for x in seats if x["call_status"] == "certified"]
    called = [x for x in seats if x["call_status"] in RESOLVED]
    unresolved = [x for x in seats if x["call_status"] not in RESOLVED]
    leaders = [x["leader"] for x in unresolved if x.get("leader")]
    elected_by_party = _party_counts(called)
    certified_by_party = _party_counts(certified)
    composition = dict(elected_by_party)
    certified_comp = dict(certified_by_party)
    if continuing:
        for p, n in continuing.items():
            composition[p] = composition.get(p, 0) + n
            certified_comp[p] = certified_comp.get(p, 0) + n
    flips = Counter(x["party"] for x in called if x.get("flipped"))
    defeated = Counter(d.get("party") or "unknown" for x in called for d in x.get("defeated_incumbents") or [])
    return {
        "seats_total": total,
        "seats_up": len(seats),
        "majority_threshold": threshold,
        "status_counts": status_counts,
        "status_labels_ko": STATUS_LABEL_KO,
        "by_party": {
            "certified": certified_by_party,
            "ap_call": _party_counts([x for x in seats if x["call_status"] == "ap_call"]),
            "called_incl_certified": elected_by_party,
            "leading_not_called": _party_counts(leaders),
        },
        "continuing_not_up": continuing,
        "composition_reported": composition,
        "composition_certified_only": certified_comp,
        "projected_majority": _projected(composition, certified_comp, threshold),
        "flips_gained_by_party": dict(flips),
        "incumbents_defeated_by_party": dict(defeated),
        "unresolved_seats": [
            {"seat_id": x["seat_id"], "label": _seat_label(x), "call_status": x["call_status"],
             "leader": x.get("leader"), "runoff_candidates": x.get("runoff_candidates"),
             "expected_resolution_date": x.get("expected_resolution_date"), "stale": x["stale"]}
            for x in unresolved
        ],
    }


def senate_continuing(congress: Dict[str, Any]) -> Dict[str, int]:
    rows = [m for m in congress.get("members") or [] if m.get("chamber") == "senate" and m.get("up_in_2026") is False]
    return _party_counts(rows, key="abbr")


def certification_overdue(seed: Dict[str, Any], today: date) -> List[Dict[str, Any]]:
    sched = (seed.get("certification_schedule") or {}).get("deadlines") or {}
    certs = seed.get("certifications") or {}
    out = []
    for state, deadline in sorted(sched.items()):
        if deadline and state not in certs and date.fromisoformat(deadline) < today:
            out.append({"state": state, "deadline": deadline})
    return out


def check_certification_urls(seed: Dict[str, Any], timeout: int = 30) -> Dict[str, Any]:
    results = {}
    for state, cert in sorted((seed.get("certifications") or {}).items()):
        url = cert.get("certification_source_url")
        row: Dict[str, Any] = {"url": url, "http_status": None, "mentions_official": None, "error": None}
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (election_watch)"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                row["http_status"] = resp.status
                body = resp.read(2_000_000).decode("utf-8", errors="replace").lower()
            row["mentions_official"] = any(w in body for w in ("official", "certif", "canvass"))
        except Exception as exc:  # noqa: BLE001 - recorded, never fatal
            row["error"] = f"{type(exc).__name__}: {exc}"[:200]
        results[state] = row
    return {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "results": results}


def validate(doc: Dict[str, Any], expected_senate_up: int) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []
    seats = doc["seats"]
    ids = Counter(s["seat_id"] for s in seats)
    errors += [f"duplicate seat {sid}" for sid, n in ids.items() if n > 1]
    house = [s for s in seats if s["chamber"] == "house"]
    senate = [s for s in seats if s["chamber"] == "senate"]
    if len(house) != HOUSE_SEATS:
        errors.append(f"house seats {len(house)} != {HOUSE_SEATS}")
    if len(senate) != expected_senate_up:
        errors.append(f"senate seats up {len(senate)} != roster up_in_2026 {expected_senate_up}")
    for s in seats:
        st = s["call_status"]
        if st not in CALL_STATUSES:
            errors.append(f"{s['seat_id']}: bad call_status {st}")
        if st == "certified" and not (s.get("certification_source_url") and s.get("certified_at")):
            errors.append(f"{s['seat_id']}: certified without certification_source_url/certified_at")
        if st == "ap_call" and not s.get("call_source_url"):
            errors.append(f"{s['seat_id']}: ap_call without call_source_url")
        if st in RESOLVED and not (s.get("winner_name") and s.get("party")):
            errors.append(f"{s['seat_id']}: resolved without winner/party")
        if st not in RESOLVED and s.get("winner_name"):
            errors.append(f"{s['seat_id']}: unresolved seat carries a winner")
        if st in RESOLVED and s.get("prior_party") is None:
            warnings.append(f"{s['seat_id']}: prior_party unknown")
        if s.get("stale"):
            warnings.append(f"{s['seat_id']}: stale ({st}, expected {s.get('expected_resolution_date')})")
    for name, chamber_seats in (("house", house), ("senate", senate)):
        summ = doc["summary"][name]
        if sum(summ["status_counts"].values()) != len(chamber_seats):
            errors.append(f"{name}: status counts do not sum to seats")
        called = summ["status_counts"]["certified"] + summ["status_counts"]["ap_call"]
        if sum(summ["by_party"]["called_incl_certified"].values()) != called:
            errors.append(f"{name}: party counts do not sum to called seats")
    sen = doc["summary"]["senate"]
    if sum(sen["composition_reported"].values()) + sum(1 for s in senate if s["call_status"] not in RESOLVED) != SENATE_SEATS:
        errors.append("senate: continuing + elected + unresolved != 100")
    for row in doc["summary"].get("certification_overdue") or []:
        warnings.append(f"{row['state']}: certification deadline {row['deadline']} passed, no certification URL in seed")
    return {"ok": not errors, "errors": errors, "warnings": warnings}


def build(seed: Dict[str, Any], congress: Dict[str, Any], today: date, certification_checks: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    idx = _roster_index(congress)
    overrides = {
        seat_id(o["chamber"], o["state"], o.get("district"), bool(o.get("special"))): o
        for o in seed.get("overrides") or []
    }
    calls = list(seed.get("house_calls") or []) + list(seed.get("senate_calls") or [])
    seats = [build_seat(c, seed, idx, overrides, today) for c in calls]
    house = [s for s in seats if s["chamber"] == "house"]
    senate = [s for s in seats if s["chamber"] == "senate"]
    feed = seed.get("call_feed") or {}
    collected = feed.get("collected_at")
    feed_stale = (
        collected is None
        or (today - date.fromisoformat(collected[:10])).days > FEED_STALE_DAYS
    )
    certs = seed.get("certifications") or {}
    doc = {
        "schema": SCHEMA,
        "as_of": seed.get("as_of"),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "policy_ko": POLICY_KO,
        "archival_note_ko": ARCHIVAL_NOTE_KO,
        "sources": {
            "seed": "config/sources/usa_2026_results_seed.json",
            "call_feed": feed,
            "redistricting": seed.get("redistricting"),
            "certification_schedule_url": (seed.get("certification_schedule") or {}).get("source_url"),
            "roster_119": {"path": "config/extracted/usa_congress.json", "as_of": congress.get("as_of")},
        },
        "summary": {
            "house": chamber_summary(house, HOUSE_MAJORITY, HOUSE_SEATS),
            "senate": chamber_summary(senate, SENATE_MAJORITY, SENATE_SEATS, senate_continuing(congress)),
            "certified_states": [
                {"state": st, **{k: v for k, v in c.items() if k != "excluded_seats"}, "excluded_seats": c.get("excluded_seats") or []}
                for st, c in sorted(certs.items())
            ],
            "certification_reported_unverified": seed.get("certification_reported_unverified") or {},
            "certification_overdue": certification_overdue(seed, today),
            "stale_seats": [s["seat_id"] for s in seats if s["stale"]],
            "feed_collected_at": collected,
            "feed_stale": feed_stale,
            "checked_on": today.isoformat(),
        },
        "seats": seats,
        "delegates": build_delegates(seed, congress),
        "certification_checks": certification_checks,
    }
    expected_up = sum(1 for m in idx["senate"] if m.get("up_in_2026"))
    doc["validation"] = validate(doc, expected_up)
    return doc


BOARD_SEAT_FIELDS = (
    "seat_id", "chamber", "state", "district", "senate_class", "special", "winner_name", "party",
    "incumbent_bioguide", "prior_party", "flipped", "incumbent_defeated", "redistricted",
    "call_status", "call_status_label_ko", "called_by", "called_at", "call_source_url",
    "certified_at", "certification_source_url", "runoff_candidates", "leader",
    "expected_resolution_date", "stale", "note_ko",
)


def board_view(doc: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Slice published under countries[USA].ui_ready.congress.elect_120."""
    if not doc:
        return None
    return {
        "schema": doc.get("schema"),
        "as_of": doc.get("as_of"),
        "policy_ko": doc.get("policy_ko"),
        "archival_note_ko": doc.get("archival_note_ko"),
        "summary": doc.get("summary"),
        "seats": [{k: s.get(k) for k in BOARD_SEAT_FIELDS} for s in doc.get("seats") or []],
        "delegates": doc.get("delegates"),
        "validation_ok": (doc.get("validation") or {}).get("ok"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", default=str(SEED_PATH))
    ap.add_argument("--congress", default=str(CONGRESS_PATH))
    ap.add_argument("--out", default=str(OUT_PATH))
    ap.add_argument("--today", default=None, help="YYYY-MM-DD; defaults to UTC today")
    ap.add_argument("--check-certifications", action="store_true")
    args = ap.parse_args()
    today = date.fromisoformat(args.today) if args.today else datetime.now(timezone.utc).date()
    seed = load_json(Path(args.seed))
    congress = load_json(Path(args.congress))
    checks = check_certification_urls(seed) if args.check_certifications else None
    doc = build(seed, congress, today, checks)
    Path(args.out).write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    s = doc["summary"]
    print(json.dumps({
        "house": {"status": s["house"]["status_counts"], "by_party": s["house"]["by_party"]["called_incl_certified"]},
        "senate": {"status": s["senate"]["status_counts"], "composition": s["senate"]["composition_reported"]},
        "certified_states": [c["state"] for c in s["certified_states"]],
        "stale_seats": s["stale_seats"],
        "feed_stale": s["feed_stale"],
        "errors": doc["validation"]["errors"],
        "warnings": len(doc["validation"]["warnings"]),
    }, ensure_ascii=False))
    return 0 if doc["validation"]["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
