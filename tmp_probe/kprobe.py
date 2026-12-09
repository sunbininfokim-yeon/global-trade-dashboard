import sys, collections
sys.path.insert(0, "New for anti/scripts/macro_monitor")
from macro_monitor import kosis
import pandas as pd
rows = []
for a, b in [(1965, 1984), (1985, 2004), (2005, 2026)]:
    rows += kosis.data("101", "DT_1ET0034", prd_se="Y", start=str(a), end=str(b))
print("rows", len(rows))
recs = {}
for r in rows:
    k = (int(r["PRD_DE"]), r["C1"])
    d = recs.setdefault(k, {"year": k[0], "code": r["C1"], "name": r["C1_NM"]})
    n = r["ITM_NM"].replace(" ", "")
    try: v = float(str(r["DT"]).replace(",", ""))
    except: v = None
    d["area" if "면적" in n else "y10a" if "10a" in n else "prod"] = v
df = pd.DataFrame(recs.values())
df.to_csv("tmp_probe/sg.csv", index=False)
print(df.code.str.len().value_counts().to_dict())
print(sorted({(c[:2], n) for c, n in zip(df.code, df.name) if len(c) <= 2}))
last = df[df.year >= 2021].groupby(["code"]).agg(name=("name","last"), prod=("prod","mean"), n=("year","count"))
span = df.groupby("code").year.agg(["min","max","count"])
last = last.join(span)
for p in sorted({c[:2] for c in last.index}):
    sub = last[[c[:2] == p and len(c) > 2 for c in last.index]].sort_values("prod", ascending=False).head(8)
    print("== prov", p); print(sub.to_string())
print("TOTAL2026", df[(df.year==2026)&(df.code.str.len()<=2)][["code","name","prod","y10a"]].to_string())
