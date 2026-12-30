#!/usr/bin/env python3
"""Korea card: direct investment abroad, with the United States and other partners (macro_monitor/kr_direct_investment.py).

    ECOS_API_KEY=... python3 wire_kr_direct_investment.py      # without the key: config/kr_direct_investment_v1.json
"""
from __future__ import annotations

import json
from pathlib import Path

from macro_monitor import kr_direct_investment as di
from macro_monitor import kr_public_series as krs
from macro_monitor import us_public_series as ups

HERE = Path(__file__).resolve().parent
PACK = HERE.parent.parent / "public" / "data" / "macro_monitor_v1.json"
CACHE = HERE / "config" / "kr_direct_investment_v1.json"


def main() -> int:
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    cache, updates, now = krs.load_cache(CACHE), {}, ups.now_iso()
    reader = krs.ecos_reader(cache, updates)
    points, panels, text = di.build(lambda stat, cycle, items: reader(stat, cycle, items)[0])
    if updates:
        krs.save_cache(cache, updates, now, CACHE)
    kor = next(c for c in pack["countries"] if c["iso3"] == "KOR")
    changed = di.put(kor, points, panels, text, now)
    if changed:
        PACK.write_text(json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(f"KOR direct investment: {points[-1][0][:7]} {points[-1][1]:.1f}bn, {'changed' if changed else 'unchanged'}. {text}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
