#!/usr/bin/env python3
"""Bank-reserves card: RMP, 은행자산 대비, 수요곡선, 탄력성, 은행 설문 tabs; the RMP tab also on the Fed purchases card.
See macro_monitor/fed_reserves.py.

    python3 wire_fed_reserves.py

Runs after wire_free_cards.py (bank_reserves) and wire_fed_qeqt.py (fed_ust_ops). Keyless. A source that fails leaves
the card's previous tab; exit status 1 names it.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from macro_monitor import fed_reserves as fr  # noqa: E402
from macro_monitor import us_public_series as ups  # noqa: E402
from wire_soma_interest import put_panel  # noqa: E402

PACK = ROOT.parent.parent / "public" / "data" / "macro_monitor_v1.json"
SFOS = ROOT / "config" / "sfos_v1.json"


def main() -> int:
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    by = {i["id"]: i for i in next(c for c in pack["countries"] if c["iso3"] == "USA")["indicators"]}
    card, ops = by.get("bank_reserves"), by.get("fed_ust_ops")
    if not card:
        print("no bank_reserves card")
        return 1
    today, panels, errors = ups.now_iso()[:10], [], []

    def attempt(name, fn):
        try:
            panels.extend(p for p in fn() if p)
        except Exception as exc:  # noqa: BLE001 -- one source must not take the others down
            errors.append(f"{name}: {str(exc)[:200]}")

    def ample():
        ratio = fr.reserves_ratio(ups.fetch_fred("WRESBAL"), ups.fetch_fred("TLAACBW027SBOG"))
        effr = fr.weekly_spread(ups.fetch_fred("EFFR"), ups.fetch_fred("IORB"), [d for d, _ in ratio])
        return [fr.ratio_panel(ratio), fr.demand_panel(ratio, effr)]

    attempt("RMP", lambda: [fr.fetch_rmp(today)])
    attempt("reserves ratio", ample)
    attempt("elasticity", lambda: [fr.elasticity_panel(fr.parse_rde(fr._curl(fr.RDE_FILE)))])
    attempt("survey", lambda: [fr.sfos_panel(json.loads(SFOS.read_text(encoding="utf-8")))])

    changed = [p["id"] for p in panels if put_panel(card, p)]
    rmp = next((p for p in panels if p["id"] == "rmp"), None)
    if ops and put_panel(ops, rmp):
        changed.append("fed_ust_ops.rmp")
    if changed:
        PACK.write_text(json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"fed reserves: {len(panels)} tabs read, changed {changed or 'none'}")
    for e in errors:
        print(f"  FAILED {e}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
