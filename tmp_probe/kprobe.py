import sys, collections
sys.path.insert(0, "New for anti/scripts/macro_monitor")
from macro_monitor import kosis
seen = {}
for kw in ["시군별 논벼", "논벼 생산량 시군", "미곡 생산량 시군별", "쌀 생산량 시군", "시군별 미곡", "벼 재배면적 시군"]:
    try:
        rows = kosis.search(kw, count=15)
    except Exception as e:
        print("ERR", kw, type(e).__name__, e); continue
    for r in rows:
        k = (r.get("ORG_ID"), r.get("TBL_ID"))
        if k not in seen:
            seen[k] = r.get("TBL_NM")
            print(kw, "|", k, r.get("TBL_NM"), "|", r.get("STRT_PRD_DE"), r.get("END_PRD_DE"))
for (org, tbl), nm in seen.items():
    if not nm or "시군" not in nm:
        continue
    try:
        rows = kosis.data(org, tbl, prd_se="Y", newest=1)
    except Exception as e:
        print("DATA ERR", tbl, type(e).__name__, e); continue
    items = collections.Counter(r.get("ITM_NM") for r in rows)
    print("==", org, tbl, nm, "rows", len(rows), "items", list(items)[:8])
    print("   C1", sorted({r.get("C1_NM") for r in rows})[:12], "C2", sorted({str(r.get("C2_NM")) for r in rows})[:12], "PRD", {r.get("PRD_DE") for r in rows})
