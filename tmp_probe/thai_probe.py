import io, json, urllib.parse, urllib.request
UA={"User-Agent":"Mozilla/5.0 (compatible; rice-probe/1.0)"}
def get(u,t=60):
    with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=t) as r: return r.read()
API="https://data.go.th/api/3/action/"
ids=["dataset_10_1823","dataset_10_2011","nabc-oae00041","nabc-oae00231","doae12_21","average-out-of-season-rice-yield-per-rai","dataoae1104","dataset_51_042","nabc-oae0004"]
for q in ["ข้าวนาปี ผลผลิตต่อไร่ รายจังหวัด","ข้าวนาปรัง ผลผลิตต่อไร่ รายจังหวัด","rice yield province"]:
    try:
        r=json.loads(get(API+"package_search?rows=15&q="+urllib.parse.quote(q)))["result"]
        print("SEARCH",q,r["count"]); 
        for p in r["results"]:
            print("   ",p["name"],"|",p["title"][:70],"|",(p.get("organization") or {}).get("title","")[:40], "| n_res",len(p.get("resources",[])))
            if p["name"] not in ids: ids.append(p["name"])
    except Exception as e: print("search fail",q,e)
for i in ids[:30]:
    try:
        d=json.loads(get(API+"package_show?id="+i))["result"]
        print("==",i,"|",d["title"][:80],"|",(d.get("organization") or {}).get("title","")[:40])
        for res in d["resources"][:8]:
            u=res.get("url",""); print("   ",res.get("format"),"|",(res.get("name") or "")[:60],"|",u[:160])
        for res in d["resources"][:2]:
            u=res.get("url","")
            if res.get("format","").lower() in("csv",) or u.lower().endswith(".csv"):
                try:
                    b=get(u,60); t=b.decode("utf-8-sig","replace"); print("     CSV head:"); print("\n".join("       "+l[:220] for l in t.splitlines()[:6])); print("       rows",len(t.splitlines()))
                except Exception as e: print("     csv fail",e)
    except Exception as e: print("show fail",i,e)
