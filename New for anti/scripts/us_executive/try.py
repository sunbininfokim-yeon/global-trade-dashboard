import re,json,html,urllib.request,urllib.parse
UA={'User-Agent':'Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)'}
def get(u,data=None,h={}):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers={**UA,**h},data=data),timeout=50) as r: return r.status,r.read(40_000_000).decode('utf-8','replace')
    except Exception as e: return type(e).__name__+str(e)[:70],''
s,t=get('https://www.opm.gov/about-us/open-government/plum-reporting/plum-data/')
i=t.find('getFilters = '); print('CTX',re.sub(r'\s+',' ',t[i:i+2500]))
api='https://escs.opm.gov/escs-net/api/pbpub/'
J={'Content-Type':'application/json; charset=utf-8','Accept':'application/json'}
s,a=get(api+'get-current-agencies',b'{}',J); print('AG',s,a[:1500])
for body in({'page':1,'pageSize':20},{'agencyId':None,'componentId':None,'positionId':None,'searchTerm':'Foreign Assets','pageNumber':1,'pageSize':20,'isCFO':False,'isHistorical':False}):
    s,a=get(api+'filter-records',json.dumps(body).encode(),J); print('FR',body,s,a[:1800])
s,a=get(api+'download-data',None,J); print('DL',s,a[:600])
i=t.find('downloadDataUrl'); print('DU',re.sub(r'\s+',' ',t[i:i+500]))
for u in('https://www.doi.gov/interior-leadership','https://www.bis.gov/about-bis/bis-leadership-and-offices','https://www.justice.gov/dag','https://www.usgs.gov/about/key-officials','https://www.energy.gov/leadership-offices'):
    s,t=get(u); b=re.sub(r'(?s)<(script|style|nav|header).*?</\1>',' ',t); b=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','|',b))); print('PG',u,s,re.sub(r'(\| ?)+','|',b)[400:3500])
out=[]
for h in('SecRollins','SecScottBessent','SecRubio','USTradeRep','howardlutnick','SecretaryBurgum','SecretaryWright','SecWar','AGToddBlanche','SecDuffy','SecKennedy','SecretaryTurner','EDSecMcMahon','SecVetAffairs','SecMullinDHS','SecMullin','Sonderling47','DepSecState','DepSecWar','RussVought45','epaleezeldin','SBA_Kelly','jamiesongreer','VP','UnderSecTFI','IRSCommish','BLMDirector','UnderSecPD','USTreasury','USGS','BLMNational','BISgov','USDAForestService','UnderSecE','DeputySecDOE','DepSecDOI'):
    s,t=get('https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q='+urllib.parse.quote(f'site:x.com/{h} when:30d')); it=re.findall(r'<item><title>(.*?)</title><link>(.*?)</link>.*?<pubDate>(.*?)</pubDate>',t,re.S)
    print('GX',h,s,len(it),'|',' || '.join(html.unescape(x[0])[:80] for x in it[:3])); out+=[(h,x[0][:60],x[1]) for x in it[:4]] if len(it) and len(out)<48 else []
json.dump(out,open('links.json','w'))
