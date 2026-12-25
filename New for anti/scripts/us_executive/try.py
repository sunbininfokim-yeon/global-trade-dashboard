import re,json,html,urllib.request,urllib.parse
UA={'User-Agent':'Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)'}
def get(u,data=None,h={}):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**h},data=data),timeout=50) as r: return r.status,r.read(40_000_000).decode('utf-8','replace')
    except Exception as e: return type(e).__name__+str(e)[:70],''
s,t=get('https://www.opm.gov/about-us/open-government/plum-reporting/plum-data/')
for m in re.finditer(r'pbpub|serviceUrl|baseUrl|\$\.ajax|\.csv|fetch\(',t): print('CTX',m.start(),re.sub(r'\s+',' ',t[max(0,m.start()-250):m.start()+450]))
for q in('site:x.com/SecRollins','site:x.com SecRollins when:30d','site:x.com "@SecScottBessent" when:30d','site:x.com/SecRubio when:14d','site:x.com/USTradeRep','site:x.com/howardlutnick'):
    s,t=get('https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q='+urllib.parse.quote(q)); ti=re.findall(r'<item><title>(.*?)</title>.*?<pubDate>(.*?)</pubDate>.*?<source url="(.*?)"',t,re.S); print('GX',q,s,len(ti)); [print('   ',d[5:16],u,html.unescape(x)[:200]) for x,d,u in ti[:12]]
for u in('https://www.c-span.org/person/scott-bessent/','https://www.c-span.org/robots.txt','https://x.com/robots.txt','https://www.doi.gov/our-leadership','https://www.doi.gov/about','https://www.energy.gov/about-us','https://www.energy.gov/organization-chart','https://www.justice.gov/ag','https://www.bis.gov/about-bis/leadership','https://www.irs.gov/about-irs/todays-irs-organization','https://www.usgs.gov/about','https://home.treasury.gov/about/general-information/officials'):
    s,t=get(u); b=re.sub(r'(?s)<(script|style|nav|header).*?</\1>',' ',t); b=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','|',b))); b=re.sub(r'(\| ?)+','|',b); print('PG',u,s,b[600:3300] if 'robots' not in u else t[:900])
    if 'leader' in u or 'about' in u: print('  LINKS',sorted({l for l in re.findall(r'href="([^"]+)"',t) if re.search('leader|official|director|secretary',l,re.I)})[:30])
