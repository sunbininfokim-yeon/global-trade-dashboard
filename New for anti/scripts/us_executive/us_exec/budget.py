"""Engine 4 -- 부처 예산. Joins the dashboard's own budget file; collects nothing."""
from __future__ import annotations

from typing import Dict, Optional


def _by_code(rows, code):
    return next((r for r in rows or [] if r.get("code") == code), None)


def for_department(dept: dict, live: dict) -> Optional[Dict[str, object]]:
    annual = live["annual"]
    actuals = annual["budget"].get("agency_actuals") or {}
    out: Dict[str, object] = {}
    if actuals and dept.get("mts_id"):
        fy = max(actuals)
        row = next((a for a in actuals[fy]["agencies"] if a["id"] == dept["mts_id"]), None)
        if row:
            out["actual"] = {"fy": int(fy), "through": actuals[fy].get("through"), "complete": actuals[fy].get("complete"),
                             "value": row["value"], "prior": row.get("prior")}
    details = annual.get("agency_details") or {}
    proposal = next((d for d in details.values() if d.get("status") == "proposal_estimate"), None)
    if proposal and dept.get("omb_code"):
        part = {"fy": proposal["fy"], "baseline_fy": proposal["baseline_fy"]}
        for kind in ("discretionary", "mandatory"):
            row = _by_code(proposal.get(kind), dept["omb_code"])
            if row:
                bureaus = [c for c in row.get("children") or [] if c.get("prior") is not None]
                bureaus.sort(key=lambda c: abs(c["value"] - c["prior"]), reverse=True)
                part[kind] = {"value": row["value"], "prior": row["prior"],
                              "movers": [{"name": c["name"], "value": c["value"], "prior": c["prior"]} for c in bureaus[:5]]}
        if len(part) > 2:
            out["proposal"] = part
    return out or None
