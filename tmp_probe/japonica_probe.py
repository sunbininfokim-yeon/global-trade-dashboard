import urllib.request
UA={"User-Agent":"Mozilla/5.0 (compatible; rice-probe/1.0)"}
for l in ["0810_08nensan_kakaku.csv","attach/other/aitaikakaku-293.csv"]:
    t=urllib.request.urlopen(urllib.request.Request("https://www.maff.go.jp/j/seisan/keikaku/soukatu/"+l,headers=UA),timeout=60).read().decode("utf-8-sig","replace")
    ls=t.splitlines(); print("==",l,len(ls)); print(ls[0][:400])
    for x in ls:
        if "全" in x or "平均" in x or "合計" in x: print("  ",x[:300])
    print("\n".join(ls[-6:]))
