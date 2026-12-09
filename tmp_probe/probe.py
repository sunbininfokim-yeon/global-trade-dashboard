import urllib.request, urllib.error, re
UA = {"User-Agent": "commodity-reports/1.0 (+github actions)"}
URLS = [
 "https://www.fas.usda.gov/data/commodities/rice",
 "https://www.fas.usda.gov/regions/india",
 "https://www.fas.usda.gov/data/grain-world-markets-and-trade",
 "https://apps.fas.usda.gov/psdonline/circulars/grain-rice.pdf",
 "https://apps.fas.usda.gov/psdonline/circulars/grain.pdf",
 "https://apps.fas.usda.gov/psdonline/circulars/oilseeds.pdf",
 "https://apps.fas.usda.gov/psdonline/circulars/cotton.pdf",
 "https://apps.fas.usda.gov/psdonline/app/index.html#/app/downloads",
 "https://usda.library.cornell.edu/concern/publications/3t945q76s?locale=en",
 "https://usda.library.cornell.edu/catalog.atom?q=rice+outlook",
 "https://usda.library.cornell.edu/catalog?q=rice+outlook&search_field=all_fields",
 "https://www.ers.usda.gov/topics/crops/rice/market-outlook",
 "https://www.fao.org/markets-and-trade/commodities/rice/fao-rice-price-update/en/",
 "https://www.fao.org/giews/countrybrief/country.jsp?code=IND&lang=en",
 "https://www.amis-outlook.org/amis-monitoring",
 "https://www.fao.org/markets-and-trade/publications/en/",
]
for u in URLS:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60)
        b = r.read(); t = b[:300000].decode("utf-8", "replace")
        links = re.findall(r'href="([^"]+(?:\.pdf|/gain/\d{4}/\d{2}/[^"]+|outlook[^"]*|rice[^"]*))"', t, re.I)[:12]
        print("OK", r.status, len(b), r.headers.get("content-type"), u)
        for l in links: print("    ", l[:150])
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, u, dict(e.headers).get("Server"), e.read()[:200])
    except Exception as e:
        print("ERR", type(e).__name__, e, u)
