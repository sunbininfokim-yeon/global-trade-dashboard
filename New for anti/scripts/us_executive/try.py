import os,re,json,html,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
print('KEYS',{k:bool(os.environ.get(k,'').strip()) for k in('XAI_API_KEY','X_BEARER_TOKEN','TWITTER_BEARER_TOKEN','X_API_KEY','YOUTUBE_API_KEY')})
UA={'User-Agent':'Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)'}
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=25) as r: return r.status,r.read(6_000_000).decode('utf-8','replace')
    except Exception as e: return type(e).__name__+str(e)[:70],''
P='''https://home.treasury.gov/about/general-information/officials
https://www.war.gov/About/Biographies/
https://www.war.gov/Contact/Help-Center/Article/Article/2762906/leadership/
https://www.war.gov/About/Deputy-Secretary-of-War/
https://www.justice.gov/agencies/chart
https://www.justice.gov/dag/meet-deputy-attorney-general
https://www.dhs.gov/leadership
https://www.commerce.gov/about/leadership
https://www.bis.gov/about-bis/leadership
https://www.bis.gov/about-bis
https://www.trade.gov/leadership
https://www.energy.gov/leadership
https://www.energy.gov/contributors/leadership
https://www.usda.gov/about-usda/general-information/leadership
https://www.usda.gov/about-usda/our-leadership
https://www.usda.gov/our-agency/about-usda/leadership
https://www.doi.gov/about/leadership
https://www.doi.gov/leadership
https://www.doi.gov/whoweare/leadership
https://www.blm.gov/about/leadership
https://www.blm.gov/leadership
https://www.usgs.gov/about/leadership
https://www.usgs.gov/about/organization/leadership
https://www.osmre.gov/about/leadership
https://www.boem.gov/about-boem/leadership
https://www.dol.gov/general/aboutdol/leadership
https://www.dol.gov/agencies/osec/deputy-secretary
https://www.msha.gov/about/leadership
https://www.msha.gov/about/assistant-secretary
https://www.hhs.gov/about/leadership/index.html
https://www.hud.gov/aboutus/leadership
https://www.hud.gov/about/leadership
https://www.transportation.gov/key-officials
https://www.transportation.gov/leadership
https://www.va.gov/opa/bios/
https://department.va.gov/biographies/
https://department.va.gov/about/leadership/
https://ustr.gov/about/leadership/senior-leadership
https://ustr.gov/about/leadership
https://www.irs.gov/about-irs/irs-leadership
https://www.irs.gov/about-irs/todays-irs-organization
https://www.fincen.gov/about/leadership
https://ofac.treasury.gov/about-ofac
https://www.occ.gov/about/who-we-are/leadership/index-leadership.html
https://www.usmint.gov/about/leadership
https://www.fas.usda.gov/about-fas/leadership
https://www.fs.usda.gov/about-agency/leadership
https://www.eia.gov/about/leadership.php
https://www.ferc.gov/commissioners
https://www.whitehouse.gov/administration/
https://www.opm.gov/about-us/open-government/plum-reporting/plum-data/
https://www.opm.gov/about-us/open-government/plum-reporting/
https://www.ed.gov/about/ed-organization/leadership
https://www.epa.gov/aboutepa/epa-leadership
https://www.state.gov/leadership/'''.split()
def page(u):
    s,t=get(u); x=sorted({m for m in re.findall(r'(?:x|twitter)\.com/([A-Za-z0-9_]{2,20})',t) if m not in('intent','share','home')})
    b=re.sub(r'(?s)<(script|style|nav|footer|header).*?</\1>',' ',t); b=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' | ',b))); b=re.sub(r'(\| )+','| ',b)
    i=max(0,b.find('Secretary')-200); return u,s,x,b[i:i+3000]
with ThreadPoolExecutor(8) as p:
    for r in p.map(page,P): print('PAGE',r[0],r[1],r[2]); print('   ',r[3] if r[1]==200 else '')
q='SELECT ?pl ?h WHERE { ?p wdt:P39 ?pos; wdt:P2002 ?h; rdfs:label ?pl. FILTER(lang(?pl)="en") VALUES ?pos {wd:Q1047621} } LIMIT 5'
print('WD',get('https://query.wikidata.org/sparql?format=json&query='+urllib.parse.quote(q))[0])
print('OEMBED',get('https://publish.twitter.com/oembed?omit_script=1&url='+urllib.parse.quote('https://x.com/jack/status/20')))
for q in('"Scott Bessent" interview when:14d','"Brooke Rollins" (interview OR tells OR "Squawk Box" OR "Meet the Press") when:30d','intitle:"Greer" interview after:2026-01-01 before:2026-04-01','"Deputy Secretary of Commerce" interview when:90d'):
    s,t=get('https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q='+urllib.parse.quote(q)); ti=re.findall(r'<item><title>(.*?)</title>.*?<pubDate>(.*?)</pubDate>',t); print('GN',q,s,len(ti)); [print('   ',d[5:16],html.unescape(x)[:150]) for x,d in ti[:45]]
