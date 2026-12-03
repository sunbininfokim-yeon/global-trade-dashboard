import csv, io, re, sys, urllib.request
from pathlib import Path
UA={"User-Agent":"Mozilla/5.0 (compatible; rice-probe/1.0)"}
def get(u,t=60):
    with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t) as r: return r.read()
sys.path.insert(0,str(Path("New for anti/scripts/macro_monitor").resolve()))
from macro_monitor import kosis
rows=kosis.data("101","DT_1EI10122",prd_se="M",start="202401",end="202612")
print("KOSIS n",len(rows))
for r in rows[:3]+rows[-6:]: print(" ",{k:r.get(k) for k in ("PRD_DE","C1","C1_NM","C2_NM","ITM_NM","UNIT_NM","DT")})
print(" C1",sorted({(r.get("C1"),r.get("C1_NM")) for r in rows})[:20])
print(" ITM",sorted({r.get("ITM_NM") for r in rows}))
for sid in ("DEXKOUS","DEXJPUS"):
    try:
        t=get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&fq=Monthly&fam=avg").decode(); print("FRED",sid,t.splitlines()[:2],t.splitlines()[-3:])
    except Exception as e: print("fred",sid,e)
h=get("https://www.maff.go.jp/j/seisan/keikaku/soukatu/aitaikakaku.html").decode("utf-8","replace")
links=sorted(set(re.findall(r'href="([^"]+\.csv)"',h)))
print("MAFF csv",links)
for l in links[-2:]:
    b=get("https://www.maff.go.jp/j/seisan/keikaku/soukatu/"+l.lstrip("./"))
    for enc in ("cp932","utf-8-sig"):
        try: t=b.decode(enc); break
        except Exception: pass
    print("==",l,enc); print("\n".join(t.splitlines()[:40]))
try:
    t=get("https://www.ams.usda.gov/mnreports/lr_gr410.txt").decode("utf-8","replace")
    print("\n".join(l for l in t.splitlines()[:15]))
except Exception as e: print(e)
