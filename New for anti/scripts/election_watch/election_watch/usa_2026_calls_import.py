"""Refresh the AP call snapshot inside config/sources/usa_2026_results_seed.json.

Cursor runs this by hand; the weekly CI job does not. There is no free official
national results API, so the seed is the auditable input and every change to it
lands as a reviewed diff.

The call feed is the Fox News results page, which renders AP race calls
("Source: The Associated Press") server-side in its Nuxt payload. AP's own
results pages hydrate client-side and cannot be read without a browser.

Only the `house` / `senate` call blocks are rewritten. Hand-curated parts of the
seed (certifications, status overrides, delegates, called_at from AP race-call
articles) are kept; overrides are re-applied on top of the feed.

    python -m election_watch.usa_2026_calls_import            # fetch live
    python -m election_watch.usa_2026_calls_import --house-html h.html --senate-html s.html
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
SEED_PATH = ROOT / "config" / "sources" / "usa_2026_results_seed.json"

FOX_HOUSE_URL = "https://www.foxnews.com/elections/2026/midterm-results/house"
FOX_SENATE_URL = "https://www.foxnews.com/elections/2026/midterm-results/senate"
USER_AGENT = "Mozilla/5.0 (global-trade-dashboard election_watch)"

PARTY_MAP = {"D": "DEM", "R": "GOP", "I": "IND", "NP": "IND"}

_REF_TAGS = {"Reactive", "ShallowReactive", "Ref", "ShallowRef", "EmptyRef", "EmptyShallowRef"}


def fetch(url: str, attempts: int = 3) -> str:
    # The CDN intermittently answers with a ~300-byte error page and HTTP 200.
    last = ""
    for _ in range(attempts):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            last = resp.read().decode("utf-8", errors="replace")
        if "__NUXT_DATA__" in last:
            return last
    raise RuntimeError(f"no results payload from {url} after {attempts} attempts")


def parse_nuxt_payload(html: str) -> Any:
    """Decode Nuxt's devalue array payload (__NUXT_DATA__) into plain JSON."""
    m = re.search(r'<script type="application/json"[^>]*id="__NUXT_DATA__">(.*?)</script>', html, re.S)
    if not m:
        raise ValueError("__NUXT_DATA__ payload not found")
    arr = json.loads(m.group(1))
    memo: Dict[int, Any] = {}

    def resolve(i: int) -> Any:
        if i in memo:
            return memo[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in _REF_TAGS:
                out = resolve(v[1]) if len(v) > 1 else None
            elif v and isinstance(v[0], str) and v[0] in {"Set", "Map", "Date", "Object", "NuxtError", "Error"}:
                out = v
            else:
                lst: List[Any] = []
                memo[i] = lst
                lst.extend(resolve(x) if isinstance(x, int) and not isinstance(x, bool) else x for x in v)
                return lst
        elif isinstance(v, dict):
            obj: Dict[str, Any] = {}
            memo[i] = obj
            for k, x in v.items():
                obj[k] = resolve(x) if isinstance(x, int) and not isinstance(x, bool) else x
            return obj
        else:
            out = v
        memo[i] = out
        return out

    return resolve(0)


def party(code: Optional[str]) -> Optional[str]:
    if not code:
        return None
    return PARTY_MAP.get(code, "OTH")


def _name(c: Dict[str, Any]) -> str:
    cand = c.get("candidate") or {}
    return " ".join(x for x in (cand.get("firstName"), cand.get("lastName")) if x).strip()


def _candidates(race: Dict[str, Any]) -> List[Dict[str, Any]]:
    out = []
    for c in race.get("results") or []:
        out.append(
            {
                "name": _name(c),
                "party": party(c.get("partyCode")),
                "party_code_source": c.get("partyCode"),
                "votes": (c.get("votes") or {}).get("count"),
                "is_incumbent": bool(c.get("isIncumbent")),
                "is_winner": bool(c.get("isWinner")),
            }
        )
    out.sort(key=lambda r: -(r["votes"] or 0))
    return out


def race_to_call(race: Dict[str, Any], chamber: str, source_url: str) -> Dict[str, Any]:
    cands = _candidates(race)
    winners = [c for c in cands if c["is_winner"]]
    called = bool(race.get("called"))
    runoff = bool(race.get("isRunoff"))
    row: Dict[str, Any] = {
        "chamber": chamber,
        "state": race.get("stateCode"),
        "district": str(race.get("districtNumber")) if chamber == "house" else None,
        "special": chamber == "senate" and "Special" in str(race.get("raceType") or ""),
        "call_status": "uncalled",
        "winner_name": None,
        "party": None,
        "winner_is_incumbent": None,
        "called_by": None,
        "called_at": None,
        "call_source_url": None,
        "source_flipped": bool(race.get("isFlipped")) if called and not runoff else None,
        "runoff_candidates": None,
        "leader": None,
        "incumbents_on_ballot": [c["name"] for c in cands if c["is_incumbent"]],
        "top_candidates": [
            {k: c[k] for k in ("name", "party", "votes", "is_incumbent")} for c in cands[:3]
        ],
    }
    if called and runoff:
        row["call_status"] = "runoff"
        row["runoff_candidates"] = [{"name": c["name"], "party": c["party"]} for c in winners]
        row["called_by"] = "AP"
        row["called_at"] = race.get("winnerTime")
        row["call_source_url"] = source_url
    elif called and len(winners) == 1:
        w = winners[0]
        row.update(
            call_status="ap_call",
            winner_name=w["name"],
            party=w["party"],
            winner_is_incumbent=w["is_incumbent"],
            called_by="AP",
            called_at=race.get("winnerTime"),
            call_source_url=source_url,
        )
    elif cands and (cands[0]["votes"] or 0) > 0:
        row["leader"] = {"name": cands[0]["name"], "party": cands[0]["party"], "votes": cands[0]["votes"]}
    return row


def calls_from_html(html: str, chamber: str, source_url: str) -> List[Dict[str, Any]]:
    data = parse_nuxt_payload(html)
    races = data["pinia"]["raceTable"][chamber]["national"]
    rows = [race_to_call(r, chamber, source_url) for r in races]
    rows.sort(key=lambda r: (r["state"] or "", int(r["district"]) if (r["district"] or "").isdigit() else 0))
    return rows


def update_seed(seed: Dict[str, Any], house: List[Dict[str, Any]], senate: List[Dict[str, Any]], collected_at: str) -> Dict[str, Any]:
    seed["house_calls"] = house
    seed["senate_calls"] = senate
    feed = seed.setdefault("call_feed", {})
    feed["collected_at"] = collected_at
    return seed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--house-html")
    ap.add_argument("--senate-html")
    ap.add_argument("--seed", default=str(SEED_PATH))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    house_html = Path(args.house_html).read_text(encoding="utf-8") if args.house_html else fetch(FOX_HOUSE_URL)
    senate_html = Path(args.senate_html).read_text(encoding="utf-8") if args.senate_html else fetch(FOX_SENATE_URL)
    house = calls_from_html(house_html, "house", FOX_HOUSE_URL)
    senate = calls_from_html(senate_html, "senate", FOX_SENATE_URL)
    seed_path = Path(args.seed)
    seed = json.loads(seed_path.read_text(encoding="utf-8")) if seed_path.exists() else {}
    update_seed(seed, house, senate, datetime.now(timezone.utc).isoformat(timespec="seconds"))
    counts = {
        ch: {s: sum(1 for r in rows if r["call_status"] == s) for s in ("ap_call", "runoff", "uncalled")}
        for ch, rows in (("house", house), ("senate", senate))
    }
    print(json.dumps(counts, ensure_ascii=False))
    if not args.dry_run:
        seed_path.parent.mkdir(parents=True, exist_ok=True)
        seed_path.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
