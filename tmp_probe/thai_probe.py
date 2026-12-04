import json, re, urllib.request
UA={"User-Agent":"Mozilla/5.0 (compatible; rice-probe/1.0)"}
def get(u,t=60):
    with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t) as r: return r.status, r.read()
for u in ["https://catalog.oae.go.th/api/3/action/package_search?q=%E0%B8%82%E0%B9%89%E0%B8%B2%E0%B8%A7&rows=30",
          "https://www.oae.go.th/"]:
    try:
        st,b=get(u); t=b.decode("utf-8","replace"); print("OK",st,u[:90],len(t))
        if "api/3" in u:
            d=json.loads(t)["result"]; print("  count",d.get("count"))
            for p in d.get("results",[]):
                print("   ",p["name"],"|",p["title"][:80])
                for r in p.get("resources",[])[:4]: print("       ",r.get("format"),(r.get("name") or "")[:50],r.get("url","")[:150])
        else:
            links=sorted(set(re.findall(r'href="([^"]+)"',t)))
            print("   ",[l for l in links if re.search("stat|data|catalog|production|ข้าว",l,re.I)][:30])
    except Exception as e: print("fail",u[:90],e)
