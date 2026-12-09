import urllib.request, urllib.error, re, html, io
UA = {"User-Agent": "commodity-reports/1.0 (+github actions)"}
def strip(t):
    t = re.sub(r"(?is)<(script|style|nav|header|footer)[^>]*>.*?</\1>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
URLS = [
 "https://apps.fas.usda.gov/psdonline/circulars/sugar.pdf",
 "https://apps.fas.usda.gov/psdonline/circulars/coffee.pdf",
 "https://apps.fas.usda.gov/psdonline/circulars/citrus.pdf",
 "https://apps.fas.usda.gov/psdonline/circulars/grain-rice.pdf",
 "https://apps.fas.usda.gov/psdonline/circulars/oilseeds.pdf",
 "https://apps.fas.usda.gov/psdonline/circulars/grain.pdf",
 "https://www.fao.org/markets-and-trade/commodities/rice/fao-rice-price-update/en/",
 "https://www.fao.org/giews/countrybrief/country.jsp?code=VNM&lang=en",
 "https://www.ers.usda.gov/topics/crops/rice/market-outlook",
 "https://www.ers.usda.gov/topics/crops/soybeans-and-oil-crops/market-outlook",
 "https://www.ers.usda.gov/topics/crops/wheat/market-outlook",
 "https://www.ers.usda.gov/topics/crops/corn-and-other-feed-grains/market-outlook",
 "https://www.ers.usda.gov/topics/crops/cotton-and-wool/market-outlook",
 "https://www.ers.usda.gov/topics/crops/sugar-and-sweeteners/market-outlook",
 "https://www.ers.usda.gov/publications?series=outlook-reports",
 "https://www.worldbank.org/en/research/commodity-markets",
 "https://www.fao.org/markets-and-trade/publications/food-outlook/en",
 "https://www.amis-outlook.org/amis-monitoring/monthly-report",
 "https://usda.library.cornell.edu/concern/publications/zs25x844t?locale=en",
]
pip = __import__("subprocess").run(["pip","install","-q","pypdf"])
from pypdf import PdfReader
for u in URLS:
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60)
        b = r.read()
        print("\n== OK", r.status, len(b), u, "LM:", r.headers.get("Last-Modified"))
        if b[:4] == b"%PDF":
            rd = PdfReader(io.BytesIO(b)); print("   meta", rd.metadata and {k: str(v) for k, v in rd.metadata.items()})
            print("   p1:", re.sub(r"\s+"," ",(rd.pages[0].extract_text() or ""))[:500])
        else:
            t = strip(b.decode("utf-8","replace"))
            for m in re.finditer(r"(?i)(released?|updated?|published|issue|outlook:|date)\W{0,3}[^.]{0,80}?(20\d\d)", t):
                print("   ~", t[max(0,m.start()-60):m.end()+40][:200]); 
            print("   text:", t[:100])
            links = re.findall(r'href="([^"]+)"', b.decode("utf-8","replace"))
            print("   pdfs:", [l for l in links if re.search(r"\.pdf|pub-details|outlook/\w|/publications/\d|release-files", l, re.I)][:15])
    except urllib.error.HTTPError as e:
        print("\n== HTTP", e.code, u)
    except Exception as e:
        print("\n== ERR", type(e).__name__, e, u)
