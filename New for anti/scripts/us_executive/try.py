import json,re,html,urllib.request,urllib.parse
UA={'User-Agent':'Mozilla/5.0 (compatible; Chokemonitor/1.0; public-reference-collector)'}
def get(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u,headers=UA),timeout=40) as r: return r.status,r.read(20_000_000).decode('utf-8','replace')
    except Exception as e: return str(e)[:60],''
M='July|August|September|October|November|December'
def clean(x):
    x=re.sub(r'<ref[^>/]*/>|<ref.*?</ref>','',x,flags=re.S); x=re.sub(r'\[\[(?:File|Image):[^\]]*\]\]','',x); x=re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]',r'\1',x); x=re.sub(r'\{\{small\|(.*?)\}\}',r'\1',x); x=re.sub(r'<[^>]+>|\{\{[^}]*\}\}',' ',x); return re.sub(r'\s+',' ',x)
for d in ['Agriculture','Commerce','Defense','Education','Energy','Health and Human Services','Homeland Security','Housing and Urban Development','the Interior','Justice','Labor','State','Transportation','the Treasury','Veterans Affairs']:
    s,t=get('https://en.wikipedia.org/w/index.php?action=raw&title='+urllib.parse.quote(f'List_of_Department_of_{d}_appointments_by_Donald_Trump'.replace(' ','_')))
    t2=re.split(r'==\s*First',t)
    office=''
    print('WIKI',d,s,len(t))
    for row in re.split(r'\n\|-',t):
        c=[clean(x).strip(' |') for x in re.split(r'\n\|',row)]
        if re.search(r'rowspan',row) : office=' '.join(c[1:2])[:80]
        if re.search(rf'(?:{M}) \d+, 2026',clean(row)): print('  ',office,'||',' / '.join(c)[:260])
for u in ('https://investing.com/news/economy-news/us-senate-confirms-key-treasury-department-officials-5098598','https://yahoo.com/news/politics/articles/us-senate-confirms-key-treasury-161131631.html','https://www.fincen.gov/about-fincen/directors'):
    s,t=get(u); b=re.sub(r'(?s)<(script|style|nav|header).*?</\1>',' ',t); b=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>',' ',b))); i=b.find('Senate'); print('ART',u,s,b[max(0,i-100):i+2500])
s,t=get('https://home.treasury.gov/about/general-information/officials'); b=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]+>','|',re.sub(r'(?s)<(script|style|nav|header).*?</\1>',' ',t)))); b=re.sub(r'(\| ?)+','|',b); i=b.rfind('Deputy Secretary of the Treasury'); print('TRE',b[i-300:i+3000])
