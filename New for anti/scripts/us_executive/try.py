import os,re,json,html,time,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
UA={'User-Agent':'Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)'}
def get(u,n=20_000_000):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40) as r: return r.status,r.read(n).decode('utf-8','replace')
    except Exception as e: return type(e).__name__+str(e)[:70],''
b='https://www.opm.gov/about-us/open-government/plum-reporting/plum-data/'
s,t=get(b); c=sorted({m for m in re.findall(r'(?:href|src|data-[a-z-]+)="([^"]+)"',t) if re.search(r'csv|xls|json|plum',m,re.I)}); print('PLUM',s,len(t),c[:40]); print([m for m in re.findall(r'["\'](https?://[^"\']+|/[^"\']+)["\']',t) if re.search('csv|json|xls|api',m)][:20])
for m in c:
    if re.search(r'\.(csv|json|xlsx?)',m):
        u=urllib.parse.urljoin(b,m); s2,x=get(u); print('FILE',u,s2,len(x)); print(x[:700]); 
        L=x.split('\n'); print(len(L)); [print('  R',l[:260]) for l in L if re.search(r'BUREAU OF LAND|GEOLOGICAL|FOREIGN ASSETS|Foreign Agricultural|BUREAU OF INDUSTRY',l,re.I) ][:60]
N=['Marco Rubio','Pete Hegseth','Todd Blanche','Doug Burgum','Brooke Rollins','Howard Lutnick','Keith Sonderling','Robert F. Kennedy Jr.','Scott Turner','Sean Duffy','Chris Wright','Linda McMahon','Doug Collins','Markwayne Mullin','Jamieson Greer','Russell Vought','Francis Brooke','Christopher Landau','Troy Edgar','Steve Feinberg','Paul Dabbar','James Danly','Stephen Vaden','Katharine MacGregor','Andrew Hughes','Steven Bradbury','Paul Lawrence','Jeffrey Kessler','Erin Browne','Rick Switzer','Jeff Goettman','Julie Callahan','Lee Zeldin','Kelly Loeffler']
def wd(n):
    q=f'SELECT ?p ?h ?d WHERE {{ ?p rdfs:label "{n}"@en; wdt:P31 wd:Q5. OPTIONAL{{?p wdt:P2002 ?h}} OPTIONAL{{?p schema:description ?d FILTER(lang(?d)="en")}} }} LIMIT 12'
    time.sleep(1); s,t=get('https://query.wikidata.org/sparql?format=json&query='+urllib.parse.quote(q))
    try: return n,[(r.get('h',{}).get('value'),r.get('d',{}).get('value','')[:60]) for r in json.loads(t)['results']['bindings']]
    except Exception: return n,s
for n in N: print('WD',*wd(n))
H='SecRubio SecScottBessent SecWar AGToddBlanche DAGToddBlanche SecretaryBurgum SecRollins howardlutnick SecKennedy SecTurnerHUD SecDuffy SecretaryWright EDSecMcMahon SecVetAffairs SecMullin SecMullinDHS USTradeRep jamiesongreer russvought DepSecState DepSecLandau SecSonderling Sonderling DepSecWar EPALeeZeldin epaleezeldin SBA_Kelly nosuchacct_zz91'.split()
for h in H: s,t=get('https://publish.twitter.com/oembed?omit_script=1&url='+urllib.parse.quote('https://x.com/'+h)); print('OE',h,s,t[:160])
def gn(n):
    last=n.replace(' Jr.','').split()[-1]; q=f'intitle:"{last}" "{n}" when:45d'
    s,t=get('https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q='+urllib.parse.quote(q)); return n,s,re.findall(r'<item><title>(.*?)</title>.*?<pubDate>(.*?)</pubDate>.*?<source url="(.*?)"',t,re.S)
with ThreadPoolExecutor(4) as p:
    for n,s,r in p.map(gn,N): print('GN',n,s,len(r)); [print('G|',n,'|',d[5:16],'|',src,'|',html.unescape(x)[:190]) for x,d,src in r]
