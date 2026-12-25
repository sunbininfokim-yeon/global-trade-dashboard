import json,re,time,html,urllib.request,urllib.parse
UA={'User-Agent':'Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)'}
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40) as r: return r.status,r.read(20_000_000).decode('utf-8','replace')
    except Exception as e: return str(e)[:60],''
O=[o for o in json.load(open('config/officials.json'))['officials'] if o['rank']!='secretary']
OUT=re.compile(r'\bformer\b|resign|step(s|ping)? down|oust|fired|leav(es|ing)|depart|\bex-|replac|acting|nominat|tapp(ed|s)|named|sworn|confirm',re.I)
for i,o in enumerate(O):
    time.sleep(1.3); last=o['name'].split()[-1]
    s,t=get('https://news.google.com/rss/search?hl=en-US&gl=US&ceid=US:en&q='+urllib.parse.quote(f'"{o["name"]}" intitle:"{last}" after:2026-06-10'))
    r=[(html.unescape(a),b[5:16]) for a,b in re.findall(r'<item><title>(.*?)</title>.*?<pubDate>(.*?)</pubDate>',t,re.S)]
    hit=[x for x in r if OUT.search(x[0])][:4]
    print('OF',o['dept'],'|',o['office_en'][:45],'|',o['name'],'|',s,len(r)); [print('     ',d,x[:150]) for x,d in hit]
