#!/usr/bin/env python3
"""Fill governance.five_pct (사업보고서 '5% 이상 주주' 표) into existing KFA snapshots.

The snapshot builder already reads this table, but only when a company's 지분·이사 block is
rebuilt, so most snapshots still lack it -- and that table is where 국민연금 and other
institutions show up (they rarely file their own 대량보유 보고 for every holding).
This reads one document per company (the FY 사업보고서 the snapshot already names) and
patches only governance.five_pct. Slow on purpose (OpenDART: 20,000 calls/day per key).

  DART_API_KEY=... python3 tools/ops/backfill_kfa_five_pct.py --pause 3 --max-docs 400
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_kfa_pecr_snapshots import ENGINE, OUT_DIR, BudgetExhausted, Dart, report_body  # noqa: E402

sys.path.insert(0, str(ENGINE))
from dart_kfa.ownership import five_pct_table  # noqa: E402


def todo() -> list[Path]:
    out = []
    for p in sorted(OUT_DIR.glob('0*_v1.json')):
        try:
            d = json.loads(p.read_text(encoding='utf-8'))
        except ValueError:
            continue
        g, fy = d.get('governance'), (d.get('receipts') or {}).get('FY')
        if g and fy and (g.get('five_pct') or {}).get('receipt') != fy:
            out.append(p)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pause', type=float, default=3.0, help='seconds between documents')
    ap.add_argument('--max-docs', type=int, default=400)
    ap.add_argument('--max-minutes', type=float, default=None)
    ap.add_argument('--cache', type=Path, default=Path(os.environ.get('TMPDIR', '/tmp')) / 'kfa_pecr_cache')
    a = ap.parse_args()
    key = os.environ.get('DART_API_KEY')
    if not key:
        print('DART_API_KEY is not set', file=sys.stderr)
        return 2
    dart = Dart(key, a.cache)
    t0, n, filled = time.time(), 0, 0
    paths = todo()
    print(f'{len(paths)} snapshots without the 5% table', flush=True)
    for p in paths[: a.max_docs]:
        if a.max_minutes and time.time() - t0 > a.max_minutes * 60:
            break
        d = json.loads(p.read_text(encoding='utf-8'))
        fy = d['receipts']['FY']
        try:
            body = report_body(dart, fy)
        except BudgetExhausted:
            print('OpenDART daily limit reached', flush=True)
            break
        n += 1
        if body:
            d['governance']['five_pct'] = {'receipt': fy, **(five_pct_table(body) or {'holders': []})}
            filled += bool(d['governance']['five_pct']['holders'])
            p.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
        if n % 25 == 0:
            print(f'{n} read, {filled} with holders', flush=True)
        time.sleep(a.pause)
    print(f'done: {n} read, {filled} with holders', flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
