"""Engine 3 -- 의회 법안·법률 → 부처. Reads the policy database's bills and their CRS summaries.

Only bills that cleared committee or further. The CRS summary (or the title)
has to name the department; the sentence that does is the evidence.
"""
from __future__ import annotations

import os
from typing import Dict, List

from . import text, web

STAGES = {  # stage -> (rank, label)
    "enacted": (0, "법률 제정"), "presented_to_president": (1, "대통령 송부"), "passed_both_chambers": (2, "양원 통과"),
    "resolving_differences": (3, "양원 조정"), "vetoed": (3, "거부권"), "second_chamber": (4, "상대원 심사"),
    "passed_origin_chamber": (5, "발의원 통과"), "reported": (6, "위원회 통과"),
}
COLUMNS = "bill_id,title,current_stage,law_number,latest_action_date,latest_action_text,policy_area_id,summary,congress_url"


def rows(congress: int) -> List[dict]:
    base, key = os.environ["SUPABASE_URL"].rstrip("/"), os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    out, offset = [], 0
    while True:
        page = web.get_json(web.query(f"{base}/rest/v1/bills", {
            "select": COLUMNS, "congress_number": f"eq.{congress}", "current_stage": f"in.({','.join(STAGES)})",
            "order": "bill_id.asc", "limit": 500, "offset": offset,
        }), headers={"apikey": key, "Authorization": f"Bearer {key}", "Accept": "application/json"})
        out += page
        if len(page) < 500:
            return out
        offset += 500


def normalise(bill: dict) -> dict:
    summary = text.clean(bill.get("summary") or "")
    depts = text.affected_departments(summary) if summary else []
    basis = "crs_summary"
    if not depts:
        depts, basis = text.affected_departments(bill["title"]), "title"
    return {
        "id": bill["bill_id"], "title": bill["title"], "stage": bill["current_stage"], "law": bill.get("law_number"),
        "date": bill.get("latest_action_date"), "action": text.clip(bill.get("latest_action_text"), 200),
        "summary": text.clip(summary, 600), "url": bill.get("congress_url"),
        "depts": depts, "basis": basis, "budget": text.budget_clauses(summary),
    }


def collect(congress: int) -> Dict[str, object]:
    bills = rows(congress)
    kept = [r for r in map(normalise, bills) if r["depts"]]
    kept.sort(key=lambda r: r["date"] or "", reverse=True)
    kept.sort(key=lambda r: STAGES[r["stage"]][0])
    return {"rows": kept, "scanned": len(bills)}
