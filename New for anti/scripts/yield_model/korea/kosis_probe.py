"""One-off: find the KOSIS rice yield tables (시도별 논벼 생산량) and print their shape."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "macro_monitor"))
from macro_monitor import kosis  # noqa: E402

for kw in ("논벼 생산량", "시도별 논벼", "쌀 생산량 시도", "미곡 생산량", "논벼 10a당"):
    print(f"# {kw}", flush=True)
    try:
        hits = kosis.search(kw, count=10)
    except kosis.KosisError as exc:
        print("  search failed", exc); continue
    for h in hits:
        print(f"  - {h.get('ORG_ID')}/{h.get('TBL_ID')} {h.get('TBL_NM')} | {h.get('STRT_PRD_DE')}~{h.get('END_PRD_DE')}", flush=True)

for org, tbl in (("101", "DT_1ET0028"), ("101", "DT_1ET0013"), ("101", "DT_1ET0004")):
    for se in ("Y",):
        try:
            rows = kosis.data(org, tbl, prd_se=se, newest=2)
        except kosis.KosisError as exc:
            print(org, tbl, exc); continue
        print(f"DATA {org}/{tbl} {rows[0].get('TBL_NM') if rows else '-'} rows={len(rows)}")
        print("  C1:", sorted({(r.get('C1'), r.get('C1_NM')) for r in rows})[:25])
        print("  C2:", sorted({(r.get('C2'), r.get('C2_NM')) for r in rows if r.get('C2')})[:10])
        print("  ITM:", sorted({(r.get('ITM_ID'), r.get('ITM_NM'), r.get('UNIT_NM')) for r in rows}))
        print("  periods:", sorted({r.get('PRD_DE') for r in rows}))
