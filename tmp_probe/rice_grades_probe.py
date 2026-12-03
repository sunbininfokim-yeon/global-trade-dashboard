import csv, io, re, urllib.request, json
UA={"User-Agent":"Mozilla/5.0 (compatible; rice-probe/1.0)"}
def get(u, t=90):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r: return r.read()
# 1 ERS export prices CSV: tables, classes, last period
try:
    b=get("https://www.ers.usda.gov/media/5668/export-prices-for-thailand-vietnam-india-and-pakistan.csv?v=11455").decode("utf-8","replace")
    rows=list(csv.DictReader(io.StringIO(b)))
    print("ERS rows",len(rows),list(rows[0].keys()))
    seen={}
    for r in rows:
        k=(r["TABLE_NUMBER"],r["LOCATION_DESCRIPTION"],r["CLASS_DESCRIPTION"])
        if r["VALUE"] not in ("","NA"): seen[k]=(r["YEAR"],r["REFERENCE_PERIOD_DESCRIPTION"],r["VALUE"])
    for k,v in sorted(seen.items()): print(" ",k,v)
except Exception as e: print("ERS fail",e)
# 2 FAO rice price update page links
for u in ["https://www.fao.org/markets-and-trade/commodities/rice/fao-rice-price-update/en"]:
    try:
        h=get(u).decode("utf-8","replace")
        links=sorted(set(re.findall(r'href="([^"]+\.(?:pdf|xlsx|xls|csv)[^"]*)"',h)))
        print("FAO links",len(links)); [print("  ",l) for l in links[:40]]
    except Exception as e: print("FAO fail",e)
# 3 FPMA international prices API guesses
for u in ["https://fpma.fao.org/giews/v4/price_module/api/v1/FpmaSerieInternational/",
          "https://fpma.fao.org/giews/v4/price_module/api/v1/FpmaSeriesInternational/",
          "https://fpma.fao.org/giews/fpmat4/api/v1/international",
          "https://fpma.fao.org/giews/v4/price_module/api/v1/"]:
    try:
        b=get(u,60); print("FPMA ok",u,len(b),b[:600])
    except Exception as e: print("FPMA fail",u,e)
