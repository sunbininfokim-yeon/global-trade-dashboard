import json,os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from us_exec import reports
D=json.load(open("config/report_sources.json"))["sources"]
def one(s):
    k=os.environ.get("DATA_GOV_API_KEY","")
    try:
        a=s["adapter"]
        r={"list":lambda:reports.from_list(s,{}),"gao":lambda:reports.from_gao(s,{}),"record":lambda:reports.from_record(s,k,{}),"eric":lambda:reports.from_eric(s),"usgs":lambda:reports.from_usgs(s),"fr":lambda:reports.from_fr(s)}[a]()
    except Exception as e: return f"### {s['id']} ERR {type(e).__name__} {str(e)[:150]}"
    c=Counter(x.get("dept") for x in r) if s["adapter"] in("gao","record") else ""
    n=45 if s["adapter"] in("gao","record") else 7
    step=max(1,len(r)//n)
    return f"### {s['id']} n={len(r)} undated={sum(not x['date'] for x in r)} min={min([x['date'] for x in r if x['date']] or [''])} {c}\n"+"\n".join(f"  {x['date']} {x.get('dept') or ''} {x['title'][:130]} | {x['url'][-60:]}" for x in r[::step][:n])
T=[s for s in D if s["adapter"] not in("feed","pinned","cmr","oversight")]
with ThreadPoolExecutor(12) as p:
    for r in p.map(one,T): print(r,flush=True)
