import json, urllib.request
UA={"User-Agent":"Mozilla/5.0 (compatible; rice-probe/1.0)"}
def get(u, t=90):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return r.read()
B="https://fpma.fao.org/giews/v4/price_module/api/v1/"
d=json.loads(get(B+"FpmaSerieInternational/"))
rice=[r for r in d["results"] if "rice" in r["commodity_name"].lower()]
print("keys", list(d["results"][0].keys()))
for r in rice:
    print(r["uuid"], "|", r["commodity_name"], "|", r["market_name"], "|", r["periodicity"], "|", r.get("measure_unit_label") or r.get("measure_unit"), r.get("currency"))
u=rice[0]["uuid"]
for path in [f"FpmaSeriePrice/{u}/", f"FpmaSerieInternational/{u}/", f"FpmaSeriePrice/?uuid={u}", f"Price/?serie={u}"]:
    try:
        b=get(B+path,60); print("OK",path,len(b),b[:700])
    except Exception as e: print("fail",path,e)
idx=json.loads(get(B))
print(list(idx.keys()))
